"""Loopback-only HTTP interface to the native ManualGraph engine."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from graph_store import GraphStore
from collection_session import CollectionSession, CollectionChangedError
from knowledge_pack import MAX_BYTES, parse_pack

ROOT = Path(__file__).resolve().parent
STATIC = {'/':('index.html','text/html'), '/index.html':('index.html','text/html'),
          '/app.js':('app.js','text/javascript'), '/style.css':('style.css','text/css')}
for name in ('knowledge-pack.js', 'collection-ui.js', 'brief.js', 'graph-view.js', 'evidence.js', 'graph-labels.js'):
    STATIC['/'+name] = (name, 'text/javascript')
BUNDLED = {
    '/collections/synthetic.json': ROOT/'manuals.json',
    '/collections/arduino.json': ROOT/'examples/arduino-official/arduino-official.json',
    '/collections/template.json': ROOT/'examples/template.json',
}


def make_server(store, port=8765):
    session = CollectionSession(store)
    class Handler(BaseHTTPRequestHandler):
        server_version = 'ManualGraph/0.2'

        def setup(self):
            super().setup()
            # Browsers may preconnect without sending a request. Bound their
            # lifetime so server_close can join workers and release the store.
            self.connection.settimeout(2)

        def log_message(self, *args):
            # Queries can contain sensitive user text; don't log request URLs.
            pass

        def send_payload(self, status, body, kind='application/json'):
            if kind == 'application/json' and not isinstance(body, bytes):
                body=json.dumps(body,ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type',kind+'; charset=utf-8')
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)

        def do_HEAD(self): self.do_GET()

        def local_request(self, require_origin=False):
            allowed={f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}
            host = self.headers.get('Host','').lower()
            origin = self.headers.get('Origin')
            if host not in allowed or (origin is not None and origin != 'http://'+host):
                self.send_payload(403, {'error':'Use the same-origin local application address.'})
                return False
            if require_origin and self.headers.get('Sec-Fetch-Site') not in (None, 'same-origin', 'none'):
                self.send_payload(403, {'error':'Collection imports require a same-origin request.'})
                return False
            return True

        def do_POST(self):
            if not self.local_request(True): return
            if self.path != '/api/collection':
                self.send_payload(404, {'error':'Not found.'})
                return
            if self.headers.get_content_type() != 'application/json':
                self.send_payload(415, {'error':'Use application/json for collection imports.'})
                return
            lengths = self.headers.get_all('Content-Length', [])
            if self.headers.get('Transfer-Encoding') or len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit():
                self.send_payload(400, {'error':'Provide one valid Content-Length; transfer encoding is not supported.'})
                return
            significant = lengths[0].lstrip('0') or '0'
            if len(significant) > 7:
                self.send_payload(413, {'error':'Collection exceeds 1 MiB UTF-8 limit.'})
                return
            length = int(significant)
            if length > MAX_BYTES:
                self.send_payload(413, {'error':'Collection exceeds 1 MiB UTF-8 limit.'})
                return
            try:
                raw = self.rfile.read(length)
                if len(raw) != length:
                    raise ValueError('Incomplete collection body.')
                self.send_payload(200, session.import_pack(parse_pack(raw)))
            except (ValueError, UnicodeError) as exc:
                self.send_payload(400, {'error':str(exc)})
            except TimeoutError:
                self.send_payload(408, {'error':'Collection upload timed out; the previous collection is unchanged.'})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception:
                logging.exception('Collection import failed')
                self.send_payload(500, {'error':'Collection could not be loaded; the previous collection is unchanged.'})

        def do_GET(self):
            if not self.local_request(): return
            if len(self.path)>4096:
                self.send_payload(414,{'error':'Request URL is too long.'})
                return
            url=urlsplit(self.path)
            params=parse_qs(url.query,keep_blank_values=True)
            value=lambda key:params.get(key,[''])[0]
            try:
                if url.path in STATIC:
                    file,kind=STATIC[url.path]
                    self.send_payload(200,(ROOT/'static'/file).read_bytes(),kind)
                    return
                if url.path in BUNDLED:
                    self.send_payload(200, BUNDLED[url.path].read_bytes())
                    return
                if url.path == '/api/health': payload=session.health()
                elif url.path == '/api/equipment': payload={'equipment':session.equipment(expected_collection=value('_collection'))}
                elif url.path == '/api/search': payload=session.search(value('q'),value('equipment'),expected_collection=value('_collection'))
                elif url.path == '/api/graph': payload=session.graph(value('case'),expected_collection=value('_collection'))
                elif url.path == '/api/section': payload=session.section(value('id'),expected_collection=value('_collection'))
                else:
                    self.send_payload(404,{'error':'Not found.'})
                    return
                self.send_payload(200,payload)
            except CollectionChangedError as exc:
                self.send_payload(409, {'error':str(exc)})
            except KeyError:
                self.send_payload(404,{'error':'Requested evidence was not found.'})
            except ValueError as exc:
                self.send_payload(400,{'error':str(exc)})
            except (BrokenPipeError,ConnectionResetError):
                pass
            except Exception:
                logging.exception('Local request failed')
                self.send_payload(500,{'error':'The local engine could not complete this request. Retry or restart the app.'})

    class CollectionServer(ThreadingHTTPServer):
        def server_close(self):
            super().server_close()
            session.close()
    server=CollectionServer(('127.0.0.1',port),Handler)
    server.session = session
    # Finish active requests before closing the database on normal shutdown.
    server.daemon_threads=False
    return server


def main():
    parser=argparse.ArgumentParser(description='ManualGraph: local evidence-backed knowledge collections')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--db',default=None,help='Persistent store path or :memory:; required with --data')
    parser.add_argument('--data',type=Path,help='Validated knowledge pack JSON; use a new or matching --db path')
    args=parser.parse_args()
    if args.data and args.db is None:
        parser.error('--data requires an explicit --db new or matching path.')
    try:
        with GraphStore(args.db or str(ROOT/'data'/'manualgraph.rl'), data_path=args.data) as store:
            with make_server(store,args.port) as server:
                print(f'ManualGraph · Relate {store.health()["version"]} · http://127.0.0.1:{server.server_port}',flush=True)
                print(store.collection['disclosure']+' Press Ctrl+C to stop.',flush=True)
                try: server.serve_forever()
                except KeyboardInterrupt: pass
    except Exception as exc:
        parser.exit(1,f'ManualGraph startup failed: {exc}\n')


if __name__=='__main__': main()
