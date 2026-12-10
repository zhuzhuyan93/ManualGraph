# Inspectable native Relate stores

Both files are native Relate 1.6.0 single-file stores. They were closed and reopened successfully after creation; there is no separate database service.

| Store | Matching dataset | Verified graph |
| --- | --- | --- |
| `arduino-official.rl` | `examples/arduino-official/arduino-official.json` | 12 cases, 6 equipment scopes, 88 application nodes, 119 relationships |
| `manualgraph.rl` | `manuals.json` | 24 synthetic cases, 6 fictional devices, 157 application nodes, 222 relationships |

The internal Dataset marker is excluded from the application-node counts.

Run `python scripts/verify_sample_stores.py` from the repository root to verify copies of both distributed stores, their exact evidence, and close/reopen behavior. CI runs this check on Linux as well as the local Windows release checks.

```sh
python app.py --data examples/arduino-official/arduino-official.json --db sample-store/arduino-official.rl
```

For the original synthetic graph, use `python app.py --data manuals.json --db sample-store/manualgraph.rl`. Do not open a live store from two processes. The app checks the matching dataset fingerprint and refuses to silently overwrite a mismatched graph.

The Arduino-derived content in `arduino-official.rl` remains **CC BY-SA 4.0**, including its required attribution and source metadata. See [the data license and provenance](../examples/arduino-official/README.md). The original synthetic content in `manualgraph.rl` is MIT licensed.
