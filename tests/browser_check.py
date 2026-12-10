"""Real browser integration checks; starts an ephemeral local native server."""
import argparse
import json
from pathlib import Path
import sys
import threading
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app import make_server
from graph_store import GraphStore
from playwright.sync_api import sync_playwright, expect


def run(channel=None):
    report={'checks':[], 'external_requests':[], 'page_errors':[], 'console_errors':[]}
    reports=ROOT/'reports'
    reports.mkdir(exist_ok=True)
    def passed(name):
        report['checks'].append({'name':name,'status':'passed'})
        print('PASS',name,flush=True)
    with GraphStore() as store, make_server(store,0) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(channel=channel,headless=True)
                report['browser']=browser.version
                report['channel']=channel or 'chromium'
                context=browser.new_context(viewport={'width':1440,'height':1000},device_scale_factor=1)
                def guard(route):
                    url=route.request.url
                    if urlsplit(url).hostname != '127.0.0.1':
                        report['external_requests'].append(url)
                        route.abort()
                    else: route.continue_()
                context.route('**/*',guard)
                page=context.new_page()
                page.on('pageerror',lambda error:report['page_errors'].append(str(error)))
                page.on('console',lambda msg:report['console_errors'].append(msg.text) if msg.type=='error' else None)
                page.goto(f'http://127.0.0.1:{server.server_port}',wait_until='networkidle')
                expect(page.locator('#engine-label')).to_contain_text('Relate')
                expect(page.locator('#results .result-button')).to_have_count(4)
                expect(page.locator('#graph-nodes .graph-node')).to_have_count(len(store.graph('S01')['nodes']))
                passed('native health, initial search and real graph rendered')
                page.locator('#equipment-filter').select_option('AP-01')
                expect(page.locator('#results .result-button')).to_have_count(2)
                expect(page.locator('#selected-case-id')).to_have_text('S01')
                passed('equipment filter preserves two AP-01 cases')
                page.locator('#source-button').click()
                expect(page.locator('.source-text')).to_have_text(store.section('S01')['text'])
                passed('source toggle displays exact native evidence')
                # Hold real endpoint responses to reproduce rapid user actions.
                page.locator('#results [data-case-id="S01"]').click()
                source_routes=[]
                def hold_source(route): source_routes.append(route)
                page.route('**/api/section?*',hold_source)
                page.locator('#source-button').click()
                expect(page.locator('#source-content')).to_have_attribute('aria-busy','true')
                page.locator('#source-button').click()
                page.locator('#source-button').click()
                # Let the intentionally cancelled request's rejection microtask run.
                page.wait_for_timeout(150)
                expect(page.locator('#source-content')).to_have_attribute('aria-busy','true')
                expect(page.locator('#source-content')).to_contain_text('Loading the exact source text')
                assert len(source_routes)>=2
                source_routes[-1].fulfill(status=200,content_type='application/json',body=json.dumps(store.section('S01')))
                page.unroute('**/api/section?*',hold_source)
                expect(page.locator('.source-text')).to_have_text(store.section('S01')['text'])
                passed('rapid source collapse/reopen ignores superseded aborts')
                page.locator('#zoom-in').click()
                expect(page.locator('#zoom-level')).to_have_text('125%')
                page.locator('#graph-reset').click()
                expect(page.locator('#zoom-level')).to_have_text('100%')
                transform=page.locator('#graph-transform').get_attribute('transform')
                page.locator('#knowledge-graph').focus()
                page.keyboard.press('ArrowRight')
                assert transform != page.locator('#graph-transform').get_attribute('transform')
                page.keyboard.press('Home')
                concept=page.get_by_role('button',name='Concept: Airflow restriction. Press Enter to inspect.',exact=True)
                concept.focus()
                page.keyboard.press('Enter')
                expect(page.locator('#node-inspector')).to_contain_text('Airflow restriction')
                passed('graph zoom, reset, keyboard pan and node inspection')
                page.screenshot(path=str(reports/'desktop.png'),full_page=True)
                page.locator('#related-results [data-case-id="S06"]').click()
                expect(page.locator('#selected-case-id')).to_have_text('S06')
                expect(page.locator('#case-detail')).to_contain_text('Full dust bin')
                page.locator('#source-button').click()
                expect(page.locator('.source-text')).to_have_text(store.section('S06')['text'])
                passed('related case keeps robot-vacuum cause and exact source')
                page.locator('#graph-scope').click()
                expect(page.locator('#graph-nodes .graph-node')).to_have_count(store.health()['node_count'])
                passed('full graph contains every native application node')
                page.locator('#equipment-filter').select_option('RV-02')
                page.locator('#search-input').fill('poor pickup')
                page.locator('#search-input').press('Enter')
                expect(page.locator('#results .result-button')).to_have_count(2)
                expect(page.locator('#search-summary')).to_contain_text('poor pickup')
                passed('alias search through actual backend')
                page.locator('#search-input').fill('quantum banana')
                page.locator('#search-input').press('Enter')
                expect(page.locator('#results')).to_contain_text('No matching cases')
                expect(page.locator('#selected-case-id')).to_have_text('')
                passed('empty search clears stale evidence selection')
                payload='<img src=x onerror=alert(1)>'
                page.locator('#search-input').fill(payload)
                page.locator('#search-input').press('Enter')
                expect(page.locator('#search-summary')).to_contain_text(payload)
                assert page.locator('#search-summary img').count()==0
                passed('untrusted query is rendered as text')
                assert not report['page_errors'],report['page_errors']
                assert not report['console_errors'],report['console_errors']
                assert not report['external_requests'],report['external_requests']
                passed('no runtime errors or external requests during normal flows')
                # Explicitly exercise the displayed server-error recovery path.
                def unavailable(route): route.fulfill(status=503,content_type='application/json',body='{"error":"Deliberate browser test outage"}')
                page.route('**/api/search?*',unavailable)
                page.locator('#search-input').fill('not charging')
                page.locator('#search-input').press('Enter')
                expect(page.locator('#results')).to_contain_text('Search unavailable')
                page.unroute('**/api/search?*',unavailable)
                page.locator('#results').get_by_role('button',name='Try again',exact=True).click()
                expect(page.locator('#results .result-button')).to_have_count(1)
                expect(page.locator('#selected-case-id')).to_have_text('S05')
                passed('HTTP error message and retry recover')
                page.set_viewport_size({'width':390,'height':844})
                page.locator('#equipment-filter').select_option('AP-01')
                # This change searches the previous text. Hold that response so
                # Enter must start a replacement rather than wait for completion.
                # The first change above may be fast; explicitly reselect via RV.
                page.locator('#equipment-filter').select_option('RV-02')
                expect(page.locator('#results .result-button')).to_have_count(1)
                pending_search=[]
                def hold_previous_search(route):
                    if 'q=not+charging' in route.request.url and 'equipment=AP-01' in route.request.url:
                        pending_search.append(route)
                    else: route.continue_()
                page.route('**/api/search?*',hold_previous_search)
                page.locator('#equipment-filter').select_option('AP-01')
                expect(page.locator('#results')).to_have_attribute('aria-busy','true')
                page.locator('#search-input').fill('weak airflow')
                page.locator('#search-input').press('Enter')
                expect(page.locator('#results .result-button')).to_have_count(2)
                assert pending_search
                page.unroute('**/api/search?*',hold_previous_search)
                passed('new Enter search supersedes a pending equipment query')
                graph_routes=[]
                def hold_graph(route): graph_routes.append(route)
                page.route('**/api/graph?*',hold_graph)
                page.locator('#results [data-case-id="S02"]').click()
                expect(page.locator('#selected-case-id')).to_have_text('S02')
                assert page.locator('.case-title').evaluate('(node)=>{const r=node.getBoundingClientRect();return r.top>=0 && r.top<innerHeight}')
                expect(page.locator('#graph-nodes .graph-node')).to_have_count(0)
                expect(page.locator('#node-inspector')).to_contain_text('Select a node')
                page.wait_for_timeout(100)
                assert graph_routes
                graph_routes[-1].fulfill(status=503,content_type='application/json',body='{"error":"Deliberate graph test outage"}')
                expect(page.locator('#graph-state')).to_contain_text('Deliberate graph test outage')
                expect(page.locator('#graph-nodes .graph-node')).to_have_count(0)
                page.unroute('**/api/graph?*',hold_graph)
                page.locator('#graph-state').get_by_role('button',name='Retry graph',exact=True).click()
                expect(page.locator('#graph-nodes .graph-node')).to_have_count(len(store.graph('S02')['nodes']))
                passed('graph loading and failure remove stale keyboard nodes; retry recovers')
                page.locator('#source-button').click()
                expect(page.locator('.source-text')).to_have_text(store.section('S02')['text'])
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                page.evaluate('window.scrollTo(0, 0)')
                page.screenshot(path=str(reports/'mobile.png'),full_page=True)
                passed('390px layout: no horizontal overflow; case scroll and source work')
                assert not report['page_errors']
                assert not report['external_requests']
                # A deliberate 503 is expected to produce one browser console error.
                report['expected_console_errors']=[x for x in report['console_errors'] if '503' in x]
                unexpected=[x for x in report['console_errors'] if '503' not in x]
                assert not unexpected,unexpected
                context.close()
                browser.close()
        finally:
            server.shutdown()
            thread.join(timeout=5)
    report['status']='passed'
    (reports/'browser-check.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(f'{len(report["checks"])} browser checks passed')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--channel',default=None)
    args=parser.parse_args()
    run(args.channel)
