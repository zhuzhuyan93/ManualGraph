# Submission receipt — ManualGraph 0.3

Verified 2026-12-11T07:10:05+08:00 (Asia/Shanghai).

- Competition: Relate by Neo4j Hackathon
- Entry: https://devpost.com/software/manualgraph
- Submission ID: 1344298
- Devpost finalization observed: **SUBMITTED**, **5/5 steps done**, **Project submitted!**
- Public page verified: updated pitch and real-source story, live demo link, WebAssembly tag and new video embed.
- Gallery: added official-source desktop/mobile screenshots; retained separately labeled synthetic screenshots.
- Repository: https://github.com/zhuzhuyan93/ManualGraph
- Tested published source commit: `a62d62fee3291253139296f757a77e4f657ffe80`
- CI: [Verify and deploy succeeded](https://github.com/zhuzhuyan93/ManualGraph/actions/runs/48668106467); individual step outcomes are in [published-ci.json](v03/published-ci.json).
- Live demo: https://zhuzhuyan93.github.io/ManualGraph/?collection=arduino
- Native store supplied to judges: `sample-store/arduino-official.rl`; `sample-store/manualgraph.rl` retains the synthetic demonstration.
- Declared mode: **Single file** for the native application; judge-only explanation also states that the browser runs WASM in memory for one session.
- Demo: https://youtu.be/Lj-kXh9YnX8; YouTube public publication confirmed, 94 seconds, English subtitle track verified during playback.
- Video: real application screen recording, Microsoft Edge `en-US-AndrewNeural` narration, synchronized English captions. YouTube processing and checks completed with no reported issues.

## Live verification

The published HTTPS site loaded real Relate 1.6.0 and the 12-case, 88-node official-source graph. A Nano ESP32 filter returned ARD05; its shared concept led to the separate UNO R4 WiFi case ARD06 with its own scope and evidence. The source section opened, and a downloaded ARD06 brief preserved the exact excerpt, source revision, attribution and hashes.

A two-case local JSON pack loaded successfully. A duplicate-ID pack was rejected with the previous collection unchanged. The official collection was then restored. No console errors were observed during the initial live engine check. These observations supplement the automated suites; they are not a hardware repair or user-study result.

## Release correction

The first Linux CI run correctly blocked deployment because Git stored the synthetic JSON with LF line endings while the bundled `.rl` fingerprint matched its original CRLF bytes. Commit `a62d62fee3291253139296f757a77e4f657ffe80` preserves those exact JSON bytes; no evidence or application logic changed. A clean Git archive passed all 38 unit tests and both distributed-store checks on Windows, followed by the successful Linux CI and deployment linked above.

## Earlier submissions

The original entry was submitted on 10 December 2026. Earlier videos remain available: [silent demonstration](https://youtu.be/goFPL_YUA4o) and [first narrated presentation](https://youtu.be/XditxOqfJtc). The public entry now embeds the new recording linked above.

Deadline shown by Devpost: 11 December 2026 21:00 EST, equivalent to 12 December 2026 10:00 Asia/Shanghai. This receipt records submission and publication, not an organizer eligibility decision or judging result.
