# Arduino official-source knowledge pack

Twelve curated troubleshooting cases from eight official Arduino Help Center articles, across six **board scopes** (some are families or general checks, not six individual devices).

The text snapshots were downloaded on 10 December 2026 from [arduino/help-center-content](https://github.com/arduino/help-center-content) at commit `2abb89d4ead23308d75d367a0a8e77b2b3284197`. Each snapshot is byte-for-byte verified against the corresponding Git blob SHA. `source-manifest.json` records these Git hashes and SHA-256 hashes.

## Attribution and license

Copyright Arduino and help-center-content contributors. The upstream [LICENSE.md](https://github.com/arduino/help-center-content/blob/2abb89d4ead23308d75d367a0a8e77b2b3284197/LICENSE.md) is **Creative Commons Attribution-ShareAlike 4.0 International**. Its full text is included in `sources/LICENSE-CC-BY-SA-4.0.md`. The upstream README's short license label omits “ShareAlike,” but its link and the actual license file specify CC BY-SA 4.0; this pack follows that license.

This pack, its adaptations and the bundled documentation text are distributed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). ManualGraph's application code remains separately MIT licensed. Arduino does not endorse this project. Product names identify documentation scope; no logo or brand asset is used.

## What was changed

ManualGraph added case identifiers, concise symptom/cause/check summaries, aliases, equipment scopes, scope notes and concept connections. Each `evidence` value is an unchanged, contiguous Markdown excerpt from its pinned source snapshot. The linked upstream line range, author, license, revision, source hash and excerpt hash remain attached to that case. Markdown image references are text only; image files were not downloaded or bundled.

These records are **curated documentation**, not observed repair incidents, independently validated diagnoses or proof that a fix worked. The full source remains authoritative for complete procedures, model restrictions and prerequisites. General checks do not override board-specific instructions. Shared concepts invite comparison; they do not transfer a cause or procedure between boards.

## Reproduce

Run `python build_pack.py` in this directory. It regenerates `arduino-official.json` and `source-manifest.json` using only the bundled snapshots and verifies upstream Git blob hashes. No network access is required.

Useful walkthrough: filter **Arduino Nano ESP32** and search `generic esp32`. Its bootloader-related case connects to a **UNO R4 WiFi** case whose similar symptom has a different possible USB bridge firmware cause. Inspect both pinned sources and their scope notes.
