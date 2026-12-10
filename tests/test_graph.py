import concurrent.futures
import json
from pathlib import Path
import tempfile
import unittest

from graph_store import GraphStore


class NativeGraphTests(unittest.TestCase):
    def setUp(self):
        self.store = GraphStore()

    def tearDown(self):
        self.store.close()

    def test_native_engine_and_seed_counts(self):
        health = self.store.health()
        self.assertEqual(health['engine'], 'Relate')
        self.assertEqual(health['version'], '1.6.0')
        self.assertEqual(health['case_count'], 24)
        self.assertEqual(health['equipment_count'], 6)
        self.assertGreater(health['edge_count'], 150)

    def test_direct_search_returns_provenance(self):
        result = self.store.search('weak airflow', 'AP-01')
        self.assertEqual({r['id'] for r in result['results']}, {'S01', 'S02'})
        for row in result['results']:
            section = self.store.section(row['section_id'])
            self.assertEqual(row['evidence'], section['text'])
            self.assertIn(row['check'], section['text'])
            self.assertEqual(row['equipment'], section['equipment'])

    def test_aliases_and_unknown_queries(self):
        self.assertEqual(self.store.search('poor pickup', 'RV-02')['results'][0]['symptom'], 'Weak suction')
        for query in ('', '  ', 'quantum banana', 'the and a', 'chargeback'):
            self.assertEqual(self.store.search(query)['results'], [], query)

    def test_unknown_equipment_returns_nothing(self):
        self.assertEqual(self.store.search('weak airflow', 'unknown')['results'], [])

    def test_parameter_injection_does_not_modify_graph(self):
        before = self.store.health()
        self.store.search("' MATCH (n) DETACH DELETE n //", "AP-01' OR true")
        self.assertEqual(self.store.health()['node_count'], before['node_count'])

    def test_related_cases_keep_their_own_evidence(self):
        result = self.store.search('weak airflow', 'AP-01')
        related = {r['id']:r for r in result['related']}
        self.assertIn('S06', related)
        self.assertEqual(related['S06']['cause'], 'Full dust bin')
        self.assertEqual(related['S06']['equipment_id'], 'RV-02')
        self.assertIn('Airflow restriction', related['S06']['related_via'])
        self.assertNotIn('S03', related)

    def test_graph_is_native_and_has_no_dangling_edges(self):
        graph = self.store.graph('S01')
        nodes = {n['id']:n for n in graph['nodes']}
        self.assertIn('case:S01', nodes)
        self.assertIn('concept:airflow', nodes)
        self.assertIn('case:S06', nodes)
        self.assertNotIn('case:S03', nodes)
        self.assertTrue(all(e['source'] in nodes and e['target'] in nodes for e in graph['edges']))

    def test_queries_are_live_not_cached_at_startup(self):
        # A native deletion through the worker must be reflected by the next search.
        self.store._submit(lambda conn: conn.execute("MATCH (r:Case {key: $key}) DETACH DELETE r", {'key':'case:S01'}).consume())
        self.assertEqual({r['id'] for r in self.store.search('weak airflow', 'AP-01')['results']}, {'S02'})

    def test_concurrent_calls_share_owner_thread_safely(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: self.store.search('weak airflow', 'AP-01'), range(24)))
        self.assertTrue(all(len(x['results']) == 2 for x in results))

    def test_missing_section_and_case_raise(self):
        with self.assertRaises(KeyError): self.store.section('missing')
        with self.assertRaises(KeyError): self.store.graph('missing')

    def test_close_is_idempotent_and_rejects_new_work(self):
        self.store.close()
        self.store.close()
        with self.assertRaises(RuntimeError): self.store.health()


class PersistenceTests(unittest.TestCase):
    def test_close_reopen_does_not_duplicate_and_preserves_results(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder)/'manualgraph.rl')
            with GraphStore(path) as store:
                before = store.health()
                ids = [r['id'] for r in store.search('not charging')['results']]
            with GraphStore(path) as store:
                self.assertEqual(store.health()['node_count'], before['node_count'])
                self.assertEqual(store.health()['edge_count'], before['edge_count'])
                self.assertEqual([r['id'] for r in store.search('not charging')['results']], ids)

    def test_changed_dataset_requires_new_database(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder)/'manualgraph.rl')
            with GraphStore(path): pass
            data = json.loads((Path(__file__).resolve().parents[1]/'manuals.json').read_text(encoding='utf-8'))
            data['cases'][0]['cause'] = 'Changed'
            changed = Path(folder)/'changed.json'
            changed.write_text(json.dumps(data),encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'dataset'):
                GraphStore(path, changed)

    def test_native_transaction_rollback(self):
        with GraphStore() as store:
            def probe(conn):
                conn.autocommit = False
                try:
                    conn.execute("CREATE (:Probe {key: 'rollback'})")
                    conn.rollback()
                finally:
                    conn.autocommit = True
                return conn.execute('MATCH (n:Probe) RETURN count(n) AS n').single()['n']
            self.assertEqual(store._submit(probe),0)


if __name__ == '__main__': unittest.main()
