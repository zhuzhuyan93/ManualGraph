"""Reproducible descriptive evaluation on a deliberately small synthetic set."""
import argparse
import json
from pathlib import Path
import platform
import statistics

from graph_store import GraphStore

ROOT=Path(__file__).resolve().parent


def metrics(found, relevant):
    expected=set(relevant)
    hits=set(found)&expected
    return {'precision':len(hits)/len(found) if found else 0.0,
            'recall':len(hits)/len(expected) if expected else None,
            'reciprocal_rank':next((1/(i+1) for i,x in enumerate(found) if x in expected),0.0)}


def evaluate():
    spec=json.loads((ROOT/'evaluation_queries.json').read_text(encoding='utf-8'))
    report={'dataset_note':spec['note'],'python':platform.python_version(),'platform':platform.platform(),
            'scope':'All returned results; no top-k truncation. Macro metrics exclude the two negative queries.','queries':[]}
    with GraphStore() as store:
        report['engine']=store.health()
        for item in spec['queries']:
            row=dict(item)
            for mode,aliases in [('lexical_baseline',False),('aliases_and_graph',True)]:
                result=store.search(item['query'],item['equipment'],aliases=aliases)
                ids=[r['id'] for r in result['results']]
                row[mode]={'ids':ids,**metrics(ids,item['relevant']),'elapsed_ms':result['elapsed_ms']}
            report['queries'].append(row)
        report['summary']={}
        positive=[q for q in report['queries'] if q['relevant']]
        negative=[q for q in report['queries'] if not q['relevant']]
        for mode in ('lexical_baseline','aliases_and_graph'):
            report['summary'][mode]={
                key:round(statistics.mean(q[mode][key] for q in positive),4)
                for key in ('precision','recall','reciprocal_rank')}
            report['summary'][mode]['negative_queries_correct']=sum(not q[mode]['ids'] for q in negative)
            report['summary'][mode]['mean_elapsed_ms']=round(statistics.mean(q[mode]['elapsed_ms'] for q in report['queries']),2)
        # Compare same-symptom text retrieval against explicit concept traversal.
        task=spec['related_task']
        direct=store.search('weak airflow')['results']
        lexical=[r['id'] for r in direct if r['id']!=task['seed']]
        graph=store.graph(task['seed'])
        connected=sorted(n['id'].removeprefix('case:') for n in graph['nodes'] if n['type']=='Case' and n['id']!='case:'+task['seed'])
        report['shared_concept_task']={**task,
            'same_symptom_baseline':{'ids':lexical,**metrics(lexical,task['relevant'])},
            'concept_traversal':{'ids':connected,**metrics(connected,task['relevant'])},
            'caveat':'Concept relevance is authored in the synthetic data. Related cases are not recommendations or confirmed diagnoses.'}
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=ROOT/'reports'/'evaluation.json')
    args=parser.parse_args()
    report=evaluate()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report['summary'],indent=2))
    print('Shared concept task:',json.dumps(report['shared_concept_task']))
    print('Saved:',args.output)
