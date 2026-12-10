# ManualGraph judge-ready implementation plan

> **For agentic workers:** Use superpowers:subagent-driven-development, with spec and quality review after implementation. Continue within the user's authorized optimization scope.

**Goal:** Let a judge try real Relate queries immediately, load their own curated cases, and leave with an evidence-backed case brief.

**Architecture:** Keep the Python single-file application and its exact provenance model. Add a static browser build using the real pinned Relate WASM engine in a worker behind the existing API shape. Structured knowledge packs open as separate collections; importing must never silently overwrite an existing store. Share the current interface across runtimes.

**Tech Stack:** Python 3.12, relate-db 1.6.0, vanilla JavaScript, @relate/relate-wasm 1.6.0, Playwright, GitHub Pages.

## Confirmed direction update

The user requested downloading real data from the web. Use the official Arduino Help Center source at commit `2abb89d4ead23308d75d367a0a8e77b2b3284197`, whose LICENSE.md is CC BY-SA 4.0. Bundle eight source Markdown snapshots, full license, manifest and twelve curated cases under that license; keep original app code MIT. Preserve exact evidence, pinned source URL, line range, revision and hashes. Case labels, summaries and graph concepts are authored adaptations, not observed repair records or tested fixes. The browser should offer this official-source collection prominently, while preserving the synthetic regression collection and native store.

The central demonstration is a hardware-specific distinction: Nano ESP32 and UNO R4 WiFi can both be identified as generic ESP32, but the official documentation identifies different possible causes and restoration paths. Related cases must retain their own equipment and evidence. Do not introduce claims of user testing or real-world retrieval accuracy.

## Task 1: A real browser runtime

Files: `static/browser-client.js`, `static/browser-worker.js`, `scripts/build_web.py`, `package.json`, lockfile, `tests/browser_parity.py`; minimal changes in `static/app.js` and HTML URL handling.

- [x] Add a browser parity test for health (6 equipment, 24 cases), direct search `weak airflow`, related-case provenance, section lookup, scoped/full graph, missing evidence, unknown query, and malicious query text.
- [x] Install pinned WASM dependency; build a self-contained `web-dist/` using relative URLs, no CDN. Copy engine glue/WASM/snippets/licenses unchanged. Ignore generated files and node_modules.
- [x] Worker seeds the same `manuals.json` via parameterized Cypher, queries live for every request, ports the current response shape, catches envelope errors and worker failure. Use an isolated in-memory browser graph and clearly label its session lifetime; native `.rl` stays the durable deliverable.
- [x] Browser client has bounded request timeout, cancellation, startup failure handling; app selects adapter only in generated browser HTML. Native endpoints continue unchanged.
- [x] Run parity in Chromium and Edge. Confirm no remote network requests after local assets load. Run native unit tests. Commit only source/build manifests/tests, not generated files.

## Task 2: Bring a collection and take evidence away

Files: `knowledge_pack.py`, `graph_store.py`, `app.py`, `static/knowledge-pack.js`, `static/app.js`, HTML/CSS, browser worker, `examples/`, tests.

- [x] Define version 2 case-pack validation: required text fields, bounded lengths and case count, unique case IDs, consistent equipment/manual/concept names, actual boolean synthetic metadata, no executable markup. Use original example data with clear provenance.
- [x] Native `--data` opens a new pack only with a matching/new database; preserve fingerprint mismatch refusal. Both runtime import flows build a separate in-memory store and swap only after validation/seeding succeeds. Native session wrapper serializes requests and closes only imported stores, leaving the original durable store intact. Browser worker swaps its graph handle. Failed import keeps the prior collection usable. Browser import never leaves the browser; native import stays on loopback via bounded same-origin JSON POST.
- [x] Add an inline, accessible collection panel with file input, schema/template download, built-in official Arduino and synthetic collections, selected name/case summary and explicit session-only storage wording. No interruptive modal is necessary. Use Impeccable context and craft floor before UI edits.
- [x] Add case brief download containing current symptom, equipment, possible cause, check, exact evidence, source title/section, related concept distinction, dataset disclosure, timestamp and engine version. Do not conflate related-device advice with the selected case.
- [x] Test malformed JSON, duplicate IDs, conflict labels, oversized fields, HTML-like content, failed import preservation, successful imported query, and exported brief exact evidence. Re-run native and browser regressions. Commit.

## Task 3: Demonstrate and publish the tested release

Files: README, PRODUCT/DESIGN, evaluation/readiness docs, reports, CI workflow, Devpost copy, demo assets.

- [x] Add a 60-second judge walkthrough and browser/local mode comparison; disclose curated official-source documentation and the separate synthetic data and lexical limitations. Keep the original evaluation labeled authored rather than independent accuracy evidence.
- [x] Capture an actual running end-to-end flow at desktop/mobile sizes and check overflow, focus, loading/error and disabled controls. Address substantive findings through spec then quality review.
- [x] Build/deploy the static demo with pinned dependencies; verify live engine, search, import and evidence download at its published URL.
- [x] Record a concise real-interaction demo with professional Edge narration and accurate feature claims. Keep finite PCM mixing and existing media until replacement is verified.
- [x] Publish source/reports, refresh Devpost demo/materials, confirm submitted status, build final zip with checksum and links.

## Baseline

2026-12-10: current v0.2 source commit a43f02dd28bd73bef84abfc758b14f5472214713; 25 native tests pass. Existing public submission remains intact throughout development.

## Completion evidence

Native and browser verification, the Windows first-launch check, Linux CI, public-site checks and submission confirmation are recorded in `reports/TEST_REPORT.md` and `reports/SUBMISSION_RECEIPT.md`. Published implementation: `a62d62fee3291253139296f757a77e4f657ffe80`. Final source/media ZIP and its SHA-256 are delivered in the workspace outputs directory.
