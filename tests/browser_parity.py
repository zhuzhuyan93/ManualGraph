"""Real WASM/native parity, subdirectory hosting, and offline browser checks.

Run after npm ci and python scripts/build_web.py:
    python tests/browser_parity.py [--channel msedge]
Only the deliberately broken transport fixtures replace Workers; all data checks
use the actual pinned Relate WASM engine and an independent native GraphStore.
"""
import argparse
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from graph_store import GraphStore
from playwright.sync_api import sync_playwright, expect


def normalized(value):
    """Traversal order is unspecified; preserve search relevance ordering."""
    if isinstance(value, list):
        return [normalized(item) for item in value]
    if not isinstance(value, dict):
        return value
    result = {key: normalized(item) for key, item in value.items() if key != 'elapsed_ms'}
    for key in ('nodes', 'edges', 'concepts'):
        if key in result:
            result[key] = sorted(result[key], key=lambda item: json.dumps(item, sort_keys=True))
    return result


def run(channel=None):
    build = ROOT / 'web-dist'
    assert (build / 'browser-client.js').is_file(), 'Missing browser runtime: run scripts/build_web.py'
    package = ROOT / 'node_modules' / '@relate' / 'relate-wasm'
    assert json.loads((package / 'package.json').read_text())['version'] == '1.6.0'
    for source in package.rglob('*'):
        if source.is_file():
            target = build / 'vendor' / 'relate' / source.relative_to(package)
            assert target.is_file(), f'Missing vendored engine asset: {target}'
            assert hashlib.sha256(target.read_bytes()).digest() == hashlib.sha256(source.read_bytes()).digest(), source
    assert list((build / 'vendor' / 'relate').glob('LICENSE*')), 'Engine license missing'
    assert (build / 'vendor' / 'relate' / 'THIRDPARTY-NOTICES.md').is_file(), 'Engine dependency notices missing'
    assert (build / 'manuals.json').read_bytes() == (ROOT / 'manuals.json').read_bytes()
    html = (build / 'index.html').read_text(encoding='utf-8')
    assert 'src="/' not in html and 'href="/' not in html, 'Root-relative asset or home link'
    assert 'browser-entry.js' in html
    assert 'browser-entry.js' not in (ROOT / 'static' / 'index.html').read_text(encoding='utf-8')

    # Hosting one level below the origin catches GitHub Pages project URL bugs.
    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT)))
    server.daemon_threads = True
    serving = threading.Thread(target=server.serve_forever, daemon=True)
    serving.start()
    checks = []

    def passed(name):
        checks.append(name)
        print('PASS', name, flush=True)

    try:
        with GraphStore() as native, sync_playwright() as pw:
            browser = pw.chromium.launch(channel=channel, headless=True)
            context = browser.new_context(viewport={'width': 1440, 'height': 1000})
            requests, external, errors = [], [], []

            def guard(route):
                url = route.request.url
                requests.append(url)
                if urlsplit(url).hostname != '127.0.0.1':
                    external.append(url)
                    route.abort()
                else:
                    route.continue_()

            context.route('**/*', guard)
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
            base = f'http://127.0.0.1:{server.server_port}/web-dist/'
            page.goto(base, wait_until='networkidle')
            expect(page.locator('#engine-label')).to_contain_text('Relate 1.6.0', timeout=60000)
            expect(page.locator('#results .result-button')).to_have_count(4)
            expect(page.locator('#runtime-note')).to_contain_text('session')
            expect(page.locator('#runtime-note')).to_contain_text('reload')

            def api(path):
                return page.evaluate('(path) => window.ManualGraphBrowser.request(path)', path)

            def same(path, expected):
                actual = api(path)
                assert normalized(actual) == normalized(expected), path
                return actual

            health = same('/api/health', native.health())
            assert (health['equipment_count'], health['case_count'], health['node_count'], health['edge_count']) == (6, 24, 157, 222)
            same('/api/equipment', {'equipment': native.equipment()})
            passed('live WASM health 6/24/157/222 and equipment match native')
            search = same('/api/search?' + urlencode({'q': 'weak airflow', 'equipment': 'AP-01'}), native.search('weak airflow', 'AP-01'))
            assert [row['id'] for row in search['results']] == ['S01', 'S02']
            assert 'S06' in [row['id'] for row in search['related']]
            for row in search['results'] + search['related']:
                source = same('/api/section?' + urlencode({'id': row['section_id']}), native.section(row['section_id']))
                assert row['evidence'] == source['text'] and row['check'] in source['text']
                assert row['equipment'] == source['equipment']
            passed('direct and related paths retain their own native provenance')
            same('/api/graph', native.graph())
            same('/api/graph?case=S01', native.graph('S01'))
            for query, equipment in [('poor pickup', 'RV-02'), ('not charging', ''), ('', ''), ('quantum banana', ''), ('the and a', ''), ('weak airflow', 'unknown'), ("' MATCH (n) DETACH DELETE n //", "AP-01' OR true")]:
                same('/api/search?' + urlencode({'q': query, 'equipment': equipment}), native.search(query, equipment))
            same('/api/health', health)
            passed('full/scoped graphs, aliases, unknown query and injection match native')
            for path, status, message in [('/api/section?id=missing', 404, 'Requested evidence was not found.'), ('/api/graph?case=missing', 404, 'Requested evidence was not found.'), ('/api/missing', 404, 'Not found.'), ('/api/search?q=' + 'a' * 201, 400, 'Query must be at most 200 characters'), ('/api/search?equipment=' + 'a' * 81, 400, 'Invalid equipment filter')]:
                error = page.evaluate('''async path => {
                    try { await window.ManualGraphBrowser.request(path); return null; }
                    catch (error) { return {message: error.message, status: error.status}; }
                }''', path)
                assert error == {'message': message, 'status': status}, (path, error)
            passed('missing evidence, unknown endpoint and input limits return API errors')
            page.locator('#equipment-filter').select_option('AP-01')
            expect(page.locator('#results .result-button')).to_have_count(2)
            page.locator('#related-results [data-case-id="S06"]').click()
            expect(page.locator('#selected-case-id')).to_have_text('S06')
            page.locator('#source-button').click()
            expect(page.locator('.source-text')).to_have_text(native.section('S06')['text'])
            passed('unchanged UI uses the browser adapter and exact connected source')

            # No service worker or warm API cache: the loaded engine must query offline.
            before = len(requests)
            context.set_offline(True)
            same('/api/search?q=not%20charging', native.search('not charging'))
            same('/api/section?id=S05', native.section('S05'))
            same('/api/graph?case=S05', native.graph('S05'))
            same('/api/health', health)
            assert len(requests) == before, requests[before:]
            assert not external, external
            assert not errors, errors
            passed('all loaded-session queries work offline with zero further network calls')
            context.set_offline(False)

            # Test-only worker owns a real store and mutates it. No diagnostic or raw
            # Cypher endpoint is added to the shipped adapter to enable this check.
            probe = page.evaluate('''async () => {
                const script = `
                    import { BrowserGraphStore } from '${new URL('browser-graph.js', location.href)}';
                    const store = await BrowserGraphStore.open();
                    const before = store.search('weak airflow', 'AP-01');
                    store.execute('MATCH (r:Case {key: $key}) DETACH DELETE r', {key: 'case:S01'});
                    const after = store.search('weak airflow', 'AP-01');
                    let envelopeError;
                    try { store.execute('RETURN $missing AS value'); }
                    catch (error) { envelopeError = error.message; }
                    const alive = store.health();
                    store.close();
                    self.postMessage({before, after, envelopeError, alive});
                    self.close();
                `;
                const url = URL.createObjectURL(new Blob([script], {type: 'text/javascript'}));
                const worker = new Worker(url, {type: 'module'});
                try {
                    return await new Promise((resolve, reject) => {
                        const timer = setTimeout(() => reject(new Error('Probe timed out')), 60000);
                        worker.onmessage = ({data}) => {clearTimeout(timer); resolve(data);};
                        worker.onerror = event => {clearTimeout(timer); reject(new Error(event.message));};
                    });
                } finally { worker.terminate(); URL.revokeObjectURL(url); }
            }''')
            assert [row['id'] for row in probe['before']['results']] == ['S01', 'S02']
            assert [row['id'] for row in probe['after']['results']] == ['S02']
            assert 'ParameterMissing' in probe['envelopeError']
            assert probe['alive']['case_count'] == 23
            passed('live Cypher reflects mutations; engine error envelopes reject and recover')

            lifecycle = page.evaluate('''async () => {
                const {createBrowserClient} = await import('./browser-client.js');
                const errorOf = promise => promise.then(() => 'RESOLVED', error => error.name + ': ' + error.message);
                const make = (script, options = {}) => {
                    const url = URL.createObjectURL(new Blob([script], {type: 'text/javascript'}));
                    return {url, client: createBrowserClient({workerUrl: url, startupTimeout: 2000, requestTimeout: 100, ...options})};
                };
                const fixtures = [];
                try {
                    const stuck = make('self.onmessage = () => {};', {startupTimeout: 100}); fixtures.push(stuck);
                    const startup = await errorOf(stuck.client.request('/api/health'));
                    const slow = make("self.postMessage({type: 'ready'}); self.onmessage = () => {}; "); fixtures.push(slow);
                    const timeout = await errorOf(slow.client.request('/api/health'));
                    const afterTimeout = await errorOf(slow.client.request('/api/health'));
                    const bad = make("throw new Error('deliberate worker failure');"); fixtures.push(bad);
                    const workerError = await errorOf(bad.client.request('/api/health'));
                    const delayed = make(`
                        self.postMessage({type: 'ready'});
                        self.onmessage = ({data}) => {
                            if (data.type === 'close') { self.close(); return; }
                            setTimeout(() => self.postMessage({id: data.id, data: {status: 'ok'}}), 30);
                        };`); fixtures.push(delayed);
                    await delayed.client.request('/api/health');
                    const controller = new AbortController();
                    const pending = errorOf(delayed.client.request('/api/health', {signal: controller.signal}));
                    await Promise.resolve();
                    controller.abort();
                    const aborted = await pending;
                    const subsequent = await delayed.client.request('/api/health');
                    delayed.client.close();
                    const closed = await errorOf(delayed.client.request('/api/health'));
                    const cancelledStall = make(`
                        self.postMessage({type: 'ready'});
                        self.onmessage = ({data}) => {
                            if (data.path === '/ready') self.postMessage({id: data.id, data: true});
                        };`); fixtures.push(cancelledStall);
                    await cancelledStall.client.request('/ready');
                    const cancelStall = new AbortController();
                    const stalled = errorOf(cancelledStall.client.request('/stall', {signal: cancelStall.signal}));
                    await Promise.resolve();
                    cancelStall.abort();
                    await stalled;
                    await new Promise(resolve => setTimeout(resolve, 150));
                    const afterCancelledStall = await errorOf(cancelledStall.client.request('/ready'));
                    return {startup, timeout, afterTimeout, workerError, aborted, subsequent, closed, afterCancelledStall};
                } finally {
                    for (const {url, client} of fixtures) { client.close(); URL.revokeObjectURL(url); }
                }
            }''')
            assert 'startup timed out' in lifecycle['startup'].lower(), lifecycle
            assert 'timed out' in lifecycle['timeout'].lower(), lifecycle
            assert lifecycle['afterTimeout'] == lifecycle['timeout'], lifecycle
            assert 'worker' in lifecycle['workerError'].lower(), lifecycle
            assert lifecycle['aborted'].startswith('AbortError:'), lifecycle
            assert lifecycle['subsequent'] == {'status': 'ok'}, lifecycle
            assert 'closed' in lifecycle['closed'].lower(), lifecycle
            assert 'timed out' in lifecycle['afterCancelledStall'].lower(), lifecycle
            passed('bounded startup/request timeouts, worker failure, abort cleanup and close')
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        serving.join(timeout=5)
    print(json.dumps({'channel': channel or 'chromium', 'checks_passed': len(checks), 'checks': checks}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--channel', default=None)
    run(parser.parse_args().channel)
