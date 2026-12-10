"""Loopback-only HTTP interface to the native ManualGraph engine."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from graph_store import GraphStore

ROOT = Path(__file__).resolve().parent
STATIC = {'/':('index.html','text/html'), '/index.html':('index.html','text/html'),
          '/app.js':('app.js','text/javascript'), '/style.css':('style.css','text/css')}


def make_server(store, port=8765):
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
            if kind == 'application/json':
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

        def do_GET(self):
            allowed={f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}
            if self.headers.get('Host','').lower() not in allowed:
                self.send_payload(403,{'error':'Use the local application address.'})
                return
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
                if url.path == '/api/health': payload=store.health()
                elif url.path == '/api/equipment': payload={'equipment':store.equipment()}
                elif url.path == '/api/search': payload=store.search(value('q'),value('equipment'))
                elif url.path == '/api/graph': payload=store.graph(value('case'))
                elif url.path == '/api/section': payload=store.section(value('id'))
                else:
                    self.send_payload(404,{'error':'Not found.'})
                    return
                self.send_payload(200,payload)
            except KeyError:
                self.send_payload(404,{'error':'Requested evidence was not found.'})
            except ValueError as exc:
                self.send_payload(400,{'error':str(exc)})
            except (BrokenPipeError,ConnectionResetError):
                pass
            except Exception:
                logging.exception('Local request failed')
                self.send_payload(500,{'error':'The local engine could not complete this request. Retry or restart the app.'})

    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    # Finish active requests before closing the database on normal shutdown.
    server.daemon_threads=False
    return server


def main():
    parser=argparse.ArgumentParser(description='ManualGraph: offline synthetic equipment knowledge')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--db',default=str(ROOT/'data'/'manualgraph.rl'),help='Persistent store path or :memory:')
    args=parser.parse_args()
    try:
        with GraphStore(args.db) as store:
            with make_server(store,args.port) as server:
                print(f'ManualGraph · Relate {store.health()["version"]} · http://127.0.0.1:{server.server_port}',flush=True)
                print('Synthetic data. Press Ctrl+C to stop.',flush=True)
                try: server.serve_forever()
                except KeyboardInterrupt: pass
    except Exception as exc:
        parser.exit(1,f'ManualGraph startup failed: {exc}\n')


if __name__=='__main__': main()
