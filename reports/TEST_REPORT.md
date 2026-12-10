# Executed verification — ManualGraph 0.3

Verified **2026-12-11T06:31:36.564564+08:00** (Asia/Shanghai) on Windows x86-64, Python **3.12.12**, native `relate-db` **1.6.0** and `@relate/relate-wasm` **1.6.0**. Implementation commit: `d16ca918f54e3f4f1ae3cdb4cdd76a4afbba938b`. [Machine-readable results](v03/verification.json).

| Check | Executed result | Evidence |
| --- | --- | --- |
| Native / HTTP / collection unit tests | 38 passed | [Log](v03/native-unit.log) |
| Distributed native stores | Passed | [Log](v03/distributed-stores.log) |
| Self-contained static build | Passed | [Log](v03/static-build.log) |
| Native UI — Chromium | 15 passed (159.0.8154.6) | [Log](v03/native-chromium.log) |
| Native UI — Edge | 15 passed (158.0.4370.61) | [Log](v03/native-edge.log) |
| Native / WASM parity — Chromium | 8 passed | [Log](v03/parity-chromium.log) |
| Native / WASM parity — Edge | 8 passed | [Log](v03/parity-edge.log) |
| Collection and provenance flows — Chromium | 13 passed | [Log](v03/collections-chromium.log) |
| Collection and provenance flows — Edge | 13 passed | [Log](v03/collections-edge.log) |

JavaScript syntax checks passed for all 11 application modules. Browser tests use actual engines and requests. The native UI suite intentionally exercises HTTP 503 failures; those resource errors are expected. Its checked flows reported no JavaScript page errors, unexpected console errors or external network requests.

## Provenance and collection reliability

- Eight official Arduino Markdown snapshots match their upstream Git blob hashes and SHA-256 manifest. Twelve case excerpts match their exact source line ranges and UTF-8 hashes. Pack generation is reproducible from the bundled snapshots.
- The official graph contains 12 cases, 6 equipment scopes, 88 application nodes and 119 relationships. The synthetic graph contains 24 cases, 6 fictional devices, 157 application nodes and 222 relationships. Counts exclude the internal Dataset marker.
- Both distributed native `.rl` stores were opened from copies, checked against their matching evidence, closed and reopened. CI also checks these delivered files on Linux.
- Invalid JSON, duplicate IDs, conflicting metadata, over-limit inputs, tampered excerpts and unsafe text do not replace the active collection. Both validators share explicit URL and whitespace rules.
- Real native tabs test collection changes, including reused case IDs. Fingerprint-guarded reads recover instead of retrieving another collection's source or graph. Briefs retain the selected record's captured collection attribution.
- Maximum supported packs exercise 4,000-node collection graphs and 3,901-node dense case graphs. Views render at most 160 genuine nodes, disclose shown/total nodes and edges, and retain working controls. Search and API graph responses remain complete. This is a bounded behavior check, not a large-corpus performance benchmark.

## Browser and interaction scope

Parity checks compare actual native/WASM health, search, graph and source responses, including live mutations, missing evidence, injection-shaped text, worker failures, cancellation and deadlines. Browser queries work offline after the page's assets load; offline reload is not promised.

UI checks cover search/filter, separate related cases, source disclosure, graph pan/zoom/reset/keyboard inspection, empty/error/retry states, delayed responses, collection imports, exact exported evidence and 390 px layout. Ready-state official-source desktop/mobile captures are included in this report folder. The primary reading view may format safe Markdown; source text and downloaded evidence retain the exact raw excerpt.

The official Windows launcher was also tested from an isolated checkout with **no existing `.venv`**. It created an environment, installed pinned Relate and opened the official 12-case graph on a supplied port. Existing `uv` and a locally available Python 3.12 runtime were used; this was not a clean operating-system installation test.

## Inspectable store checksums

- `arduino-official.rl`: `1c1190abe0555b60787358ac7da74ad5c260a4d6516a5360488ccd7c3d2f1e23`
- `manualgraph.rl`: `e55266754fa82cf57815436c4b9d8745646d05155df5556ad425152d26d819d1`

## Evaluation and limits

The original [synthetic retrieval evaluation](evaluation.json) remains an author-designed demonstration, not a held-out benchmark or an estimate of real-manual accuracy. Its alias gains should not be attributed to graph inference. Concept traversal discovers separate cases; it does not transfer their recommendations.

No real hardware diagnosis, observed repair outcome or independent user study has been performed. The real data are curated official documentation. PDF extraction, semantic search and automatic case generation are outside the implemented scope. Component/symptom labels merge case-insensitively; exact evidence remains unchanged. The native HTTP service is loopback-only, not an authenticated shared deployment.

## Published release verification — 11 December 2026

Public source `a62d62fee3291253139296f757a77e4f657ffe80` passed [Linux verification and deployment](https://github.com/zhuzhuyan93/ManualGraph/actions/runs/48668106467): all native unit tests, both delivered stores, static build, native browser regression, native/WASM parity and collection flows. [Step results](v03/published-ci.json).

The initial Linux run exposed a packaging issue: the tracked synthetic JSON had LF line endings while its distributed store fingerprint matched CRLF bytes. The release preserves the original JSON bytes under the existing `-text` attribute. A fresh Git archive then passed all 38 native tests and both store checks on Windows; Linux CI subsequently passed. Application logic, source excerpts and stored graphs were unchanged by this correction.

The [public site](https://zhuzhuyan93.github.io/ManualGraph/?collection=arduino) was then exercised through its visible UI: live engine, board filter, related-case isolation, raw source, exact brief download, successful JSON import, failed duplicate-ID import preserving the current collection, and return to the official pack. The [submission receipt](SUBMISSION_RECEIPT.md) records the published video and Devpost confirmation.
