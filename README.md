# ManualGraph

Trace a troubleshooting check to the right board and the exact source that supports it.

[Try the browser demo](https://zhuzhuyan93.github.io/ManualGraph/?collection=arduino) · [94-second narrated demo](https://youtu.be/Lj-kXh9YnX8) · [Hackathon entry](https://devpost.com/software/manualgraph) · [Verification report](reports/TEST_REPORT.md)

ManualGraph is a local documentation workbench for makers and technical support teams. It runs real Relate queries in your browser or in a Python application with a persistent single-file database. No account, LLM or API key is required.

The official-source collection contains **12 curated cases from eight Arduino Help Center articles**, covering six board scopes. These are documentation cases, not observed repairs or independently tested fixes. A separate collection retains the original 24 synthetic cases across six fictional devices.

## A 60-second walkthrough

1. Open the browser demo. Search `generic esp32` and filter to **Arduino Nano ESP32**.
2. Read ARD05: the official source says its Arduino bootloader **may** be missing.
3. Follow **USB device identification** to ARD06, **Arduino UNO R4 WiFi**. Its similar symptom has a different possible cause: missing USB bridge firmware.
4. Open the source section. Inspect the board-specific scope, pinned source link, license and revision.
5. Download a case brief. The exact evidence and attribution travel with the selected case.
6. Open the Collection panel to load a curated JSON file or switch to the synthetic demonstration. An invalid import leaves the current collection available.

The graph's contribution is the relationship between cases and their context. It keeps each equipment → case → possible cause → check → supporting section path intact, while a separate case → concept ← case traversal finds related documentation. Sharing a concept never substitutes another board's procedure.

![ManualGraph: official-source case and connected equipment](reports/official-desktop.png)

## Run the native application

On Windows, install Python 3.12 (64-bit) or `uv`, then double-click **Start Official Demo.cmd**. The first launch downloads the pinned Python dependency. Later launches work locally. **Start ManualGraph.cmd** opens the original synthetic collection instead.

Explicit PowerShell setup:

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\python.exe app.py --data examples/arduino-official/arduino-official.json --db data/arduino-official.rl
```

Open **http://127.0.0.1:8765**. Stop with Ctrl+C. `--port 8766` selects another port.

Without uv, use `python -m venv .venv` and `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. On macOS/Linux, activate a Python 3.12 environment, install `requirements.txt`, then run the same `app.py` command using `python`.

## How it uses Relate

Both runtimes use Relate **1.6.0** and execute live, parameterized Cypher for search, source lookup and graph exploration. Results are not precomputed responses. The schema contains Equipment, Component, Case, Symptom, Cause, Check, Manual, Section and Concept nodes. Each cause/check/section belongs to one case; shared concepts supply explicit cross-case relationships.

| Runtime | Storage and purpose |
| --- | --- |
| Native Python | Persistent **single-file** `.rl` store. Portable, inspectable graph state without a separate database server. One dedicated owner thread handles the connection. |
| Browser WASM | A real Relate engine in a dedicated worker, with a session-only in-memory graph. A static HTTPS page is enough to try it. |

Ready-to-inspect stores are included at **`sample-store/arduino-official.rl`** and **`sample-store/manualgraph.rl`**. To open the official store:

```sh
python app.py --data examples/arduino-official/arduino-official.json --db sample-store/arduino-official.rl
```

The synthetic store uses `--data manuals.json --db sample-store/manualgraph.rl`. Dataset fingerprints prevent silently reseeding a mismatched store. Use a new `--db` path when changing a dataset. Keep the bundled JSON bytes unchanged when opening the distributed stores; `.gitattributes` preserves their original line endings.

Ranking is deterministic English keyword matching with authored aliases. Relate supplies the multi-hop evidence and concept traversals. There are no embeddings, model-generated diagnoses, or general natural-language understanding claims.

## Bring your own collection

The Collection panel accepts UTF-8 JSON up to **1 MiB and 100 cases**. Download its template, fill in the structured fields and source details, then choose your file. Both runtimes validate the pack and build a separate graph before switching. Failed validation preserves the previous collection.

Browser imports stay in the browser. Native UI imports go only to the loopback application. UI imports are session-only and do not overwrite the original persistent store. Reloading the browser restores a bundled collection. To keep a custom native collection on disk, use `--data your-pack.json --db data/your-pack.rl`.

[Knowledge-pack format](docs/knowledge-packs.md) documents required fields, validation and provenance. Supplied excerpt hashes are checked against the evidence text. External source-file hashes and metadata in arbitrary imports are user-supplied; the app does not independently authenticate a manufacturer or fetch private source documents.

## Real data and attribution

The Arduino collection is adapted from [arduino/help-center-content](https://github.com/arduino/help-center-content) at commit `2abb89d4ead23308d75d367a0a8e77b2b3284197`, downloaded on 10 December 2026. It includes the eight original Markdown snapshots, their Git blob hashes and SHA-256 hashes, exact excerpt ranges and a reproducible pack builder.

Arduino documentation and this adapted collection are **CC BY-SA 4.0**. Case labels, summaries, aliases and concept links are ManualGraph's adaptations; quoted evidence remains unchanged Markdown. Product names identify scope. No endorsement is implied. See [the pack's attribution and license](examples/arduino-official/README.md).

## Build the static demo

```sh
npm ci --ignore-scripts
python scripts/build_web.py
python -m http.server 8080 --directory web-dist
```

Open `http://localhost:8080/?collection=arduino`. The self-contained output uses relative URLs and includes the pinned WASM package, documentation data and licenses. Production hosting requires **HTTPS**; localhost HTTP also works. There are no CDN assets. Queries work offline after the page has loaded; offline reload is not promised. See [browser runtime details](docs/browser-runtime.md).

## Reproduce the checks

```sh
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m playwright install chromium
npm ci --ignore-scripts
python scripts/build_web.py
python -m unittest discover -s tests -p "test_*.py" -v
python scripts/verify_sample_stores.py
python tests/browser_check.py
python tests/browser_parity.py
python tests/browser_collections.py
```

Browser suites accept `--channel msedge` for installed Edge. CI runs native tests and browser flows before publishing Pages. The [verification report](reports/TEST_REPORT.md) records executed environments and results.

Tests cover native persistence and transactions, live mutation visibility, source ownership, WASM/native parity, import validation and failure preservation, loopback HTTP guards, malicious text rendering, exact exported evidence, and source snapshot/excerpt integrity.

The original [retrieval evaluation](reports/evaluation.json) is an **author-designed synthetic demonstration**, not a held-out benchmark or a real-manual accuracy estimate. It separates gains from authored aliases from discoveries made through concept edges.

## Scope and disclosure

- Structured English JSON only. PDF extraction, automatic case generation and semantic search are not implemented.
- Documentation supports a possible check; it does not establish a real device's diagnosis. Follow the complete manufacturer's procedure and model restrictions.
- Graph traversal scans this small collection; large-corpus load testing is future work.
- Large graph views show a deterministic subset of at most 160 real nodes, with explicit shown/total node and edge counts. Search and graph API responses remain complete.
- Native HTTP binds only to loopback and is not an authenticated shared server.

Original application code and synthetic data are MIT licensed. Arduino source material and adaptations remain CC BY-SA 4.0; Relate is Apache-2.0 with its notices retained. See [THIRD_PARTY.md](THIRD_PARTY.md).

ChatGPT and desktop Codex assisted with design, implementation, structured data curation, tests, documentation and the demo. Implementation and review subagents were used. Edge online speech synthesis provides the demo's AI narration. The entrant is responsible for review and submission. No employer, customer or confidential documents are included.
