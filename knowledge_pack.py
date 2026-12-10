"""Bounded, text-only knowledge pack schema shared with static/knowledge-pack.js."""
import copy
import hashlib
import json
from pathlib import Path
import re

MAX_BYTES = 1024 * 1024
ID = re.compile(r'[A-Za-z0-9_-]{1,64}\Z')
UNSAFE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ud800-\udfff\u202a-\u202e\u2066-\u2069]')
# Explicit ECMAScript whitespace set, shared verbatim with the browser validator.
WHITESPACE = r'\x09-\x0d\x20\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff'
BLANK = re.compile('[' + WHITESPACE + r']*\Z')
URL_SPACE = re.compile('[' + WHITESPACE + r'\\]')
HTTPS = re.compile(r'https://([A-Za-z0-9.-]+)(?::([0-9]{1,5}))?(?:[/?#][\s\S]*)?\Z')
DNS_LABEL = re.compile(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\Z')
REQUIRED = {'id':64, 'equipment_id':64, 'equipment':256, 'component':256,
            'symptom':200, 'cause':2048, 'check':4096, 'aliases':2048,
            'section_id':64, 'section_title':512, 'manual':512, 'evidence':16384}
PROVENANCE_FIELDS = {'source_url':2048, 'source_revision':256, 'source_license':256,
                     'source_author':512, 'source_path':2048, 'source_sha256':64,
                     'source_start_line':None, 'source_end_line':None,
                     'source_excerpt_sha256':64, 'scope_note':2048}
PACK_FIELDS = {'name':256, 'description':4096, 'license':256, 'license_url':2048,
               'attribution':4096, 'retrieved_at':64, 'source_revision':256, 'example_query':200}


def canonical(data):
    # JavaScript represents 2 and 2.0 identically; all allowed numeric fields are
    # small integers. Normalize their JSON spelling for matching bundle identity.
    def normalized(value):
        if isinstance(value, dict): return {k: normalized(v) for k, v in value.items()}
        if isinstance(value, list): return [normalized(v) for v in value]
        if isinstance(value, float) and value.is_integer(): return int(value)
        return value
    return json.dumps(normalized(data), ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def parse_pack(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError('Collection exceeds 1 MiB UTF-8 limit.')
    try:
        text = raw.decode('utf-8') if isinstance(raw, bytes) else raw
        data = json.loads(text)
    except UnicodeError as exc:
        raise ValueError('Collection must be valid UTF-8.') from exc
    except (ValueError, TypeError, RecursionError) as exc:
        raise ValueError('Collection must be valid JSON.') from exc
    return validate_pack(data)


def _text(value, path, limit, empty=False):
    if not isinstance(value, str) or (not empty and BLANK.fullmatch(value)):
        raise ValueError(f'{path}: expected nonempty text.')
    if len(value) > limit or UNSAFE.search(value):
        raise ValueError(f'{path}: maximum {limit} characters; unsafe control characters are not allowed.')


def _https(value, path):
    # Deliberately narrower than either runtime's URL parser: ASCII DNS names
    # or canonical dotted-decimal IPv4, without parser-dependent IP shorthand.
    match = HTTPS.fullmatch(value)
    valid = False
    if match and not URL_SPACE.search(value):
        host, port = match.groups()
        labels = host.split('.')
        if all(re.fullmatch(r'[0-9]+', label) for label in labels):
            valid = len(labels) == 4 and all(re.fullmatch(r'0|[1-9][0-9]{0,2}', label) and int(label) <= 255 for label in labels)
        else:
            valid = len(host) <= 253 and all(DNS_LABEL.fullmatch(label) for label in labels) and bool(re.match(r'[A-Za-z]', labels[-1]))
        valid = valid and (port is None or 1 <= int(port) <= 65535)
    if not valid:
        raise ValueError(f'{path}: use HTTPS with an ASCII DNS hostname or dotted-decimal IPv4, optional port 1–65535, and no credentials or whitespace.')


def _known(data, fields, path):
    if not isinstance(data, dict):
        raise ValueError(f'{path}: expected an object.')
    unknown = set(data) - set(fields)
    if unknown:
        raise ValueError(f'{path}: unknown field {sorted(unknown)[0]}.')


def validate_pack(data):
    _known(data, {'schema_version', 'synthetic', 'cases'} | PACK_FIELDS.keys(), 'collection')
    if type(data.get('schema_version')) not in (int, float) or data['schema_version'] != 2:
        raise ValueError('schema_version: expected integer 2.')
    if type(data.get('synthetic')) is not bool:
        raise ValueError('synthetic: expected true or false (a JSON boolean).')
    for key, limit in PACK_FIELDS.items():
        if key in data:
            _text(data[key], key, limit)
    if 'license_url' in data:
        _https(data['license_url'], 'license_url')
    rows = data.get('cases')
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        raise ValueError('cases: expected 1 to 100 cases.')
    ids, equipment, concepts, names = set(), {}, {}, {}
    for index, row in enumerate(rows):
        path = f'cases[{index}]'
        _known(row, REQUIRED.keys() | PROVENANCE_FIELDS.keys() | {'concepts'}, path)
        for key, limit in REQUIRED.items():
            _text(row.get(key), f'{path}.{key}', limit, empty=key == 'aliases')
        for key in ('id', 'equipment_id', 'section_id'):
            if not ID.fullmatch(row[key]):
                raise ValueError(f'{path}.{key}: use 1–64 ASCII letters, digits, hyphens or underscores.')
        if row['section_id'] != row['id']:
            raise ValueError(f'{path}.section_id: must equal the case id.')
        if row['id'] in ids:
            raise ValueError(f'{path}.id: duplicate case id {row["id"]}.')
        ids.add(row['id'])
        pair = (row['equipment'], row['manual'])
        if row['equipment_id'] in equipment and equipment[row['equipment_id']] != pair:
            raise ValueError(f'{path}: inconsistent equipment or manual name for equipment_id {row["equipment_id"]}.')
        equipment[row['equipment_id']] = pair
        if not isinstance(row.get('concepts'), list) or len(row['concepts']) > 32:
            raise ValueError(f'{path}.concepts: expected an array of at most 32 concepts.')
        local = set()
        for c in row['concepts']:
            _known(c, {'id', 'name'}, f'{path}.concepts')
            _text(c.get('id'), f'{path}.concepts.id', 64)
            _text(c.get('name'), f'{path}.concepts.name', 256)
            if not ID.fullmatch(c['id']) or c['id'] in local:
                raise ValueError(f'{path}.concepts: invalid or duplicate concept id.')
            if (c['id'] in concepts and concepts[c['id']] != c['name']) or (c['name'] in names and names[c['name']] != c['id']):
                raise ValueError(f'{path}.concepts: conflicting concept id/name.')
            concepts[c['id']], names[c['name']] = c['name'], c['id']
            local.add(c['id'])
        for key, limit in PROVENANCE_FIELDS.items():
            if key not in row:
                continue
            value = row[key]
            if limit is None:
                if type(value) not in (int, float) or not 1 <= value <= 10000000 or value != int(value):
                    raise ValueError(f'{path}.{key}: expected a positive integer up to 10000000.')
            else:
                _text(value, f'{path}.{key}', limit)
                if key.endswith('sha256') and not re.fullmatch(r'[a-f0-9]{64}', value):
                    raise ValueError(f'{path}.{key}: expected 64 lowercase hexadecimal characters.')
        if 'source_url' in row:
            _https(row['source_url'], f'{path}.source_url')
        if not data['synthetic']:
            for key in ('source_url', 'source_author', 'source_license'):
                if key not in row:
                    raise ValueError(f'{path}.{key}: required for non-synthetic cases.')
        if ('source_start_line' in row) != ('source_end_line' in row):
            raise ValueError(f'{path}.source_start_line/source_end_line: provide both line bounds.')
        if row.get('source_end_line', 0) < row.get('source_start_line', 0):
            raise ValueError(f'{path}.source_end_line: must be at least source_start_line.')
        if 'source_excerpt_sha256' in row and hashlib.sha256(row['evidence'].encode('utf-8')).hexdigest() != row['source_excerpt_sha256']:
            raise ValueError(f'{path}.source_excerpt_sha256: does not match the UTF-8 evidence.')
    if len(canonical(data)) > MAX_BYTES:
        raise ValueError('Collection exceeds 1 MiB UTF-8 limit.')
    return copy.deepcopy(data)


def collection_info(data):
    """Only exact bundled content gets bundled attribution, never a user claim."""
    root = Path(__file__).resolve().parent
    digest = hashlib.sha256(canonical(data)).hexdigest()
    kind = 'imported'
    for name, path in [('official', root/'examples/arduino-official/arduino-official.json'), ('synthetic', root/'manuals.json')]:
        if digest == hashlib.sha256(canonical(json.loads(path.read_bytes()))).hexdigest():
            kind = name
            break
    info = {k: v for k, v in data.items() if k != 'cases'}
    info.update(kind=kind, fingerprint=digest, name=data.get('name', 'Synthetic equipment demo' if kind == 'synthetic' else 'Imported collection'))
    info['example_query'] = data.get('example_query', 'generic esp32' if kind == 'official' else 'weak airflow' if kind == 'synthetic' else data['cases'][0]['symptom'])
    info['disclosure'] = ('Official Arduino source excerpts · Curated documentation cases, not tested repairs.' if kind == 'official'
                          else 'Synthetic demonstration data · Fictional equipment and manuals.' if kind == 'synthetic'
                          else 'User-supplied collection and provenance · Not independently verified.' + (' Synthetic data.' if data['synthetic'] else ''))
    return info
