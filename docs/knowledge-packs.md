# Knowledge packs

Open **Collection** to load the bundled official Arduino source pack, restore the
synthetic demo, import a local JSON file, or download the [template](../examples/template.json).
`?collection=arduino` opens the official walkthrough with `generic esp32`.
Search uses symptom keywords: all meaningful words must match the same case.
Concept links lead to separate cases, never a transferred diagnosis or check.

Browser imports stay in the browser's in-memory WASM graph. Native UI imports go
only to the loopback server and use a separate in-memory graph. Both are session
only, swap only after successful validation/seeding, and never overwrite the
original `.rl` database. Reload resets the browser graph; restart resets the
native session to its original collection. A failed import preserves the prior
collection. **Download brief** saves a UTF-8 text file locally with the selected
case, exact evidence, available provenance, attribution and export timestamp.

For a durable native custom collection, explicitly choose a new or matching store:

```powershell
python app.py --data examples/arduino-official/arduino-official.json --db data/arduino.rl
python app.py --data my-pack.json --db data/my-pack.rl
```

The file fingerprint must match on reopen. A changed file is refused; use a new
`--db` path. The original synthetic pack and sample store remain usable.

## Schema version 2

A pack is a UTF-8 JSON object up to **1 MiB**, with `schema_version: 2`, a real
boolean `synthetic`, and **1–100** `cases`. Unknown fields and wrong types are
rejected. The primary evidence view formats a limited subset of Markdown:
`**strong**`, `*emphasis*`, and `[label](https://…)` links. Images, code spans,
unsupported markup, HTML, and unsafe or relative links stay literal. Links open
only absolute HTTPS URLs without credentials; no images are loaded. The expanded
source section and downloaded brief retain the exact raw evidence. C0 controls except
tab/newline/carriage return, C1 controls, isolated surrogates and bidi controls
are rejected. Text is never evaluated or inserted as HTML.
Required text cannot consist only of the shared whitespace set: U+0009–000D,
U+0020, U+00A0, U+1680, U+2000–200A, U+2028–2029, U+202F, U+205F,
U+3000 and U+FEFF. Text is checked without trimming or changing evidence.

Each case requires these string fields:

| Field | Maximum characters |
| --- | ---: |
| `id`, `equipment_id`, `section_id` | 64 |
| `equipment`, `component` | 256 |
| `symptom` | 200 |
| `cause`, `aliases` | 2048 |
| `check` | 4096 |
| `section_title`, `manual` | 512 |
| `evidence` | 16384 |

Only `aliases` may be empty. IDs use ASCII letters, digits, hyphens and
underscores. Each case ID is unique; `section_id` equals its case ID. Cases
sharing an equipment ID must use the same equipment and manual names.
`concepts` is a required array of up to 32 `{ "id": "usb-link", "name": "USB data connection" }`
objects. Concept IDs obey the same ID rule, names are at most 256 characters,
and ID/name pairs must agree throughout a pack.

Optional case metadata:

| Field | Rule |
| --- | --- |
| `source_url` | Absolute HTTPS URL, no credentials, at most 2048 characters |
| `source_author` | Text, at most 512 characters |
| `source_license`, `source_revision` | Text, at most 256 characters |
| `source_path`, `scope_note` | Text, at most 2048 characters |
| `source_sha256`, `source_excerpt_sha256` | 64 lowercase hexadecimal characters |
| `source_start_line`, `source_end_line` | Both present or absent; integers 1–10000000; end ≥ start |

Both URL fields use the same explicit subset: lowercase `https://`, followed by
an ASCII DNS hostname or canonical dotted-decimal IPv4. DNS labels are 1–63
letters/digits/hyphens, cannot start or end with a hyphen, total at most 253
characters, with a final label starting with a letter. IPv4 uses exactly four
decimal octets from 0 to 255, without leading zeros. Optional ports are 1–65535.
Credentials, whitespace, backslashes, trailing dots, IPv6 literals and shorthand
or hexadecimal IP forms are rejected. This validates syntax, not DNS reachability.

Non-synthetic cases require `source_url`, `source_author`, and `source_license`.
An excerpt hash, if supplied, must match SHA-256 of the exact UTF-8 `evidence`
string. External source hashes, line bounds, authorship, licenses and URLs in
user files are supplied metadata, **not independently verified**.

Optional pack strings: `name` (256), `description` (4096), `license` (256),
`license_url` (HTTPS, 2048), `attribution` (4096), `retrieved_at` (64),
`source_revision` (256), `example_query` (200). All are user-supplied metadata.
Only an exact match of the bundled collection is labeled as the official pack.
Custom packs default to the first symptom as their example query.

Native browser tabs share the application's current session collection. Reads carry the viewed collection's fingerprint; a change in another tab triggers a refresh instead of attaching another collection's source or attribution to an old case. Brief metadata is captured with its search response.

Large graph views render a deterministic subset of at most 160 genuine nodes, prioritizing the selected case's neighborhood and disclosing shown/total nodes and edges. Search and graph API results remain complete. Component and symptom nodes merge case-insensitive labels, so displayed capitalization may follow another matching case; exact source evidence is unchanged.

## Official-source distribution

The [Arduino pack](../examples/arduino-official/README.md) contains 12 curated
documentation cases across six board scopes, including general scopes. They
are not observed repair incidents or tested fixes. Evidence excerpts retain
exact Markdown text from the pinned official repository revision. The build
ships all source snapshots, manifests, attribution and the upstream CC BY-SA
4.0 license. Snapshot references to images remain text; no remote media loads.

```powershell
python -m unittest discover -s tests -p "test_*.py"
python scripts/build_web.py
python tests/browser_collections.py
python tests/browser_collections.py --channel msedge
```
