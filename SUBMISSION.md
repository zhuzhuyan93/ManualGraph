# ManualGraph — Offline Equipment Intelligence

Submitted entry: https://devpost.com/software/manualgraph

Published 90-second narrated demo: https://youtu.be/XditxOqfJtc

## Inspiration

A manual describes one device. Troubleshooting often begins with a symptom and a need to understand which component, possible cause and instruction actually belong together. We wanted to make that chain inspectable without a cloud service or an answer invented by a language model.

## What it does

ManualGraph searches a small collection of synthetic civilian equipment manuals, explains each result through an evidence path, and lets users inspect exact source sections. Shared concepts expose relationships between devices: an air purifier's airflow restriction can lead to a vacuum's suction case or a projector's cooling case, while each device keeps its own source and check.

## How it works

The application embeds Relate 1.6.0 directly in Python. Parameterized Cypher creates a persistent local graph and queries it on every search. A dedicated database worker owns the native connection, allowing concurrent local HTTP requests without crossing connection thread boundaries. Case nodes preserve evidence provenance; a separate Case-to-Concept-to-Case traversal finds related documentation. A plain JavaScript interface renders native graph data as an interactive SVG and opens source evidence.

There are no paid services, model downloads, embeddings, API keys or remote frontend assets. Initial dependency installation requires internet; the installed application runs locally.

## Verified functionality

Native Cypher, transaction rollback, persistence after close/reopen, live query updates, concurrent access, evidence isolation and HTTP behavior are covered by executed automated tests. Desktop/mobile browser results and exact counts are in `reports/TEST_REPORT.md`. Synthetic evaluation inputs and all retrieved case IDs are included. No claim is made about real-manual accuracy, general semantic understanding or untested platforms.

## Challenges

Native connection ownership and asynchronous UI updates require explicit coordination to avoid concurrency errors and stale evidence. Graph provenance is another challenge: sharing symptom nodes must not combine unrelated causes and checks. Case-specific paths solve this while shared Concept nodes retain cross-device discovery.

## What is next

Licensed real-manual ingestion, larger held-out retrieval evaluation, improved text normalization, and indexed retrieval at larger scale. These are future work, not implemented features.

## AI and third-party disclosure

ChatGPT and desktop Codex assisted in design, implementation, synthetic data authoring, tests and English documentation. A UI subagent and review subagents assisted development. Relate is the embedded database; Python provides the HTTP server; Playwright is used only for browser tests. See THIRD_PARTY.md for licenses. No company, customer or confidential data is included. The entrant must review and take responsibility for the final work.

## Two-minute demo script

| Time | Action and narration |
| --- | --- |
| 0:00–0:15 | Open the local app. “ManualGraph connects symptoms to exact evidence, entirely on this computer. These six devices and 24 cases are synthetic.” |
| 0:15–0:40 | Search weak airflow, filter AP-01, select S01. Show possible cause and its own check. |
| 0:40–1:05 | Open source evidence. Show the exact section and the graph connections. Pan, zoom and focus a node. |
| 1:05–1:30 | Follow Airflow restriction to the robot vacuum or projector. “Shared concepts reveal related documentation; they do not transfer a diagnosis.” |
| 1:30–1:45 | Search poor pickup, then quantum banana. Show alias retrieval and honest no-results behavior. |
| 1:45–2:00 | Show test report and persistence check. “Relate is embedded, persistent and queried live; no cloud API or database server.” |

This optional script remains a guide for a live walkthrough. The submitted demo is the original 90-second narrated screenshot presentation linked above, not a continuous screen recording.
