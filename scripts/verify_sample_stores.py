"""Verify the distributed native stores, opening copies to preserve the originals."""
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from graph_store import GraphStore


def verify():
    results = []
    with tempfile.TemporaryDirectory() as folder:
        for filename, data_path, counts, case_id in (
            ('arduino-official.rl', ROOT/'examples/arduino-official/arduino-official.json', (12, 88, 119), 'ARD05'),
            ('manualgraph.rl', ROOT/'manuals.json', (24, 157, 222), 'S01'),
        ):
            copied = Path(folder)/filename
            shutil.copy2(ROOT/'sample-store'/filename, copied)
            data = json.loads(data_path.read_bytes())
            record = next(case for case in data['cases'] if case['id'] == case_id)
            with GraphStore(copied, data_path=data_path) as store:
                health = store.health()
                actual = tuple(health[key] for key in ('case_count', 'node_count', 'edge_count'))
                if actual != counts:
                    raise AssertionError(f'{filename}: expected {counts}, received {actual}')
                if store.section(case_id)['text'] != record['evidence']:
                    raise AssertionError(f'{filename}: bundled evidence differs from matching dataset')
            with GraphStore(copied, data_path=data_path) as reopened:
                if reopened.health() != health:
                    raise AssertionError(f'{filename}: close/reopen changed the graph')
            results.append({'store': filename, 'cases': counts[0], 'nodes': counts[1], 'edges': counts[2],
                            'exact_evidence': 'passed', 'close_reopen': 'passed'})
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    verify()
