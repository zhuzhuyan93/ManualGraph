# ManualGraph

[Hackathon entry](https://devpost.com/software/manualgraph) · [90-second demo](https://youtu.be/XditxOqfJtc)

Submitted to the Relate by Neo4j Hackathon on 10 December 2026. The demo is a narrated screenshot presentation of the tested native application.

An offline explorer for connected, traceable equipment knowledge. Search a symptom, inspect its possible cause and check, follow shared concepts across equipment, and open the exact supporting section.

Version 0.2 was developed on 10 December 2026 for the Relate by Neo4j Hackathon. This repository contains **24 original synthetic cases across six fictional civilian devices**. It does not contain real manufacturer instructions, employer data, customer documents, or confidential material.

![ManualGraph: search, exact evidence and connected concepts](reports/desktop.png)

## Run on Windows

Install Python 3.12 (64-bit) or `uv`, then double-click **Start ManualGraph.cmd**. The first launch creates `.venv` and installs the pinned dependency, requiring internet. Subsequent launches run locally.

For explicit setup in PowerShell:

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open **http://127.0.0.1:8765**. Stop with Ctrl+C. The app binds only to loopback. It does not start a Neo4j server, call an LLM, use API keys, or load assets from a CDN.

Without uv, use `python -m venv .venv` and `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.

## macOS / Linux

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Native execution was verified on Windows x86-64, Python 3.12.12, Relate 1.6.0. Other operating systems are not claimed as tested. SDK platform availability is documented on [PyPI](https://pypi.org/project/relate-db/).

## Try it

1. Search `weak airflow` and choose **Air purifier AP-01**. Two direct evidence cases should appear.
2. Select S01. Follow **Airflow restriction** to robot-vacuum suction and projector cooling cases.
3. Select a related case. Its equipment, cause, check and supporting source remain its own.
4. Open the source section and compare its exact text with the result.
5. Search `poor pickup` for aliases, or `quantum banana` for a supported empty result.

All included checks are fictional examples. Shared concepts identify related documentation, not a confirmed diagnosis or permission to apply another device's procedure.

## Meaningful Relate usage

`graph_store.py` embeds the real `relate-db==1.6.0` engine. All native connection creation, queries and closure happen on one dedicated worker thread. HTTP request threads submit work through a queue, respecting the SDK's [thread ownership requirement](https://relatedb.ai/docs/get-started/python/).

Every search executes live multi-hop Cypher. Results are not precomputed at startup. The graph connects Equipment, Component, Case, Symptom, Cause, Check, Manual, Section and Concept nodes. A Case anchors each symptom/cause/check/source combination; causes and checks are scoped to that case. Shared Symptom and Concept nodes enable reuse without joining one device's cause to another device's check.

The primary traversal follows equipment to case, component, symptom, possible cause, check, and the manual section supporting that same case. A second native traversal expands `Case → Concept ← Case`. The interactive graph reads actual native nodes and edges. Lexical ranking is deterministic Python code; aliases are authored fields, not embeddings or model-generated reasoning.

The default persistent store is `data/manualgraph.rl`. Seeding is transactional and fingerprinted. Restarting preserves the store without duplicates. Changing `manuals.json` requires a new path, for example `python app.py --db data/manualgraph-v3.rl`; an existing store is never silently erased. `--db :memory:` gives a disposable demo store. `--port 8766` changes the local port.

A closed, ready-to-inspect native database is included at **`sample-store/manualgraph.rl`**. Run `python app.py --db sample-store/manualgraph.rl` to open this exact graph. The single-file store makes the demo portable and lets judges inspect persistent relationships without running a separate database service. Normal app data stays under the ignored `data/` directory.

## Reproduce verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe evaluate.py
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe tests/browser_check.py
```

Browser verification starts its own ephemeral loopback server. Use `--channel msedge` to test installed Edge instead of downloaded Chromium. Logs and screenshots are under `reports/`. See `reports/TEST_REPORT.md` for the executed results and limitations.

The suite covers native transactions, close/reopen durability, live mutation visibility, concurrent access, exact source provenance, graph consistency, invalid inputs and local HTTP routes. The core offline check denies Python socket connect/DNS calls; browser checks block all non-loopback requests. This is a scoped runtime check, not an OS-level packet capture. The native Python library [does not initiate telemetry](https://relatedb.ai/docs/reference/privacy-and-telemetry/); launch code additionally sets `RELATE_TELEMETRY=0`.

## Retrieval evaluation

`evaluation_queries.json` contains 14 positive and 2 negative, author-designed synthetic queries. `evaluate.py` compares field-only lexical matching with the same matching plus supplied aliases, and separately compares same-symptom retrieval with concept traversal. Precision, recall and reciprocal rank use all returned results; macro averages exclude negative queries, whose empty-result accuracy is listed separately.

This is a reproducible demonstration, **not a held-out evaluation**. Queries deliberately exercise the synthetic aliases and curated concept relations. It provides no estimate of performance on real manuals, novel phrasing, larger corpora, or other languages. Direct-search gains come from aliases; cross-equipment discovery comes from graph relationships. Detailed IDs, labels and actual timings are in `reports/evaluation.json`.

## Scope and limitations

- English structured JSON input only; arbitrary PDF ingestion and Chinese semantic search are not implemented.
- No automated extraction, embeddings, LLM diagnosis, or real-device recommendations.
- A single worker serializes native operations. Current retrieval scans the small graph; large-corpus indexing and load testing remain future work.
- The loopback service is a local demo, not an authenticated production deployment.

## Files

| File | Purpose |
| --- | --- |
| `app.py` | Loopback HTTP server and fixed static routes |
| `graph_store.py` | Native worker, schema, transactions, retrieval and graph export |
| `manuals.json` | Synthetic records and exact source evidence |
| `static/` | Local interactive UI with no framework or CDN |
| `tests/` | Native, HTTP and browser checks |
| `evaluate.py` | Reproducible synthetic retrieval comparison |
| `SUBMISSION.md` | English entry draft and two-minute demo script |
| `CHECKLIST.md` | Remaining entrant actions |
| `reports/` | Executed evidence and screenshots |

## License and AI disclosure

Original code and synthetic data are MIT-licensed; see `LICENSE`. Relate is a separate Apache-2.0 dependency; see `THIRD_PARTY.md`. ChatGPT and desktop Codex assisted with design, code, synthetic data, testing and documentation; a UI implementation subagent and review subagents were used. The entrant remains responsible for review, originality, licensing and submission eligibility. No private source code or third-party manual text was supplied to build this version.
