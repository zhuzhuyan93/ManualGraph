# ManualGraph

ManualGraph is a manual explorer for makers and support staff, demonstrated for a hackathon. A judge can search English symptom keywords, narrow the equipment, inspect a retrieved case, and follow its evidence to the exact source section. The real Relate engine supplies every displayed record and connection: native Python or WASM in a browser worker.

The official-source collection contains twelve curated documentation cases from eight Arduino Help Center articles, pinned to a source revision with exact evidence and CC BY-SA 4.0 attribution. These are authored adaptations, not observed repair records or independently tested fixes. A separate synthetic collection remains available for regression demonstrations. A shared concept is an invitation to explore a separate case; it does not transfer the cause or recommendation between equipment.

The primary surface is Operate: find a supported next check, verify its provenance, and inspect graph relationships. The official demo starts with “generic esp32”; the synthetic demo starts with “weak airflow.” No account, API key, tracking or remote query service is required. Browser assets load from the hosting site, then queries and imports run locally for that session. Reload resets the browser graph. The native application keeps its inspectable .rl file, while imported collections use a separate temporary graph. Engine health must be observed rather than assumed.

Desktop supports a results / detail / graph workspace. Narrow screens stack those tasks in the same order. Keyboard users can search, select cases, reveal source text, and inspect, pan and zoom the graph.

Structured JSON packs can be imported into either runtime after validation; a failed import leaves the current collection usable. A downloadable case brief retains exact evidence, source metadata and the distinction between related cases. Search is lexical, with authored aliases and concepts; it is not semantic retrieval or an LLM diagnosis. Empty, loading and failure states are explicit and recoverable.
