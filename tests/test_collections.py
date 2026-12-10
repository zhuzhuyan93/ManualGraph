import copy
import hashlib
import http.client
import json
import queue
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.request import urlopen

from app import make_server
from graph_store import GraphStore
import knowledge_pack as kp
from collection_session import CollectionSession, CollectionChangedError
from validation_boundaries import URL_CASES, TEXT_CASES

ROOT = Path(__file__).resolve().parents[1]
OFFICIAL = ROOT / 'examples/arduino-official'


def pack():
    return json.loads((OFFICIAL / 'arduino-official.json').read_text(encoding='utf-8'))


class ValidationTests(unittest.TestCase):
    def test_shared_hostname_and_text_boundaries(self):
        for field, fixtures in [('source_url', URL_CASES), ('name', TEXT_CASES)]:
            for value, accepted in fixtures:
                data = pack()
                target = data['cases'][0] if field == 'source_url' else data
                target[field] = value
                with self.subTest(field=field, value=value):
                    if accepted:
                        self.assertEqual(kp.validate_pack(data), data)
                    else:
                        with self.assertRaisesRegex(ValueError, field):
                            kp.validate_pack(data)

    def test_both_bundles_and_markup_are_accepted_as_text(self):
        for path in (ROOT / 'manuals.json', OFFICIAL / 'arduino-official.json'):
            self.assertEqual(kp.parse_pack(path.read_bytes()), json.loads(path.read_bytes()))
        data = pack()
        data['cases'][0]['evidence'] = '<img src=x onerror=alert(1)>\n<script>bad()</script>'
        data['cases'][0].pop('source_excerpt_sha256')
        self.assertEqual(kp.validate_pack(data), data)

    def test_rejects_malformed_packs_with_field_errors(self):
        mutations = [
            ('synthetic', lambda d: d.update(synthetic=1)),
            ('schema_version', lambda d: d.update(schema_version=True)),
            ('cases', lambda d: d.update(cases=[])),
            ('cases', lambda d: d.update(cases=d['cases'] * 9)),
            ('duplicate', lambda d: d['cases'].append(copy.deepcopy(d['cases'][0]))),
            ('id', lambda d: d['cases'][0].update(id='bad id')),
            ('id', lambda d: d['cases'][0].update(id='CASE\n', section_id='CASE\n')),
            ('section_id', lambda d: d['cases'][0].update(section_id='different')),
            ('equipment', lambda d: d['cases'][1].update(equipment='conflict')),
            ('manual', lambda d: d['cases'][1].update(manual='conflict')),
            ('concept', lambda d: d['cases'][1]['concepts'].append({'id':'usb-link','name':'conflict'})),
            ('concept', lambda d: d['cases'][1]['concepts'].append({'id':'new','name':'USB data connection'})),
            ('source_url', lambda d: d['cases'][0].update(source_url='javascript:alert(1)')),
            ('source_author', lambda d: d['cases'][0].pop('source_author')),
            ('source_license', lambda d: d['cases'][0].update(source_license='')),
            ('source_start_line', lambda d: d['cases'][0].update(source_start_line=True)),
            ('source_end_line', lambda d: d['cases'][0].update(source_end_line=1)),
            ('source_sha256', lambda d: d['cases'][0].update(source_sha256='x')),
            ('source_excerpt_sha256', lambda d: d['cases'][0].update(source_excerpt_sha256='0'*64)),
            ('evidence', lambda d: d['cases'][0].update(evidence='bad\x00text')),
            ('evidence', lambda d: d['cases'][0].update(evidence='x'*16385)),
            ('check', lambda d: d['cases'][0].update(check=['wrong'])),
            ('unknown', lambda d: d.update(unknown={'script':'bad'})),
        ]
        for error, mutate in mutations:
            data = pack()
            mutate(data)
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                kp.validate_pack(data)
        with self.assertRaisesRegex(ValueError, '1 MiB'):
            kp.parse_pack(b' ' * (1024*1024+1))
        with self.assertRaisesRegex(ValueError, 'UTF-8'):
            kp.parse_pack(b'\xff')

    def test_official_source_hashes_lines_and_git_blobs(self):
        manifest = json.loads((OFFICIAL / 'source-manifest.json').read_text())
        sources = {}
        for source in manifest['files']:
            raw = (OFFICIAL / 'sources' / source['snapshot']).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), source['sha256'])
            self.assertEqual(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(), source['git_blob_sha'])
            sources[source['upstream_path']] = raw
        for row in pack()['cases']:
            raw = sources[row['source_path']]
            excerpt = '\n'.join(raw.decode('utf-8').splitlines()[row['source_start_line']-1:row['source_end_line']])
            self.assertEqual(excerpt, row['evidence'])
            self.assertEqual(hashlib.sha256(excerpt.encode()).hexdigest(), row['source_excerpt_sha256'])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), row['source_sha256'])

    def test_total_utf8_limit_and_port_url_validation(self):
        data = pack()
        template = data['cases'][0]
        data['cases'] = []
        for i in range(70):
            row = copy.deepcopy(template)
            row.update(id=f'X{i}', section_id=f'X{i}', evidence='α'*16000)
            row.pop('source_excerpt_sha256')
            data['cases'].append(row)
        with self.assertRaisesRegex(ValueError, '1 MiB'):
            kp.validate_pack(data)
        for url in ('https://example.com:99999', 'https://%zz', 'HTTPS://example.com', 'https://example.com:0'):
            data = pack(); data['cases'][0]['source_url'] = url
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, 'source_url'):
                kp.validate_pack(data)

    def test_integral_json_numbers_are_equivalent_to_browser_numbers(self):
        data = pack()
        data['schema_version'] = 2.0
        data['cases'][0]['source_start_line'] = 21.0
        self.assertEqual(kp.validate_pack(data), data)
        self.assertEqual(kp.canonical(data), kp.canonical(pack()))

    def test_oversized_data_path_is_refused_before_creating_database(self):
        with tempfile.TemporaryDirectory() as folder:
            data_path = Path(folder)/'large.json'
            path = Path(folder)/'new.rl'
            data_path.write_bytes(b' '*(kp.MAX_BYTES+1))
            with self.assertRaisesRegex(ValueError, '1 MiB'):
                GraphStore(path, data_path=data_path)
            self.assertFalse(path.exists())


class CollectionStoreTests(unittest.TestCase):
    def test_reads_guard_collection_identity_and_search_carries_its_provenance(self):
        with GraphStore() as original:
            session = CollectionSession(original)
            try:
                old = session.search('weak airflow')
                fingerprint = old['collection']['fingerprint']
                self.assertTrue(old['collection']['synthetic'])
                session.import_pack(pack())
                self.assertNotEqual(session.health()['collection']['fingerprint'], fingerprint)
                for method, args in [('equipment',()), ('search',('weak airflow',)), ('section',('S01',)), ('graph',('S01',))]:
                    with self.subTest(method=method), self.assertRaises(CollectionChangedError):
                        getattr(session, method)(*args, expected_collection=fingerprint)
                self.assertTrue(old['collection']['synthetic'])
                self.assertEqual(old['results'][0]['id'], 'S01')
            finally:
                session.close()

    def test_cli_custom_pack_has_sensible_health_query(self):
        with tempfile.TemporaryDirectory() as folder:
            command = [sys.executable, 'app.py', '--data', str(OFFICIAL/'arduino-official.json'),
                       '--db', str(Path(folder)/'official.rl'), '--port', '0']
            with subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as process:
                lines = queue.Queue()
                reader = threading.Thread(target=lambda: lines.put(process.stdout.readline()), daemon=True)
                reader.start()
                try:
                    line = lines.get(timeout=20)
                    match = re.search(r'http://127\.0\.0\.1:\d+', line)
                    self.assertIsNotNone(match, line)
                    with urlopen(match[0]+'/api/health', timeout=10) as response:
                        health = json.load(response)
                    self.assertEqual(health['case_count'], 12)
                    self.assertEqual(health['collection']['example_query'], 'generic esp32')
                finally:
                    process.terminate()
                    process.communicate(timeout=10)
                    reader.join(2)

    def test_cli_requires_explicit_db_with_data(self):
        result = subprocess.run([sys.executable, 'app.py', '--data', 'examples/template.json'],
                                cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertIn('--data requires an explicit --db', result.stderr)

    def test_metadata_survives_queries_and_durable_reopen(self):
        data = pack()
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder)/'custom.rl')
            for _ in range(2):
                with GraphStore(path, data=data) as store:
                    self.assertEqual(store.health()['collection']['name'], data['name'])
                    self.assertFalse(store.health()['collection']['synthetic'])
                    result = store.search('esp32')['results'][0]
                    expected = next(r for r in data['cases'] if r['id'] == result['id'])
                    for key in kp.PROVENANCE_FIELDS:
                        if key in expected:
                            self.assertEqual(result[key], expected[key])
                            self.assertEqual(store.section(result['id'])[key], expected[key])
            changed = copy.deepcopy(data)
            changed['cases'][0]['check'] = 'Changed'
            with self.assertRaisesRegex(ValueError, 'dataset'):
                GraphStore(path, data=changed)

    def test_session_swap_failure_cleanup_and_original_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'sample.rl'
            shutil.copy2(ROOT / 'sample-store/manualgraph.rl', path)
            with GraphStore(path) as original:
                session = CollectionSession(original)
                session.import_pack(pack())
                first = session.current
                with patch('collection_session.GraphStore', side_effect=RuntimeError('seed failed')):
                    with self.assertRaisesRegex(RuntimeError, 'seed failed'):
                        session.import_pack(pack())
                self.assertEqual(session.health()['case_count'], 12)
                self.assertTrue(session.search('esp32')['results'])
                session.import_pack(json.loads((ROOT / 'manuals.json').read_bytes()))
                self.assertFalse(first._thread.is_alive())
                current = session.current
                session.close()
                self.assertFalse(current._thread.is_alive())
                self.assertTrue(original.search('weak airflow')['results'])
            with GraphStore(path) as original:
                self.assertEqual(original.health()['case_count'], 24)


class CollectionHttpTests(unittest.TestCase):
    def setUp(self):
        self.store = GraphStore()
        self.server = make_server(self.store, 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.store.close()

    def request(self, body, **headers):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=10)
        try:
            conn.request('POST', '/api/collection', body, {'Content-Type':'application/json', **headers})
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_success_failed_import_and_security(self):
        body = json.dumps(pack()).encode()
        origin = f'http://127.0.0.1:{self.server.server_port}'
        status, data = self.request(body, Origin=origin)
        self.assertEqual(status, 200)
        self.assertEqual(data['case_count'], 12)
        for payload, headers, status in [
            (b'{}', {}, 400), (body, {'Origin':'https://evil.example'}, 403),
            (body, {'Host':'evil.example'}, 403), (body, {'Content-Type':'text/plain'}, 415),
            (body, {'Content-Length':str(1024*1024+1)}, 413),
            (body, {'Content-Length':'-1'}, 400), (body, {'Origin':'null'}, 403),
            (body, {'Content-Length':'9'*5000}, 413),
        ]:
            with self.subTest(headers=headers):
                self.assertEqual(self.request(payload, **headers)[0], status)
                self.assertEqual(self.server.session.health()['case_count'], 12)
        self.assertEqual(self.store.health()['case_count'], 24)


if __name__ == '__main__':
    unittest.main()
