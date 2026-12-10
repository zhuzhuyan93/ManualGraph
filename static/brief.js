// A captured case is exported locally, with its own check and unmodified evidence.
export function makeBrief(record, collection, engine, related = false, timestamp = new Date().toISOString()) {
  const lines = ['ManualGraph evidence brief', `Exported: ${timestamp}`, `Engine: ${engine.engine} ${engine.version}`,
    `Collection: ${collection.name}`, `Disclosure: ${collection.disclosure}`];
  for (const key of ['description','license','license_url','attribution','retrieved_at']) {
    if (collection[key]) lines.push(`Collection ${key}: ${collection[key]}`);
  }
  lines.push('', related ? 'Selection: connected case, for exploration.' : 'Selection: symptom keyword match.',
    'Shared concepts connect separate cases for exploration. Each cause and check applies only to its own equipment and source; another device’s check is not a same-case recommendation.', '');
  for (const [key,label] of [['id','Case'],['symptom','Symptom'],['equipment','Equipment / scope'],['component','Component'],
    ['cause','Possible cause'],['check','Manual-backed check'],['manual','Source title'],['section_id','Section ID'],['section_title','Section'],
    ['source_url','Original source URL'],['source_license','Source license'],['source_author','Source author'],['source_revision','Source revision'],
    ['source_path','Source path'],['source_start_line','Source start line'],['source_end_line','Source end line'],
    ['source_sha256','Source SHA-256 (supplied)'],['source_excerpt_sha256','Evidence SHA-256 (checked on import)'],['scope_note','Scope note']]) {
    if (record[key] !== undefined) lines.push(`${label}: ${record[key]}`);
  }
  lines.push('', 'Evidence (exact excerpt):', record.evidence, '', 'End of evidence.');
  return lines.join('\n') + '\n';
}
export function downloadBrief(record, collection, engine, related) {
  const content = makeBrief(record, collection, engine, related);
  const url = URL.createObjectURL(new Blob([content], {type:'text/plain;charset=utf-8'}));
  const link = document.createElement('a');
  link.href = url; link.download = `ManualGraph-${record.id}-brief.txt`;
  document.body.append(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url),1000);
}
