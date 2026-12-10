from concurrent.futures import ThreadPoolExecutor
import http.client
import json
from pathlib import Path
import subprocess
import socket
import sys
import threading
import unittest
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError

from app import make_server
from graph_store import GraphStore


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store=GraphStore()
        cls.server=make_server(cls.store,0)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base=f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.store.close()

    def get(self,path):
        with urlopen(self.base+path,timeout=10) as response:
            return json.load(response)

    def test_health_and_equipment(self):
        self.assertEqual(self.get('/api/health')['engine'],'Relate')
        self.assertEqual(len(self.get('/api/equipment')['equipment']),6)

    def test_api_query_and_source(self):
        result=self.get('/api/search?'+urlencode({'q':'weak airflow','equipment':'AP-01'}))
        self.assertEqual(len(result['results']),2)
        self.assertEqual(self.get('/api/section?id=S01')['text'],result['results'][0]['evidence'])
        self.assertGreater(len(self.get('/api/graph?case=S01')['edges']),0)

    def test_http_concurrency(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda _:self.get('/api/search?q=not%20charging'),range(16)))
        self.assertTrue(all(r['results'][0]['id']=='S05' for r in results))

    def test_oversized_query_is_rejected(self):
        with self.assertRaises(HTTPError) as error:
            self.get('/api/search?q='+'a'*201)
        self.assertEqual(error.exception.code,400)
        self.assertIn('error',json.load(error.exception))

    def test_unknown_sources_and_private_paths_are_not_served(self):
        for path in ('/api/section?id=missing','/api/graph?case=missing','/manuals.json','/../graph_store.py','/%2e%2e/graph_store.py','/api/missing'):
            with self.subTest(path=path), self.assertRaises(HTTPError) as error:
                self.get(path)
            self.assertEqual(error.exception.code,404)

    def test_host_header_is_restricted_to_loopback(self):
        conn=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        try:
            conn.request('GET','/api/health',headers={'Host':'untrusted.example'})
            self.assertEqual(conn.getresponse().status,403)
        finally:conn.close()

    def test_response_security_headers(self):
        with urlopen(self.base+'/api/health',timeout=5) as response:
            self.assertEqual(response.headers['X-Content-Type-Options'],'nosniff')
            self.assertIn("connect-src 'self'",response.headers['Content-Security-Policy'])
            self.assertIsNone(response.headers.get('Access-Control-Allow-Origin'))

    def test_idle_browser_preconnection_cannot_block_shutdown(self):
        server=make_server(self.store,0)
        accepted=threading.Event()
        process=server.process_request
        def tracked(*args):
            process(*args)
            accepted.set()
        server.process_request=tracked
        serving=threading.Thread(target=server.serve_forever,daemon=True)
        serving.start()
        client=socket.create_connection(server.server_address,timeout=5)
        finished=threading.Event()
        def close_server():
            server.server_close()
            finished.set()
        try:
            self.assertTrue(accepted.wait(2))
            server.shutdown()
            closing=threading.Thread(target=close_server,daemon=True)
            closing.start()
            closed_without_client_help=finished.wait(4)
        finally:
            client.close()
            serving.join(2)
            finished.wait(2)
        self.assertTrue(closed_without_client_help,'An idle client blocked server/database shutdown')


class OfflineTests(unittest.TestCase):
    def test_core_works_when_python_network_connections_are_denied(self):
        code='''
import sys
def deny(event,args):
    if event in ('socket.connect','socket.getaddrinfo'):
        raise RuntimeError('Network disabled during core check')
sys.addaudithook(deny)
from graph_store import GraphStore
with GraphStore() as store:
    assert store.search('weak airflow')['results']
    assert store.graph('S01')['edges']
    assert store.section('S01')['synthetic']
print('Core passed with Python socket connect/DNS denied')
'''
        result=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1],capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)


if __name__=='__main__':unittest.main()
