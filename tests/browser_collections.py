"""Collection validation, real WASM/native parity, provenance export and UI races."""
import argparse
import copy
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
import threading
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import make_server
from graph_store import GraphStore
from knowledge_pack import validate_pack
from browser_parity import normalized
from validation_boundaries import URL_CASES, TEXT_CASES
from playwright.sync_api import sync_playwright, expect


def run(channel=None, capture_dir=None):
    if capture_dir is not None:
        capture_dir = Path(capture_dir)
        capture_dir.mkdir(parents=True, exist_ok=True)
    official = json.loads((ROOT/'examples/arduino-official/arduino-official.json').read_bytes())
    demo = json.loads((ROOT/'manuals.json').read_bytes())
    for source in (ROOT/'examples/arduino-official').rglob('*'):
        if source.is_file():
            target = ROOT/'web-dist'/source.relative_to(ROOT)
            assert target.is_file() and target.read_bytes() == source.read_bytes(), source
    for source, name in [(ROOT/'manuals.json','synthetic'), (ROOT/'examples/arduino-official/arduino-official.json','arduino'),
                         (ROOT/'examples/template.json','template')]:
        assert (ROOT/f'web-dist/collections/{name}.json').read_bytes() == source.read_bytes()
    custom = copy.deepcopy(official)
    custom['name'] = 'User <script>probe()</script> collection'
    custom['cases'] = custom['cases'][:1]
    custom['cases'][0]['symptom'] = 'Custom unique symptom'
    custom['cases'][0]['evidence'] = ('<img src=x onerror="window.injected=true">\nExact α evidence.\n'
        '<script>window.injected=true</script>\n**Strong** and *emphasis*. '
        '[Official help](https://support.arduino.cc/hc/en-us/articles/123?x=1&y=2).\n'
        '[Script](javascript:alert(1)) [Data](data:text/html,test) [Relative](/local) '
        '[Protocol relative](//example.com) [Credentials](https://user:pass@example.com) '
        '![Never load](https://example.com/image.png) `**code stays literal**`')
    custom['cases'][0].pop('source_excerpt_sha256')
    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, *_): pass
    static = ThreadingHTTPServer(('127.0.0.1',0), partial(QuietHandler,directory=str(ROOT)))
    original = GraphStore()
    native = make_server(original, 0)
    servers = (static, native)
    threads = [threading.Thread(target=s.serve_forever, daemon=True) for s in servers]
    for thread in threads: thread.start()
    checks = []
    def passed(name):
        checks.append(name)
        print('PASS', name, flush=True)
    try:
        with sync_playwright() as pw, tempfile.TemporaryDirectory() as folder:
            browser = pw.chromium.launch(channel=channel, headless=True)
            context = browser.new_context(viewport={'width':1440,'height':1000}, accept_downloads=True)
            external = []
            def local_only(route):
                if urlsplit(route.request.url).hostname != '127.0.0.1':
                    external.append(route.request.url); route.abort()
                else: route.continue_()
            context.route('**/*', local_only)
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            base = f'http://127.0.0.1:{static.server_port}/web-dist/'
            page.goto(base)
            expect(page.locator('#results .result-button')).to_have_count(4, timeout=60000)
            fixtures = [official, demo, custom]
            for mutate in [
                lambda d: d.update(synthetic=1), lambda d: d.update(cases=[]),
                lambda d: d['cases'].append(copy.deepcopy(d['cases'][0])),
                lambda d: d['cases'][1].update(equipment='Conflict'),
                lambda d: d['cases'][1]['concepts'].append({'id':'usb-link','name':'Conflict'}),
                lambda d: d['cases'][0].update(section_id='different'),
                lambda d: d['cases'][0].update(id='CASE\n', section_id='CASE\n'),
                lambda d: d['cases'][0].update(source_url='javascript:alert(1)'),
                lambda d: d['cases'][0].update(source_url='https://user:pass@example.com'),
                lambda d: d['cases'][0].update(source_start_line=True),
                lambda d: d['cases'][0].update(evidence='a\x00b'),
                lambda d: d['cases'][0].update(evidence='x'*16385),
                lambda d: d.update(name='x'*1048577),
                lambda d: d.update(unknown={'x':1}),
            ]:
                data = copy.deepcopy(official); mutate(data); fixtures.append(data)
            for data in fixtures:
                try: validate_pack(data); expected = True
                except ValueError: expected = False
                actual = page.evaluate('''async data => { const {validatePack} = await import('./knowledge-pack.js');
                  try { validatePack(data); return true; } catch { return false; } }''', data)
                assert actual == expected, data.get('name')
            passed('Equivalent Python/JavaScript bounded schema validation')
            for field, boundaries in [('source_url',URL_CASES),('name',TEXT_CASES)]:
                for value, expected in boundaries:
                    data = copy.deepcopy(official)
                    target = data['cases'][0] if field == 'source_url' else data
                    target[field] = value
                    try: validate_pack(data); native_valid = True
                    except ValueError: native_valid = False
                    browser_valid = page.evaluate('''async data => { const {validatePack} = await import('./knowledge-pack.js');
                      try { validatePack(data); return true; } catch { return false; } }''', data)
                    assert native_valid == browser_valid == expected, (field,value,native_valid,browser_valid)
            passed('Explicit HTTPS hostname and Unicode whitespace boundaries match')

            def api(path, payload=None):
                return page.evaluate('([path,payload]) => window.ManualGraphBrowser.request(path, {payload})', [path,payload])
            api('/api/collection', official)
            with GraphStore(data=official) as real:
                for path, expected in [('/api/health',real.health()), ('/api/equipment',{'equipment':real.equipment()}),
                    ('/api/search?q=esp32',real.search('esp32')), ('/api/graph?case=ARD01',real.graph('ARD01')),
                    ('/api/section?id=ARD01',real.section('ARD01'))]:
                    assert normalized(api(path)) == normalized(expected), path
            before = api('/api/health')
            invalid = copy.deepcopy(official); invalid['cases'].append(invalid['cases'][0])
            rejected = page.evaluate('''async data => { try { await window.ManualGraphBrowser.request('/api/collection',{payload:data});
                return false; } catch (e) { return e.message.includes('duplicate'); } }''', invalid)
            assert rejected and api('/api/health') == before
            assert api('/api/search?q=esp32')['results']
            passed('Real official collection native/WASM parity and failed import preservation')
            tampered = copy.deepcopy(official); tampered['cases'][0]['evidence'] += 'tampered'
            rejected = page.evaluate('''async data => { try { await window.ManualGraphBrowser.request('/api/collection',{payload:data});
                return false; } catch (e) { return e.message.includes('source_excerpt_sha256'); } }''', tampered)
            assert rejected and api('/api/health') == before
            queued = page.evaluate('''async ([official,custom]) => {
              const request = window.ManualGraphBrowser.request;
              const results = await Promise.all([request('/api/collection',{payload:official}), request('/api/health'),
                request('/api/collection',{payload:custom}), request('/api/health')]);
              return results.map(result=>result.case_count);
            }''', [official,custom])
            assert queued == [12,12,1,1]
            passed('Excerpt tampering rejected; worker imports and reads remain serialized')

            # Real native tabs share one server collection. Health refresh must
            # not relabel a previously selected record with another pack's data.
            native_url = f'http://127.0.0.1:{native.server_port}/'
            tab_a, tab_b = context.new_page(), context.new_page()
            tab_a.goto(native_url)
            expect(tab_a.locator('#selected-case-id')).to_have_text('S01')
            tab_b.goto(native_url+'?collection=arduino')
            expect(tab_b.locator('#selected-case-id')).to_have_text('ARD05')
            with tab_a.expect_download() as captured_brief:
                tab_a.evaluate("document.getElementById('download-brief').click()")
            captured = Path(captured_brief.value.path()).read_text(encoding='utf-8')
            assert 'Case: S01\n' in captured and 'Synthetic demonstration data' in captured
            assert official['attribution'] not in captured
            tab_a.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
            expect(tab_a.locator('#collection-name')).to_contain_text('Arduino')
            with tab_a.expect_download() as cross_tab_brief:
                tab_a.locator('#download-brief').click()
            exported = Path(cross_tab_brief.value.path()).read_text(encoding='utf-8')
            assert not ('Case: S01\n' in exported and official['attribution'] in exported), 'Synthetic case was exported with official collection provenance'
            expect(tab_a.locator('#selected-case-id')).to_have_text('ARD05')
            assert 'Case: ARD05\n' in exported and official['attribution'] in exported

            tab_b.locator('#collection-panel summary').click()
            tab_b.locator('#load-synthetic').click()
            expect(tab_b.locator('#selected-case-id')).to_have_text('S01')
            tab_a.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
            expect(tab_a.locator('#selected-case-id')).to_have_text('S01')
            old_fingerprint = tab_a.evaluate("fetch('/api/health').then(r=>r.json()).then(h=>h.collection.fingerprint)")
            reused = copy.deepcopy(demo)
            reused.update(name='Reused IDs collection', cases=reused['cases'][:1])
            reused['cases'][0].update(cause='Distinct new cause', check='Distinct new check', evidence='Distinct exact evidence from the new collection.')
            reused_file = Path(folder)/'reused.json'; reused_file.write_text(json.dumps(reused),encoding='utf-8')
            tab_b.locator('#collection-file').set_input_files(reused_file)
            expect(tab_b.locator('#collection-name')).to_contain_text('Reused IDs collection')
            for endpoint in ('section?id=S01', 'graph?case=S01', 'search?q=weak%20airflow', 'equipment?unused=1'):
                status = tab_a.evaluate('(path) => fetch(path).then(r=>r.status)', '/api/'+endpoint+'&_collection='+old_fingerprint)
                assert status == 409, endpoint
            # No health refresh first: the old source request itself detects the swap.
            tab_a.locator('#source-button').click()
            expect(tab_a.locator('#collection-name')).to_contain_text('Reused IDs collection')
            expect(tab_a.locator('#case-detail')).to_contain_text('Distinct new cause')
            tab_a.locator('#source-button').click()
            expect(tab_a.locator('.source-text')).to_have_text(reused['cases'][0]['evidence'])
            with tab_a.expect_download() as reused_brief:
                tab_a.locator('#download-brief').click()
            exported = Path(reused_brief.value.path()).read_text(encoding='utf-8')
            assert 'Collection: Reused IDs collection\n' in exported and reused['cases'][0]['evidence'] in exported
            assert official['attribution'] not in exported
            reused['name'] = 'Another reused IDs collection'
            reused['cases'][0].update(cause='Another distinct cause', evidence='Another exact evidence excerpt.')
            another_file = Path(folder)/'another-reused.json'; another_file.write_text(json.dumps(reused),encoding='utf-8')
            tab_b.locator('#collection-file').set_input_files(another_file)
            expect(tab_b.locator('#collection-name')).to_contain_text('Another reused IDs collection')
            tab_a.locator('#graph-scope').click()
            expect(tab_a.locator('#collection-name')).to_contain_text('Another reused IDs collection')
            expect(tab_a.locator('#case-detail')).to_contain_text('Another distinct cause')
            expect(tab_a.locator('#graph-state')).to_be_hidden()
            expect(tab_a.locator('#graph-nodes .type-cause')).to_contain_text('Another distinct cause')
            tab_a.close(); tab_b.close()
            passed('Real native two-tab swaps keep record, source and brief provenance together')

            for mode, url in [('browser',base), ('native',f'http://127.0.0.1:{native.server_port}/')]:
                page.goto(url+'?collection=arduino')
                expect(page.locator('#search-input')).to_have_value('generic esp32', timeout=60000)
                expect(page.locator('#results .result-button').first).to_be_visible(timeout=60000)
                expect(page.locator('.evidence-header')).not_to_contain_text('SYNTHETIC')
                expect(page.locator('.evidence-excerpt strong')).to_have_text('Arduino Nano ESP32')
                expect(page.locator('#collection-disclosure')).to_contain_text('Official Arduino')
                expect(page.locator('#dataset-summary')).to_contain_text('scopes')
                page.locator('#collection-panel summary').click()
                expect(page.locator('#collection-attribution')).to_contain_text('CC BY-SA 4.0')
                with page.expect_download() as template_download:
                    page.locator('#template-download').click()
                validate_pack(json.loads(Path(template_download.value.path()).read_bytes()))
                selected = page.locator('#selected-case-id').inner_text()
                record = next(r for r in official['cases'] if r['id']==selected)
                with page.expect_download() as dl:
                    page.locator('#download-brief').click()
                text = Path(dl.value.path()).read_text(encoding='utf-8')
                for key in ['symptom','equipment','component','cause','check','evidence','manual','section_title',
                            'source_url','source_license','source_author','source_revision','source_sha256','source_excerpt_sha256','scope_note']:
                    assert str(record[key]) in text, key
                assert official['attribution'] in text and 'Relate 1.6.0' in text
                assert 'separate cases' in text
                expect(page.locator('#original-source')).to_have_attribute('href', record['source_url'])
                page.locator('#source-button').click()
                expect(page.locator('.source-text')).to_have_text(record['evidence'])

                file = Path(folder)/'custom.json'; file.write_text(json.dumps(custom), encoding='utf-8')
                page.locator('#collection-file').set_input_files(file)
                expect(page.locator('#search-input')).to_have_value('Custom unique symptom')
                expect(page.locator('#results .result-button')).to_have_count(1)
                expect(page.locator('.evidence-excerpt strong')).to_have_text('Strong')
                expect(page.locator('.evidence-excerpt em')).to_have_text('emphasis')
                expect(page.locator('.evidence-excerpt a')).to_have_count(1)
                expect(page.locator('.evidence-excerpt a')).to_have_text('Official help')
                expect(page.locator('.evidence-excerpt a')).to_have_attribute('href', 'https://support.arduino.cc/hc/en-us/articles/123?x=1&y=2')
                expect(page.locator('.evidence-excerpt a')).to_have_attribute('rel', 'noopener noreferrer')
                for literal in ('[Script](javascript:alert(1))', '[Data](data:text/html,test)', '[Relative](/local)',
                                '[Protocol relative](//example.com)', '[Credentials](https://user:pass@example.com)',
                                '![Never load](https://example.com/image.png)', '`**code stays literal**`'):
                    expect(page.locator('.evidence-excerpt')).to_contain_text(literal)
                page.locator('#source-button').click()
                expect(page.locator('.source-text')).to_have_text(custom['cases'][0]['evidence'])
                assert page.locator('.source-text').text_content() == custom['cases'][0]['evidence']
                with page.expect_download() as raw_brief:
                    page.locator('#download-brief').click()
                assert custom['cases'][0]['evidence'] in Path(raw_brief.value.path()).read_text(encoding='utf-8')
                expect(page.locator('#collection-disclosure')).to_contain_text('Not independently verified')
                assert page.evaluate('window.injected') is None
                assert page.locator('#case-detail img, #case-detail script').count() == 0
                bad = Path(folder)/'bad.json'; bad.write_text(json.dumps(invalid), encoding='utf-8')
                page.locator('#collection-file').set_input_files(bad)
                expect(page.locator('#collection-error')).to_contain_text('previous collection is unchanged')
                expect(page.locator('#search-input')).to_have_value('Custom unique symptom')
                expect(page.locator('#results .result-button')).to_have_count(1)
                hash_file = Path(folder)/'tampered.json'; hash_file.write_text(json.dumps(tampered), encoding='utf-8')
                page.locator('#collection-file').set_input_files(hash_file)
                expect(page.locator('#collection-error')).to_contain_text('source_excerpt_sha256')
                expect(page.locator('#collection-error')).to_contain_text('previous collection is unchanged')
                expect(page.locator('#results .result-button')).to_have_count(1)
                expect(page.locator('#search-input')).to_have_value('Custom unique symptom')
                large_file = Path(folder)/'large.json'; large_file.write_bytes(b' '*(1048576+1))
                page.locator('#collection-file').set_input_files(large_file)
                expect(page.locator('#collection-error')).to_contain_text('1 MiB')
                expect(page.locator('#results .result-button')).to_have_count(1)
                page.locator('#load-synthetic').click()
                expect(page.locator('#search-input')).to_have_value('weak airflow')
                expect(page.locator('#results .result-button')).to_have_count(4)
                expect(page.locator('.evidence-header')).to_contain_text('SYNTHETIC')
                passed(mode+' safe inline Markdown, inert unsafe markup, exact raw source and brief')

                # Hold old search/source/graph responses through the collection swap.
                page.evaluate(r'''() => {
                  const original = window.ManualGraphBrowser?.request;
                  if (original) {
                    window.ManualGraphBrowser.request = async (path,options) => {
                      const result = await original(path,options);
                      if (/\/api\/(search|section|graph)/.test(path) && !window.collectionReleased)
                        await new Promise(resolve => setTimeout(resolve,1200));
                      return result;
                    };
                  } else {
                    const originalFetch = window.fetch;
                    window.fetch = async (path,options) => {
                      const response = await originalFetch(path,options);
                      if (/\/api\/(search|section|graph)/.test(path) && !window.collectionReleased)
                        await new Promise(resolve => setTimeout(resolve,1200));
                      return response;
                    };
                  }
                }''')
                page.locator('#source-button').click()
                page.locator('#graph-scope').click()
                page.locator('#search-input').fill('not charging')
                page.locator('#search-button').click()
                page.locator('#load-arduino').click()
                page.evaluate('window.collectionReleased = true')
                expect(page.locator('#search-input')).to_have_value('generic esp32')
                expect(page.locator('#selected-case-id')).to_contain_text('ARD')
                page.wait_for_timeout(1500)
                assert 'S05' not in page.locator('#selected-case-id').inner_text()
                assert all(n.startswith('ARD') for n in page.locator('#results .result-button').evaluate_all('(nodes) => nodes.map(n=>n.dataset.caseId)'))
                page.set_viewport_size({'width':390,'height':844})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), mode
                page.screenshot(path=str(Path(folder)/f'{mode}-mobile.png'),full_page=True)
                page.set_viewport_size({'width':1440,'height':1000})
                passed(mode+' stale response invalidation and 390px layout')
                # Official selected-case graph and source are the mobile reading path.
                page.locator('#equipment-filter').select_option('NANO-ESP32')
                expect(page.locator('#selected-case-id')).to_have_text('ARD05')
                expect(page.locator('#knowledge-graph')).to_have_attribute('aria-busy','false')
                expect(page.locator('#graph-state')).to_be_hidden()
                for width in (1440, 390, 900, 390, 1440):
                    page.set_viewport_size({'width':width,'height':1000 if width>760 else 844})
                    page.evaluate('() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
                    order = page.evaluate('''() => {
                      const related = document.getElementById('related-section');
                      const detail = document.querySelector('.detail-pane'), graph = document.querySelector('.graph-pane');
                      return {afterDetail:!!(detail.compareDocumentPosition(related)&Node.DOCUMENT_POSITION_FOLLOWING),
                        beforeGraph:!!(related.compareDocumentPosition(graph)&Node.DOCUMENT_POSITION_FOLLOWING),
                        inResults:!!related.closest('.results-pane'),
                        unique:document.querySelectorAll('#related-section').length===1,
                        overflow:document.documentElement.scrollWidth>innerWidth};
                    }''')
                    assert order['unique'] and not order['overflow'], (mode,width,order)
                    assert (order['afterDetail'] and order['beforeGraph']) if width<=760 else order['inResults'], (mode,width,order)
                    labels = page.locator('.node-label').evaluate_all('''nodes => nodes.filter(n => getComputedStyle(n).opacity !== '0').map(n => {
                      const r=n.getBoundingClientRect(), m=n.getScreenCTM();
                      return {text:n.textContent, size:parseFloat(getComputedStyle(n).fontSize)*Math.hypot(m.a,m.b),
                        x:r.x,y:r.y,right:r.right,bottom:r.bottom};
                    })''')
                    assert any('ARD05' in label['text'] for label in labels), (mode,width,labels)
                    assert all(label['size']>=11.9 for label in labels), (mode,width,labels)
                    for i,a in enumerate(labels):
                        for b in labels[i+1:]:
                            assert a['right']<=b['x'] or b['right']<=a['x'] or a['bottom']<=b['y'] or b['bottom']<=a['y'], (mode,width,a,b)
                    if width<=760:
                        sizes = page.locator('.synthetic-label,.source-meta,.source-provenance,.graph-help,.graph-legend,.zoom-level').evaluate_all('(nodes) => nodes.map(n=>parseFloat(getComputedStyle(n).fontSize))')
                        assert min(sizes)>=12, sizes
                passed(mode+' mobile source-before-related DOM order, resize and readable nonoverlapping graph labels')
                if capture_dir is not None:
                    # Capture the existing ready-state walkthrough, never a load frame.
                    page.locator('#equipment-filter').select_option('NANO-ESP32')
                    expect(page.locator('#selected-case-id')).to_have_text('ARD05')
                    expect(page.locator('#results')).to_have_attribute('aria-busy','false')
                    expect(page.locator('#knowledge-graph')).to_have_attribute('aria-busy','false')
                    expect(page.locator('#graph-state')).to_be_hidden()
                    if page.locator('#collection-panel').evaluate('(node) => node.open'):
                        page.locator('#collection-panel summary').click()
                    page.evaluate('() => { document.activeElement?.blur(); window.scrollTo(0,0); }')
                    page.screenshot(path=str(capture_dir/f'{mode}-desktop.png'), full_page=True)
                    page.set_viewport_size({'width':390,'height':844})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), mode
                    page.evaluate('() => { document.activeElement?.blur(); window.scrollTo(0,0); }')
                    page.screenshot(path=str(capture_dir/f'{mode}-mobile.png'), full_page=True)
                    if mode == 'browser':
                        page.locator('#collection-panel summary').click()
                        page.evaluate('() => { document.activeElement?.blur(); window.scrollTo(0,0); }')
                        page.screenshot(path=str(capture_dir/'browser-collection-mobile.png'), full_page=True)
                    page.set_viewport_size({'width':1440,'height':1000})
            # Both large full graphs and dense case neighborhoods must stay usable.
            for mode, url in [('browser',base),('native',native_url)]:
                page.goto(url)
                expect(page.locator('#download-brief')).to_be_visible(timeout=60000)
                page.locator('#collection-panel summary').click()
                maximum = {'schema_version':2,'synthetic':True,'name':'Maximum supported collection','cases':[]}
                for i in range(100):
                    row = copy.deepcopy(demo['cases'][0])
                    row.update(id=f'C{i}', section_id=f'C{i}', equipment_id=f'E{i}', equipment=f'Device {i}',
                               manual=f'Manual {i}', symptom=f'Boundary symptom {i}', aliases='',
                               concepts=[{'id':f'T{i}_{j}','name':f'Concept {i} {j}'} for j in range(32)])
                    maximum['cases'].append(row)
                for dense in (False,True):
                    maximum['name'] = 'Maximum shared collection' if dense else 'Maximum unique collection'
                    if dense:
                        for row in maximum['cases']: row['concepts'][0] = {'id':'shared','name':'Shared boundary concept'}
                    maximum_file = Path(folder)/('maximum-shared.json' if dense else 'maximum-unique.json')
                    maximum_file.write_text(json.dumps(maximum),encoding='utf-8')
                    page.locator('#collection-file').set_input_files(maximum_file)
                    expect(page.locator('#collection-name')).to_contain_text(maximum['name'],timeout=30000)
                    expect(page.locator('#selected-case-id')).to_have_text('C0',timeout=30000)
                    expect(page.locator('#graph-state')).to_be_hidden(timeout=10000)
                    shown = page.locator('#graph-nodes .graph-node').count()
                    assert shown <= 160, (mode,dense,shown)
                    if dense:
                        expect(page.locator('#graph-description')).to_contain_text('160 of 3901 nodes')
                    page.locator('#graph-scope').click(timeout=5000)
                    expect(page.locator('#graph-state')).to_be_hidden(timeout=10000)
                    expect(page.locator('#graph-description')).to_contain_text(f'160 of {3901 if dense else 4000} nodes')
                    expect(page.locator('#graph-description')).to_contain_text('Display limited')
                    assert page.locator('#graph-nodes .graph-node').count() <= 160
                    subset = page.evaluate('''async () => {
                      const graph = window.ManualGraphBrowser ? await window.ManualGraphBrowser.request('/api/graph')
                        : await fetch('/api/graph').then(r=>r.json());
                      const {graphView} = await import('./graph-view.js');
                      const view = graphView(graph,'C0'), ids = new Set(view.nodes.map(n=>n.id));
                      const reversed = graphView({...graph,nodes:[...graph.nodes].reverse(),edges:[...graph.edges].reverse()},'C0');
                      return {total:graph.nodes.length, edges:graph.edges.length, shownEdges:view.edges.length,
                        ids:[...ids], deterministic:JSON.stringify([...ids])===JSON.stringify(reversed.nodes.map(n=>n.id)),
                        honestEdges:view.edges.every(e=>ids.has(e.source)&&ids.has(e.target)) &&
                          view.edges.length===graph.edges.filter(e=>ids.has(e.source)&&ids.has(e.target)).length};
                    }''')
                    assert subset['total'] == (3901 if dense else 4000) and subset['edges'] == 4100
                    assert subset['deterministic'] and subset['honestEdges']
                    assert {'case:C0','equipment:E0','manual:E0','component:E0:filter','symptom:boundary symptom 0',
                            'cause:C0','check:C0','section:C0'} <= set(subset['ids'])
                    expect(page.locator('#graph-description')).to_contain_text(f"{subset['shownEdges']} of 4100 connections")
                    page.locator('#zoom-in').click(timeout=5000)
                    expect(page.locator('#zoom-level')).to_have_text('125%')
                    page.locator('#graph-scope').click(timeout=5000)
                    expect(page.locator('#graph-state')).to_be_hidden(timeout=10000)
                passed(mode+' maximum pack full and dense case graphs have bounded interactive views')
            assert not errors, errors
            assert not external, external
            browser.close()
        print(json.dumps({'channel':channel or 'chromium','checks':checks},indent=2))
    finally:
        for server in servers: server.shutdown(); server.server_close()
        for thread in threads: thread.join()
        original.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--channel')
    parser.add_argument('--capture-dir', type=Path, help='Save ready official ARD05 desktop/mobile views to this directory')
    args=parser.parse_args()
    run(args.channel, args.capture_dir)
