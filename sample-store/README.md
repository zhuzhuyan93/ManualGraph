# Inspectable Relate store

`manualgraph.rl` is a native Relate 1.6.0 single-file store, created from the included synthetic manuals and cleanly closed before packaging. It contains 6 fictional equipment models, 24 cases, 157 application nodes, 222 relationships, and one internal dataset fingerprint node.

From the project root, after installing requirements:

```sh
python app.py --db sample-store/manualgraph.rl
```

The application checks the dataset fingerprint and uses live Cypher without reseeding a matching store. Use a copy if you want to experiment with writes. The regular default runtime store is `data/manualgraph.rl`.
