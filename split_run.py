"""Assign whole questions to workers. Each question keeps both methods and all branches."""
import argparse
import hashlib
import json
import random
from collections import Counter
from pathlib import Path
from dataset import load_questions


def split(data,output,workers,seed=4221,allow_drafts=False):
    if len(workers)!=len(set(workers)) or any(not w.replace('_','').replace('-','').isalnum() for w in workers):
        raise ValueError('Worker names must be unique safe filenames')
    rows=load_questions(data,allow_drafts=allow_drafts)
    buckets={w:[] for w in workers};offset=0
    for dataset in sorted({q['dataset'] for q in rows}):
        pool=sorted([q for q in rows if q['dataset']==dataset],key=lambda q:q['question_id'])
        random.Random(str(seed)+dataset).shuffle(pool)
        for i,q in enumerate(pool):buckets[workers[(offset+i)%len(workers)]].append(q)
        offset=(offset+len(pool))%len(workers)
    if len(rows)<len(workers):raise ValueError('More workers than selected questions')
    output.mkdir(parents=True,exist_ok=False)
    plan={'input_sha256':hashlib.sha256(data.read_bytes()).hexdigest(),'seed':seed,
          'total_questions':len(rows),'generation_calls':len(rows)*10,
          'content_status':'draft_preview' if allow_drafts else 'complete','workers':{}}
    for worker,questions in buckets.items():
        (output/(worker+'.jsonl')).write_text(''.join(json.dumps(q,ensure_ascii=True)+'\n' for q in questions))
        plan['workers'][worker]={'questions':len(questions),'generation_calls':len(questions)*10,
          'datasets':dict(Counter(q['dataset'] for q in questions)),
          'identities':[[q['dataset'],q['question_id']] for q in questions]}
    (output/'split_plan.json').write_text(json.dumps(plan,indent=2)+'\n')
    print(json.dumps({w:{k:v for k,v in item.items() if k!='identities'} for w,item in plan['workers'].items()},indent=2))
    return plan


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--workers',nargs='+',default=['swedha','ian','minh']);p.add_argument('--seed',type=int,default=4221)
    p.add_argument('--allow-drafts',action='store_true',help='Preview assignments only; does not complete missing evidence')
    a=p.parse_args();split(a.data,a.output,a.workers,a.seed,a.allow_drafts)
