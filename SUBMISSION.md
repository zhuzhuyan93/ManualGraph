# ManualGraph — Follow the evidence

Submitted entry: https://devpost.com/software/manualgraph

Live browser demo: https://zhuzhuyan93.github.io/ManualGraph/?collection=arduino

Published 94-second narrated screen recording: https://youtu.be/Lj-kXh9YnX8

## Inspiration

“Detected as generic ESP32” sounds like one problem. For an Arduino Nano ESP32 and an UNO R4 WiFi, the official documentation points to different possible causes and restoration paths. A useful troubleshooting tool must preserve that distinction while helping people discover related knowledge.

ManualGraph is a documentation workbench for makers and technical support teams: start with a symptom, narrow the equipment, and follow a check back to the source that supports it.

## What it does

Try it immediately at https://zhuzhuyan93.github.io/ManualGraph/?collection=arduino — no installation, account or API key.

Search **generic esp32** and choose **Arduino Nano ESP32**. Case ARD05 explains that its Arduino bootloader may be missing. Follow the shared **USB device identification** concept to ARD06, **Arduino UNO R4 WiFi**: a similar symptom concerns USB bridge firmware. Each case retains its own equipment, possible cause, check and exact supporting excerpt.

The official-source collection adapts eight Arduino Help Center articles into twelve curated documentation cases across six board scopes. It includes the original source snapshots, pinned revision, line ranges, SHA-256 hashes and CC BY-SA 4.0 attribution. These are documentation cases, not observed repairs or independently tested fixes.

Users can import a structured JSON knowledge pack. Validation and graph construction finish before the application switches collections; an invalid file leaves the current graph available. Downloadable case briefs preserve exact evidence and attribution for a support handoff. A separate collection provides 24 clearly labeled synthetic cases for regression demonstrations.

## How we built it

Relate 1.6.0 powers both runtimes. The native Python application stores an inspectable graph in a single `.rl` file, with one owner thread handling database calls. The browser runs the real Relate WASM engine in a dedicated worker. Its graph is session-only, and imports stay in the browser. There is no separate database server or cloud inference dependency.

Parameterized Cypher follows equipment → case → possible cause/check → supporting section. A separate case → concept ← case traversal discovers related cases without transferring a procedure between devices. Search uses deterministic English keywords and authored aliases; it does not claim semantic understanding or automated diagnosis.

The interface uses vanilla JavaScript and SVG, including keyboard-accessible graph inspection. A reproducible static build pins dependencies and retains engine and documentation licenses. CI verifies the native and browser flows before publishing the demo.

## Challenges and what we learned

The most important boundary was provenance. A shared symptom should create a useful connection, not an unsupported recommendation. We kept causes, checks and evidence attached to their original case and made the device scope visible.

Running the same application in Python and WASM also exposed differences in validation, asynchronous loading and database lifetimes. We added parity checks, atomic collection replacement and stale-response protection. A failed import or an older response must not silently replace the user's current context.

## Accomplishments

An install-free demonstration executes live graph queries, while the native version ships inspectable single-file stores. Executed Windows verification includes 38 native unit tests and 72 browser check groups across Chromium and Microsoft Edge, covering source integrity, native/browser parity, import failures, stale responses and large-graph rendering. Logs are in reports/TEST_REPORT.md.

The repository includes reproducible source-pack generation, exact-evidence export and a short judge walkthrough. The original synthetic retrieval evaluation is explicitly labeled author-designed, not independent evidence of real-manual accuracy.

## What's next

The next validation step is observation with real makers and support staff. Larger collections, PDF ingestion and assisted case authoring are future work. Any automated extraction would still need source ownership, model scope and human review before publication.

## Attribution and AI assistance

Arduino documentation and the adapted official-source collection are CC BY-SA 4.0, with attribution and changes recorded in the repository. Original application code and synthetic data are MIT licensed; Relate's Apache-2.0 license and notices are included. No Arduino endorsement is implied.

ChatGPT and desktop Codex assisted with design, implementation, structured curation, testing, documentation and demo production, including implementation and review subagents. The demo uses Microsoft Edge neural speech synthesis. No employer, customer or confidential documents are included.

Source and runnable project: https://github.com/zhuzhuyan93/ManualGraph
