# Executed verification — ManualGraph 0.2

Date: **10 December 2026 (Asia/Shanghai)**. Rebuilt and tested on this Windows x86-64 desktop with Python 3.12.12 and **native relate-db 1.6.0**. No JSON fallback mode is present.

| Check | Executed result |
| --- | --- |
| Native / HTTP / metrics unittest suite | **25 passed, 0 failed, 0 skipped** |
| Chromium 159.0.8154.6 browser suite | **15 checks passed** |
| Microsoft Edge 158.0.4370.61 browser suite | **15 checks passed** |
| JavaScript syntax | `node --check static/app.js` passed |
| Python compilation | `compileall` passed for app, store and evaluation |
| Windows launcher | Existing local .venv branch started successfully; health endpoint returned Relate 1.6.0 |
| Runtime graph | 6 equipment, 24 cases, 157 application nodes, 222 edges |

The node count excludes the internal Dataset metadata node. All searches and graph outputs used the embedded native engine. Native tests were not skipped. Logs are `unit-tests.log`, `browser-chromium.log`, `browser-edge.log` and their JSON reports.

## Behaviors verified

- Native parameterized Cypher, transaction rollback and persistent close/reopen without duplicated nodes or edges.
- Queries reflect a native graph change made after startup.
- Concurrent callers and concurrent HTTP requests respect connection thread ownership.
- Equipment filtering, aliases, unknown queries and injection-like input.
- Exact source text and per-case causes/checks; shared concepts expand to separate equipment without mixing evidence.
- Graph consistency, selected Concept neighborhoods and the full native graph.
- Missing sources, unknown routes, oversized query rejection, private-path rejection and Host restriction.
- Bounded shutdown with an idle browser preconnection.
- Browser search, filter, selected case, source disclosure, graph zoom/reset/keyboard pan, focus inspection, related-case navigation, and full-graph view.
- Desktop 1440px and mobile 390px; no horizontal overflow and mobile case-to-detail navigation.
- Empty results remove stale selections; injected HTML-like queries render as text.
- Deliberately failed search and graph requests show errors and recover through retry.
- Held-response regressions cover rapid source collapse/reopen, submitting a new query while filtering is pending, and removing stale keyboard graph nodes during loading/failure.

Each browser test intentionally returns two HTTP 503 responses. The resulting two console resource errors are expected and recorded, not hidden. There were **no JavaScript page errors**, no unexpected console errors and **no non-loopback network requests** during the checked flows.

## Offline check scope

Core graph creation/search/evidence access passed while Python socket connection and DNS calls were denied. Browser requests outside loopback were blocked and recorded; none occurred. Relate's native Python client is documented not to initiate network traffic. This is not a firewall-based or packet-capture proof of all possible native behavior. Installation of Python, Relate and optional test browsers requires internet or predownloaded packages. Runtime needs no API key, CDN or cloud model.

## Reproducible synthetic evaluation

Results from `evaluation.json`:

| Metric (14 positive queries) | Field-only lexical baseline | Same matcher plus authored aliases |
| --- | --- | --- |
| Macro precision | 0.3571 | 1.0000 |
| Macro recall | 0.3571 | 1.0000 |
| Mean reciprocal rank | 0.3571 | 1.0000 |
| Correct empty results (2 negative queries) | 2 / 2 | 2 / 2 |

For the separately labeled S01 airflow-concept task, same-symptom retrieval finds 3 of 6 related cases; native Concept traversal finds all 6. Query IDs, expected IDs, returned IDs and actual timings are included in the JSON.

These author-designed examples deliberately exercise included aliases and curated relations. They are **not held out**, are too small for general performance conclusions, and make no claim about real-manual accuracy. Alias gains should not be attributed to graph inference. No recommendation is transferred between devices.

## Defects found and fixed

1. Browser preconnections could block shutdown indefinitely. An initially failing regression now passes with bounded accepted-socket timeout.
2. A disabled submit button suppressed rapid replacement searches. Submissions now remain available while the latest request owns the busy state.
3. A superseded source request could display a false timeout after reopening. Independent source-generation guards protect response/error/finally updates.
4. Old graph nodes remained focusable behind loading/error overlays. Graph state and DOM now clear before replacement loads.

Reviewers rechecked the shutdown and UI fixes. No blocking findings remained in the reviewed scope.

## Limits

No real manuals, PDF parser, semantic model, large-corpus/load test, real hardware diagnosis, cross-platform run or public deployment was verified. A demo script is supplied; a two-minute video has not been recorded. First-install branches of the Windows launcher were not tested on a clean machine; explicit uv setup and the existing-environment launch were tested here.
