// Browser counterpart of graph_store.py. Every read executes against Relate;
// only lexical scoring and response shaping happen in JavaScript.
import init, { RelateDb } from './vendor/relate/relate.js';
import { MAX_BYTES, preparePack, parsePack, sha256, PROVENANCE_FIELDS } from './knowledge-pack.js';

const STOP_WORDS = new Set(['the', 'a', 'an', 'and', 'is', 'it', 'my', 'of', 'to', 'with', 'in']);
const tokens = text => new Set((text.toLowerCase().match(/[a-z0-9]+/g) || []).filter(term => !STOP_WORDS.has(term)));
const compare = (a, b) => a < b ? -1 : a > b ? 1 : 0;

const PATH_QUERY = `
MATCH (e:Equipment)-[:HAS_CASE]->(r:Case)-[:ON_COMPONENT]->(p:Component),
      (r)-[:HAS_SYMPTOM]->(s:Symptom),
      (r)-[:MAY_INDICATE]->(c:Cause)-[:CHECK]->(k:Check),
      (e)-[:DOCUMENTED_BY]->(m:Manual)-[:HAS_SECTION]->(x:Section)-[:SUPPORTS]->(r)
WHERE ($equipment = '' OR e.code = $equipment)
RETURN r.case_id AS id, e.code AS equipment_id, e.name AS equipment,
       p.name AS component, s.name AS symptom, c.name AS cause,
       k.name AS check, x.section_id AS section_id, x.name AS section_title,
       m.name AS manual, x.text AS evidence, r.aliases AS aliases, r.provenance AS provenance
ORDER BY r.case_id`;
const CONCEPT_QUERY = `MATCH (r:Case)-[:ABOUT]->(c:Concept)
RETURN r.case_id AS case_id, c.code AS id, c.name AS name`;

function apiError(message, status) {
  return Object.assign(new Error(message), {status});
}

function scoreCase(query, row, aliases = true) {
  const terms = tokens(query);
  const primary = ['equipment', 'component', 'symptom', 'cause'].map(key => row[key]).join(' ');
  const searchable = tokens(primary + (aliases ? ` ${row.aliases || ''}` : ''));
  if (!terms.size || [...terms].some(term => !searchable.has(term))) return 0;
  const symptom = tokens(row.symptom), main = tokens(primary);
  return [...terms].reduce((score, term) => score + 10 * Number(symptom.has(term)) + 3 * Number(main.has(term)) + 1, 0);
}

export class BrowserGraphStore {
  static async open(input) {
    await init();
    let raw;
    if (input === undefined) {
      const response = await fetch(new URL('./manuals.json', import.meta.url));
      if (!response.ok) throw new Error(`Could not load the bundled collection (${response.status}).`);
      raw = await response.arrayBuffer();
      if (raw.byteLength > MAX_BYTES) throw apiError('Collection exceeds 1 MiB UTF-8 limit.',400);
      input = parsePack(new TextDecoder('utf-8',{fatal:true}).decode(raw));
    }
    const prepared = await preparePack(input);
    const store = new BrowserGraphStore(new RelateDb());
    try {
      store.collection = prepared.collection;
      store.seed(prepared.data, raw ? await sha256(raw) : prepared.fingerprint);
      return store;
    } catch (error) {
      store.close();
      throw error;
    }
  }

  constructor(db) {
    this.db = db;
  }

  execute(query, params = {}) {
    if (!this.db) throw new Error('Database is closed');
    const envelope = JSON.parse(this.db.execute(query, JSON.stringify(params)));
    // Statement failures are returned as JSON, not thrown by the WASM binding.
    if (envelope.error) throw new Error(envelope.error);
    if (!Array.isArray(envelope.rows)) throw new Error('The browser engine returned an unreadable response.');
    return envelope.rows;
  }

  close() {
    if (this.db) {
      this.db.free();
      this.db = null;
    }
  }

  seed(data, fingerprint) {
    const cases = data.cases;
    const nodes = new Map(), edges = new Map();
    const node = (kind, key, name, props = {}) => {
      nodes.set(key, {key, kind, name, ...props});
      return key;
    };
    const edge = (a, relation, b) => edges.set(JSON.stringify([a, relation, b]), [a, relation, b]);
    for (const row of cases) {
      const sid = row.id, eid = row.equipment_id;
      const e = node('Equipment', `equipment:${eid}`, row.equipment, {code: eid});
      const m = node('Manual', `manual:${eid}`, row.manual);
      const p = node('Component', `component:${eid}:${row.component.toLowerCase()}`, row.component);
      const provenance = Object.fromEntries(Object.keys(PROVENANCE_FIELDS).filter(k => k in row).map(k => [k,row[k]]));
      const r = node('Case', `case:${sid}`, `${sid} · ${row.symptom}`, {case_id: sid, aliases: row.aliases, provenance:JSON.stringify(provenance)});
      const s = node('Symptom', `symptom:${row.symptom.toLowerCase()}`, row.symptom);
      const c = node('Cause', `cause:${sid}`, row.cause);
      const k = node('Check', `check:${sid}`, row.check);
      const x = node('Section', `section:${sid}`, row.section_title, {section_id: sid, text: row.evidence});
      for (const [a, relation, b] of [[e, 'HAS_CASE', r], [e, 'HAS_PART', p], [r, 'ON_COMPONENT', p], [r, 'HAS_SYMPTOM', s], [r, 'MAY_INDICATE', c], [c, 'CHECK', k], [e, 'DOCUMENTED_BY', m], [m, 'HAS_SECTION', x], [x, 'SUPPORTS', r]]) edge(a, relation, b);
      for (const concept of row.concepts) edge(r, 'ABOUT', node('Concept', `concept:${concept.id}`, concept.name, {code: concept.id}));
    }
    this.db.begin();
    try {
      for (const n of nodes.values()) {
        // These labels/property keys come only from the fixed schema above.
        const props = Object.keys(n).map(key => `${key}: $${key}`).join(', ');
        this.execute(`CREATE (n:${n.kind} {${props}})`, n);
      }
      const ordered = [...edges.values()].sort((a, b) => compare(a[0], b[0]) || compare(a[1], b[1]) || compare(a[2], b[2]));
      for (const [a, relation, b] of ordered) this.execute(`MATCH (a {key: $a}), (b {key: $b}) CREATE (a)-[:${relation}]->(b)`, {a, b});
      this.execute('CREATE (:Dataset {fingerprint: $fingerprint, schema_version: 2})', {fingerprint});
      this.db.commit();
    } catch (error) {
      this.db.rollback();
      throw error;
    }
  }

  health() {
    const counts = {};
    for (const [label, field] of [['Equipment', 'equipment_count'], ['Case', 'case_count']]) {
      counts[field] = this.execute(`MATCH (n:${label}) RETURN count(n) AS n`)[0].n;
    }
    counts.node_count = this.execute('MATCH (n) WHERE n.key IS NOT NULL RETURN count(n) AS n')[0].n;
    counts.edge_count = this.execute('MATCH ()-[r]->() RETURN count(r) AS n')[0].n;
    return {status: 'ok', engine: 'Relate', version: '1.6.0', collection:structuredClone(this.collection), ...counts};
  }

  equipment() {
    return this.execute('MATCH (e:Equipment) RETURN e.code AS id, e.name AS name ORDER BY e.code');
  }

  paths(equipment = '') {
    const rows = this.execute(PATH_QUERY, {equipment});
    const concepts = new Map();
    for (const row of this.execute(CONCEPT_QUERY)) {
      if (!concepts.has(row.case_id)) concepts.set(row.case_id, []);
      concepts.get(row.case_id).push({id: row.id, name: row.name});
    }
    for (const row of rows) {
      Object.assign(row, JSON.parse(row.provenance || '{}'));
      delete row.provenance;
      row.concepts = concepts.get(row.id) || [];
    }
    return rows;
  }

  search(query, equipment = '', aliases = true) {
    if (typeof query !== 'string' || [...query].length > 200) throw apiError('Query must be at most 200 characters', 400);
    if (typeof equipment !== 'string' || [...equipment].length > 80) throw apiError('Invalid equipment filter', 400);
    const started = performance.now();
    const results = this.paths(equipment).map(row => ({...row, score: scoreCase(query, row, aliases)})).filter(row => row.score);
    results.sort((a, b) => b.score - a.score || compare(a.id, b.id));
    const relatedIds = new Map();
    if (results.length) {
      const links = this.execute(`MATCH (a:Case)-[:ABOUT]->(c:Concept)<-[:ABOUT]-(b:Case)
        WHERE a.case_id IN $ids AND a.case_id <> b.case_id
        RETURN b.case_id AS id, c.name AS via`, {ids: results.map(row => row.id)});
      for (const link of links) {
        if (!relatedIds.has(link.id)) relatedIds.set(link.id, new Set());
        relatedIds.get(link.id).add(link.via);
      }
    }
    const directIds = new Set(results.map(row => row.id));
    const related = relatedIds.size ? this.paths().filter(row => relatedIds.has(row.id) && !directIds.has(row.id))
      .map(row => ({...row, score: 0, related_via: [...relatedIds.get(row.id)].sort(compare)})) : [];
    for (const row of [...results, ...related]) delete row.aliases;
    return {query, results, related, engine: 'Relate', version:'1.6.0', collection:structuredClone(this.collection),
      elapsed_ms: Math.round((performance.now() - started) * 100) / 100};
  }

  section(id) {
    const rows = this.execute(`MATCH (e:Equipment)-[:DOCUMENTED_BY]->(m:Manual)-[:HAS_SECTION]->(s:Section)-[:SUPPORTS]->(r:Case)
      WHERE s.section_id = $id
      RETURN s.section_id AS id, s.name AS title, s.text AS text, m.name AS manual, e.name AS equipment, r.provenance AS provenance`, {id});
    if (!rows.length) throw apiError('Requested evidence was not found.', 404);
    const row = rows[0];
    Object.assign(row, JSON.parse(row.provenance || '{}'));
    delete row.provenance;
    return {...row, synthetic: this.collection.synthetic};
  }

  graph(caseId = '') {
    const paths = this.paths();
    let chosen = new Set(paths.map(row => row.id));
    if (caseId) {
      if (!chosen.has(caseId)) throw apiError('Requested evidence was not found.', 404);
      chosen = new Set([caseId, ...this.execute(`MATCH (a:Case)-[:ABOUT]->(:Concept)<-[:ABOUT]-(b:Case)
        WHERE a.case_id = $id RETURN b.case_id AS id`, {id: caseId}).map(row => row.id)]);
    }
    const membership = new Map();
    for (const row of paths) {
      if (!chosen.has(row.id)) continue;
      const sid = row.id, eid = row.equipment_id;
      const keys = [`equipment:${eid}`, `manual:${eid}`, `component:${eid}:${row.component.toLowerCase()}`, `case:${sid}`,
        `symptom:${row.symptom.toLowerCase()}`, `cause:${sid}`, `check:${sid}`, `section:${sid}`, ...row.concepts.map(c => `concept:${c.id}`)];
      for (const key of keys) {
        if (!membership.has(key)) membership.set(key, new Set());
        membership.get(key).add(sid);
      }
    }
    const raw = this.execute(`MATCH (a)-[r]->(b)
      RETURN a.key AS source, a.name AS source_name, a.kind AS source_type,
             b.key AS target, b.name AS target_name, b.kind AS target_type, type(r) AS label`);
    const nodes = new Map(), edges = [];
    for (const row of raw) {
      if (!membership.has(row.source) || !membership.has(row.target)) continue;
      if (![...membership.get(row.source)].some(id => membership.get(row.target).has(id))) continue;
      for (const side of ['source', 'target']) {
        const key = row[side];
        nodes.set(key, {id: key, label: row[`${side}_name`], type: row[`${side}_type`], case_ids: [...membership.get(key)].sort(compare)});
      }
      edges.push({source: row.source, target: row.target, label: row.label});
    }
    return {nodes: [...nodes.values()], edges, selected_case: caseId || null};
  }

  request(path) {
    if (typeof path !== 'string') throw apiError('Not found.', 404);
    if (path.length > 4096) throw apiError('Request URL is too long.', 414);
    const url = new URL(path, 'https://manualgraph.invalid');
    const value = key => url.searchParams.get(key) || '';
    if (value('_collection') && value('_collection') !== this.collection.fingerprint) {
      throw apiError('The active collection changed. Refresh the collection before reading this record.',409);
    }
    switch (url.pathname) {
      case '/api/health': return this.health();
      case '/api/equipment': return {equipment: this.equipment()};
      case '/api/search': return this.search(value('q'), value('equipment'));
      case '/api/graph': return this.graph(value('case'));
      case '/api/section': return this.section(value('id'));
      default: throw apiError('Not found.', 404);
    }
  }
}
