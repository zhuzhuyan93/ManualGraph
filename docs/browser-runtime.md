# Browser runtime

The static build runs the real `@relate/relate-wasm` 1.6.0 engine in a dedicated
Worker. It seeds the bundled `manuals.json` using parameterized Cypher and runs
fresh graph queries for health, equipment, search, sections and graph views. It
does not replay saved responses or open the native `.rl` file.

```sh
npm ci --ignore-scripts
python scripts/build_web.py
python -m http.server 8080 --directory web-dist
```

Open `http://localhost:8080/`. For remote hosting, serve the contents of
`web-dist/` over HTTPS, including a GitHub Pages repository subdirectory. HTTPS
and localhost HTTP provide the secure context required by `crypto.subtle` for
the dataset fingerprint; ordinary HTTP on a remote host or LAN address is
unsupported. The build contains the full pinned npm package, its relative
snippets and license; there are no CDN references. The browser needs no
installation. Opening the HTML directly with `file://` is unsupported; use the
local HTTP server above. Serving `.wasm` as `application/wasm` avoids a loader
fallback warning.

The browser database lives only in the current page session. Reloading rebuilds
the curated collection. Queries continue offline after the assets have loaded;
offline reload is not promised. Native mode still uses `app.py`, with its existing
HTTP endpoints and optional persistent `.rl` store unchanged.

`browser-entry.js` is inserted only into generated HTML. It installs the request
adapter before loading the shared UI. Startup is bounded to 60 seconds; each
request is bounded to 15 seconds after startup. A timeout or Worker failure
terminates the Worker and rejects outstanding requests. Reload starts a fresh
session. Abort cancels a caller's wait, removes its listeners and discards late
replies; a synchronous WASM statement already executing may finish. Its execution
deadline remains active so a cancelled query cannot leave a hung Worker. The
browser handles engine error envelopes as errors rather than successful empty
results. A WASM trap ends the session.

Run the browser/native integration comparison after building:

```sh
python tests/browser_parity.py
python tests/browser_parity.py --channel msedge
python -m unittest discover -s tests -p "test_*.py" -v
```

These checks compare actual WASM responses to native Relate, including evidence
ownership, scoped/full graphs, aliases, missing evidence and injection-shaped
input. They also verify a subdirectory deployment, untouched vendored bytes,
zero external requests, offline operations after loading, live mutation
visibility, engine envelopes and Worker lifecycle failures. The optional browser
tests require Playwright and the selected Chromium/Edge installation.
