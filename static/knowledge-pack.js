// Shape/size rules mirror knowledge_pack.py. Strings remain text throughout.
export const MAX_BYTES = 1024 * 1024;
const ID = /^[A-Za-z0-9_-]{1,64}$/;
// Explicit ECMAScript whitespace set, shared verbatim with knowledge_pack.py.
const WHITESPACE = '\\x09-\\x0d\\x20\\u00a0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000\\ufeff';
const BLANK = new RegExp(`^[${WHITESPACE}]*$`, 'u');
const URL_SPACE = new RegExp(`[${WHITESPACE}\\\\]`, 'u');
const HTTPS = /^https:\/\/([A-Za-z0-9.-]+)(?::([0-9]{1,5}))?(?:[/?#][\s\S]*)?$/u;
const DNS_LABEL = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$/u;
const UNSAFE = /[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]/u;
const REQUIRED = {id:64, equipment_id:64, equipment:256, component:256, symptom:200, cause:2048,
  check:4096, aliases:2048, section_id:64, section_title:512, manual:512, evidence:16384};
export const PROVENANCE_FIELDS = {source_url:2048, source_revision:256, source_license:256, source_author:512,
  source_path:2048, source_sha256:64, source_start_line:null, source_end_line:null, source_excerpt_sha256:64, scope_note:2048};
const PACK_FIELDS = {name:256, description:4096, license:256, license_url:2048, attribution:4096,
  retrieved_at:64, source_revision:256, example_query:200};
const fail = message => { throw Object.assign(new Error(message), {status:400}); };
const isObject = value => value !== null && typeof value === 'object' && !Array.isArray(value);
function known(data, fields, path) {
  if (!isObject(data)) fail(`${path}: expected an object.`);
  const unknown = Object.keys(data).filter(key => !fields.includes(key));
  if (unknown.length) fail(`${path}: unknown field ${unknown.sort()[0]}.`);
}
function text(value, path, limit, empty = false) {
  if (typeof value !== 'string' || (!empty && BLANK.test(value))) fail(`${path}: expected nonempty text.`);
  // for…of joins valid surrogate pairs; isolated surrogate code points are unsafe.
  if ([...value].length > limit || UNSAFE.test(value) || [...value].some(c => /^[\ud800-\udfff]$/u.test(c))) {
    fail(`${path}: maximum ${limit} characters; unsafe control characters are not allowed.`);
  }
}
function https(value, path) {
  // Avoid Python/WHATWG differences by validating the same explicit subset.
  const match = HTTPS.exec(value);
  let valid = false;
  if (match && !URL_SPACE.test(value)) {
    const [,host,port] = match, labels = host.split('.');
    if (labels.every(label => /^[0-9]+$/.test(label))) {
      valid = labels.length === 4 && labels.every(label => /^(?:0|[1-9][0-9]{0,2})$/.test(label) && Number(label) <= 255);
    } else {
      valid = host.length <= 253 && labels.every(label => DNS_LABEL.test(label)) && /^[A-Za-z]/.test(labels.at(-1));
    }
    valid = valid && (port === undefined || (Number(port) >= 1 && Number(port) <= 65535));
  }
  if (!valid) fail(`${path}: use HTTPS with an ASCII DNS hostname or dotted-decimal IPv4, optional port 1–65535, and no credentials or whitespace.`);
}
export function canonical(data) {
  if (Array.isArray(data)) return '[' + data.map(canonical).join(',') + ']';
  if (isObject(data)) return '{' + Object.keys(data).sort().map(k => JSON.stringify(k)+':'+canonical(data[k])).join(',') + '}';
  return JSON.stringify(data);
}
export function validatePack(data) {
  known(data, ['schema_version','synthetic','cases',...Object.keys(PACK_FIELDS)], 'collection');
  if (data.schema_version !== 2) fail('schema_version: expected integer 2.');
  if (typeof data.synthetic !== 'boolean') fail('synthetic: expected true or false (a JSON boolean).');
  for (const [key,limit] of Object.entries(PACK_FIELDS)) if (key in data) text(data[key],key,limit);
  if ('license_url' in data) https(data.license_url,'license_url');
  if (!Array.isArray(data.cases) || !data.cases.length || data.cases.length > 100) fail('cases: expected 1 to 100 cases.');
  const ids = new Set(), equipment = new Map(), concepts = new Map(), names = new Map();
  for (const [index,row] of data.cases.entries()) {
    const path = `cases[${index}]`;
    known(row,[...Object.keys(REQUIRED),...Object.keys(PROVENANCE_FIELDS),'concepts'],path);
    for (const [key,limit] of Object.entries(REQUIRED)) text(row[key],`${path}.${key}`,limit,key === 'aliases');
    for (const key of ['id','equipment_id','section_id']) if (!ID.test(row[key])) fail(`${path}.${key}: use 1–64 ASCII letters, digits, hyphens or underscores.`);
    if (row.section_id !== row.id) fail(`${path}.section_id: must equal the case id.`);
    if (ids.has(row.id)) fail(`${path}.id: duplicate case id ${row.id}.`);
    ids.add(row.id);
    const pair = JSON.stringify([row.equipment,row.manual]);
    if (equipment.has(row.equipment_id) && equipment.get(row.equipment_id) !== pair) fail(`${path}: inconsistent equipment or manual name for equipment_id ${row.equipment_id}.`);
    equipment.set(row.equipment_id,pair);
    if (!Array.isArray(row.concepts) || row.concepts.length > 32) fail(`${path}.concepts: expected an array of at most 32 concepts.`);
    const local = new Set();
    for (const c of row.concepts) {
      known(c,['id','name'],`${path}.concepts`);
      text(c.id,`${path}.concepts.id`,64); text(c.name,`${path}.concepts.name`,256);
      if (!ID.test(c.id) || local.has(c.id)) fail(`${path}.concepts: invalid or duplicate concept id.`);
      if ((concepts.has(c.id) && concepts.get(c.id) !== c.name) || (names.has(c.name) && names.get(c.name) !== c.id)) fail(`${path}.concepts: conflicting concept id/name.`);
      concepts.set(c.id,c.name); names.set(c.name,c.id); local.add(c.id);
    }
    for (const [key,limit] of Object.entries(PROVENANCE_FIELDS)) {
      if (!(key in row)) continue;
      if (limit === null) {
        if (!Number.isInteger(row[key]) || row[key] < 1 || row[key] > 10000000) fail(`${path}.${key}: expected a positive integer up to 10000000.`);
      } else {
        text(row[key],`${path}.${key}`,limit);
        if (key.endsWith('sha256') && !/^[a-f0-9]{64}$/.test(row[key])) fail(`${path}.${key}: expected 64 lowercase hexadecimal characters.`);
      }
    }
    if ('source_url' in row) https(row.source_url,`${path}.source_url`);
    if (!data.synthetic) for (const key of ['source_url','source_author','source_license']) if (!(key in row)) fail(`${path}.${key}: required for non-synthetic cases.`);
    if (('source_start_line' in row) !== ('source_end_line' in row)) fail(`${path}.source_start_line/source_end_line: provide both line bounds.`);
    if ((row.source_end_line || 0) < (row.source_start_line || 0)) fail(`${path}.source_end_line: must be at least source_start_line.`);
  }
  if (new TextEncoder().encode(canonical(data)).byteLength > MAX_BYTES) fail('Collection exceeds 1 MiB UTF-8 limit.');
  return structuredClone(data);
}
export function parsePack(raw) {
  if (typeof raw === 'string' && new TextEncoder().encode(raw).byteLength > MAX_BYTES) fail('Collection exceeds 1 MiB UTF-8 limit.');
  let data;
  try { data = JSON.parse(raw); } catch { fail('Collection must be valid JSON.'); }
  return validatePack(data);
}
export async function sha256(text) {
  const bytes = typeof text === 'string' ? new TextEncoder().encode(text) : text;
  const hash = await crypto.subtle.digest('SHA-256',bytes);
  return [...new Uint8Array(hash)].map(b => b.toString(16).padStart(2,'0')).join('');
}
export async function preparePack(input) {
  const data = validatePack(input);
  for (const [index,row] of data.cases.entries()) {
    if (row.source_excerpt_sha256 && await sha256(row.evidence) !== row.source_excerpt_sha256) fail(`cases[${index}].source_excerpt_sha256: does not match the UTF-8 evidence.`);
  }
  const fingerprint = await sha256(canonical(data));
  const kind = fingerprint === 'b72984ada428ce83f3efa30d09fe4e2e3c62f473490b6d8e723f4f765234c510' ? 'official'
    : fingerprint === '3f07487b23b6fc6cab391f77dd9ac10b53a0880be81c27af29b7a7dcda30ac7c' ? 'synthetic' : 'imported';
  const {cases, ...collection} = data;
  Object.assign(collection, {kind, fingerprint, name:data.name || (kind === 'synthetic' ? 'Synthetic equipment demo' : 'Imported collection'),
    example_query:data.example_query || (kind === 'official' ? 'generic esp32' : kind === 'synthetic' ? 'weak airflow' : cases[0].symptom),
    disclosure:kind === 'official' ? 'Official Arduino source excerpts · Curated documentation cases, not tested repairs.'
      : kind === 'synthetic' ? 'Synthetic demonstration data · Fictional equipment and manuals.'
      : 'User-supplied collection and provenance · Not independently verified.' + (data.synthetic ? ' Synthetic data.' : '')});
  return {data, fingerprint, collection};
}
