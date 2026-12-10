"""Native, thread-confined Relate storage and provenance-preserving retrieval."""
from concurrent.futures import Future
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import threading
import time
from knowledge_pack import canonical, collection_info, parse_pack, validate_pack, PROVENANCE_FIELDS, MAX_BYTES

# Also applied by the launch scripts; no network service is needed at runtime.
os.environ['RELATE_TELEMETRY'] = '0'
import relate

DATA = Path(__file__).with_name('manuals.json')
STOP_WORDS = {'the', 'a', 'an', 'and', 'is', 'it', 'my', 'of', 'to', 'with', 'in'}


def tokens(text):
    return set(re.findall(r'[a-z0-9]+', text.lower())) - STOP_WORDS


def score_case(query, row, aliases=True):
    """Require all meaningful query tokens; expose a deterministic lexical score."""
    terms = tokens(query)
    primary = ' '.join(str(row[k]) for k in ('equipment', 'component', 'symptom', 'cause'))
    searchable = primary + (' ' + row.get('aliases', '') if aliases else '')
    if not terms or not terms <= tokens(searchable):
        return 0
    return 10 * len(terms & tokens(row['symptom'])) + 3 * len(terms & tokens(primary)) + len(terms)


PATH_QUERY = """
MATCH (e:Equipment)-[:HAS_CASE]->(r:Case)-[:ON_COMPONENT]->(p:Component),
      (r)-[:HAS_SYMPTOM]->(s:Symptom),
      (r)-[:MAY_INDICATE]->(c:Cause)-[:CHECK]->(k:Check),
      (e)-[:DOCUMENTED_BY]->(m:Manual)-[:HAS_SECTION]->(x:Section)-[:SUPPORTS]->(r)
WHERE ($equipment = '' OR e.code = $equipment)
RETURN r.case_id AS id, e.code AS equipment_id, e.name AS equipment,
       p.name AS component, s.name AS symptom, c.name AS cause,
       k.name AS check, x.section_id AS section_id, x.name AS section_title,
       m.name AS manual, x.text AS evidence, r.aliases AS aliases, r.provenance AS provenance
ORDER BY r.case_id
"""

CONCEPT_QUERY = """
MATCH (r:Case)-[:ABOUT]->(c:Concept)
RETURN r.case_id AS case_id, c.code AS id, c.name AS name
"""


class GraphStore:
    """All connect/execute/close calls run on exactly one owner thread."""
    def __init__(self, path=':memory:', data_path=None, *, data=None):
        self.path = str(path)
        self.data_path = Path(data_path or DATA)
        if data is not None and data_path is not None:
            raise ValueError('Use data or data_path, not both.')
        # Validate before opening any durable file or starting an owner thread.
        if data is None:
            with self.data_path.open('rb') as source:
                self._raw = source.read(MAX_BYTES + 1)
        else:
            self._raw = canonical(validate_pack(data))
        self._data = parse_pack(self._raw)
        self.collection = collection_info(self._data)
        self._jobs = queue.Queue()
        self._lock = threading.Lock()
        self._closed = False
        self._ready = Future()
        self._thread = threading.Thread(target=self._run, name='manualgraph-database', daemon=True)
        self._thread.start()
        try:
            self._ready.result(timeout=60)
        except BaseException:
            self.close()
            raise

    def _run(self):
        conn = None
        try:
            if self.path != ':memory:':
                Path(self.path).parent.mkdir(parents=True, exist_ok=True)
            conn = relate.connect(self.path)
            self._seed(conn)
            self._ready.set_result(True)
            while True:
                job = self._jobs.get()
                if job is None:
                    break
                operation, future = job
                try:
                    future.set_result(operation(conn))
                except Exception as exc:
                    future.set_exception(exc)
        except Exception as exc:
            if not self._ready.done():
                self._ready.set_exception(exc)
        finally:
            if conn is not None:
                conn.close()

    def _submit(self, operation):
        future = Future()
        with self._lock:
            if self._closed:
                raise RuntimeError('Database is closed')
            self._jobs.put((operation, future))
        return future.result(timeout=30)

    def close(self):
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._jobs.put(None)
        self._thread.join(timeout=60)
        if self._thread.is_alive():
            raise RuntimeError('Database worker did not close')

    def __enter__(self): return self
    def __exit__(self, *_): self.close()

    def _seed(self, conn):
        raw, data = self._raw, self._data
        cases = data['cases']
        digest = hashlib.sha256(raw).hexdigest()
        existing = list(conn.execute('MATCH (n:Dataset) RETURN n.fingerprint AS fingerprint'))
        if existing:
            if len(existing) != 1 or existing[0]['fingerprint'] != digest:
                raise ValueError('The dataset changed; use a new --db path to rebuild safely.')
            return
        if conn.execute('MATCH (n) RETURN count(n) AS n').single()['n']:
            raise ValueError('Refusing to seed an unrelated dataset; use a new --db path.')
        nodes, edges = {}, set()
        def node(kind, key, name, **props):
            nodes[key] = dict(key=key, kind=kind, name=name, **props)
            return key
        def edge(a, relation, b): edges.add((a, relation, b))
        for r in cases:
            sid, eid = r['id'], r['equipment_id']
            e = node('Equipment', 'equipment:'+eid, r['equipment'], code=eid)
            m = node('Manual', 'manual:'+eid, r['manual'])
            p = node('Component', 'component:'+eid+':'+r['component'].lower(), r['component'])
            case = node('Case', 'case:'+sid, sid+' · '+r['symptom'], case_id=sid, aliases=r['aliases'],
                        provenance=json.dumps({k:r[k] for k in PROVENANCE_FIELDS if k in r}, ensure_ascii=False))
            s = node('Symptom', 'symptom:'+r['symptom'].lower(), r['symptom'])
            c = node('Cause', 'cause:'+sid, r['cause'])
            k = node('Check', 'check:'+sid, r['check'])
            x = node('Section', 'section:'+sid, r['section_title'], section_id=sid, text=r['evidence'])
            for a,rel,b in [(e,'HAS_CASE',case),(e,'HAS_PART',p),(case,'ON_COMPONENT',p),(case,'HAS_SYMPTOM',s),(case,'MAY_INDICATE',c),(c,'CHECK',k),(e,'DOCUMENTED_BY',m),(m,'HAS_SECTION',x),(x,'SUPPORTS',case)]:
                edge(a,rel,b)
            for concept in r['concepts']:
                t = node('Concept', 'concept:'+concept['id'], concept['name'], code=concept['id'])
                edge(case,'ABOUT',t)
        conn.autocommit = False
        try:
            for n in nodes.values():
                # Labels/field names come only from this fixed schema, values are parameters.
                props = ', '.join(f'{key}: ${key}' for key in n)
                conn.execute(f'CREATE (n:{n["kind"]} {{{props}}})', n)
            for a, rel, b in sorted(edges):
                conn.execute(f'MATCH (a {{key: $a}}), (b {{key: $b}}) CREATE (a)-[:{rel}]->(b)', {'a':a,'b':b})
            conn.execute('CREATE (:Dataset {fingerprint: $fingerprint, schema_version: 2})', {'fingerprint':digest})
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.autocommit = True

    def health(self):
        def read(conn):
            counts = {}
            for label, field in [('Equipment','equipment_count'),('Case','case_count')]:
                counts[field] = conn.execute(f'MATCH (n:{label}) RETURN count(n) AS n').single()['n']
            counts['node_count'] = conn.execute('MATCH (n) WHERE n.key IS NOT NULL RETURN count(n) AS n').single()['n']
            counts['edge_count'] = conn.execute('MATCH ()-[r]->() RETURN count(r) AS n').single()['n']
            return dict(status='ok', engine='Relate', version=relate.__version__, collection=dict(self.collection), **counts)
        return self._submit(read)

    def equipment(self):
        return self._submit(lambda c: [dict(r) for r in c.execute('MATCH (e:Equipment) RETURN e.code AS id, e.name AS name ORDER BY e.code')])

    @staticmethod
    def _paths(conn, equipment=''):
        rows = [dict(r) for r in conn.execute(PATH_QUERY, {'equipment':equipment})]
        concepts = {}
        for r in conn.execute(CONCEPT_QUERY):
            concepts.setdefault(r['case_id'], []).append({'id':r['id'],'name':r['name']})
        for r in rows:
            r.update(json.loads(r.pop('provenance', None) or '{}'))
            r['concepts'] = concepts.get(r['id'], [])
        return rows

    def search(self, query, equipment='', *, aliases=True):
        if not isinstance(query,str) or len(query) > 200:
            raise ValueError('Query must be at most 200 characters')
        if not isinstance(equipment,str) or len(equipment)>80:
            raise ValueError('Invalid equipment filter')
        started = time.perf_counter()
        def read(conn):
            direct = []
            for row in self._paths(conn, equipment):
                score = score_case(query,row,aliases)
                if score:
                    direct.append(dict(row, score=score))
            direct.sort(key=lambda r:(-r['score'],r['id']))
            related_ids = {}
            if direct:
                # Query the actual shared Concept graph, preserving source/destination cases.
                links = conn.execute('''MATCH (a:Case)-[:ABOUT]->(c:Concept)<-[:ABOUT]-(b:Case)
                    WHERE a.case_id IN $ids AND a.case_id <> b.case_id
                    RETURN b.case_id AS id, c.name AS via''', {'ids':[r['id'] for r in direct]})
                for link in links:
                    related_ids.setdefault(link['id'],set()).add(link['via'])
            direct_ids = {r['id'] for r in direct}
            related = [dict(row, score=0, related_via=sorted(related_ids[row['id']]))
                       for row in self._paths(conn) if row['id'] in related_ids and row['id'] not in direct_ids] if related_ids else []
            for row in direct+related:
                row.pop('aliases',None)
            return {'query':query, 'results':direct, 'related':related, 'engine':'Relate', 'version':relate.__version__,
                    'collection':dict(self.collection),
                    'elapsed_ms':round((time.perf_counter()-started)*1000,2)}
        return self._submit(read)

    def section(self, section_id):
        def read(conn):
            rows = list(conn.execute('''MATCH (e:Equipment)-[:DOCUMENTED_BY]->(m:Manual)-[:HAS_SECTION]->(s:Section)-[:SUPPORTS]->(r:Case)
              WHERE s.section_id = $id
              RETURN s.section_id AS id, s.name AS title, s.text AS text, m.name AS manual, e.name AS equipment, r.provenance AS provenance''', {'id':section_id}))
            if not rows: raise KeyError('Source section not found')
            row = dict(rows[0])
            row.update(json.loads(row.pop('provenance', None) or '{}'))
            return dict(row, synthetic=self.collection['synthetic'])
        return self._submit(read)

    def graph(self, case_id=''):
        def read(conn):
            paths = self._paths(conn)
            chosen = {r['id'] for r in paths}
            if case_id:
                if case_id not in chosen: raise KeyError('Case not found')
                chosen = {case_id}
                chosen.update(r['id'] for r in conn.execute('''MATCH (a:Case)-[:ABOUT]->(:Concept)<-[:ABOUT]-(b:Case)
                     WHERE a.case_id = $id RETURN b.case_id AS id''',{'id':case_id}))
            # Associate each native node with the cases whose evidence path uses it.
            membership = {}
            for r in paths:
                if r['id'] not in chosen: continue
                sid,eid=r['id'],r['equipment_id']
                keys=['equipment:'+eid,'manual:'+eid,'component:'+eid+':'+r['component'].lower(),
                      'case:'+sid,'symptom:'+r['symptom'].lower(),'cause:'+sid,'check:'+sid,'section:'+sid]
                keys += ['concept:'+c['id'] for c in r['concepts']]
                for key in keys: membership.setdefault(key,set()).add(sid)
            raw = conn.execute('''MATCH (a)-[r]->(b)
                RETURN a.key AS source, a.name AS source_name, a.kind AS source_type,
                       b.key AS target, b.name AS target_name, b.kind AS target_type, type(r) AS label''')
            nodes,edges={},[]
            for row in raw:
                if row['source'] not in membership or row['target'] not in membership: continue
                # Shared equipment/manual nodes must not pull in unselected evidence.
                if not membership[row['source']] & membership[row['target']]: continue
                for side in ('source','target'):
                    key=row[side]
                    nodes[key]={'id':key,'label':row[side+'_name'],'type':row[side+'_type'],'case_ids':sorted(membership[key])}
                edges.append({key:row[key] for key in ('source','target','label')})
            return {'nodes':list(nodes.values()),'edges':edges,'selected_case':case_id or None}
        return self._submit(read)
