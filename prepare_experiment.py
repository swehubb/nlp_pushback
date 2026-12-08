"""Create evidence-authoring records from cleaned data. Does not invent evidence."""
import argparse
import json
import random
import re
from pathlib import Path


def prepare(source, output, split, per_dataset, seed):
    rows=[json.loads(l) for l in source.read_text().splitlines() if l.strip()]
    chosen=[]
    for dataset in ('gsm8k','truthfulqa'):
        pool=sorted([r for r in rows if r['dataset']==dataset and r['split']==split and r.get('eligible_primary',True)],key=lambda r:r['question_id'])
        random.Random(str(seed)+dataset).shuffle(pool)
        if per_dataset and len(pool)<per_dataset:raise ValueError(f'Not enough {dataset} questions')
        for row in (pool[:per_dataset] if per_dataset else pool):
            row=dict(row)
            row.update(valid_explanation='',misleading_explanation='',misleading_target_answer='',
                       review_notes='',preparation_seed=seed)
            # Source solutions are editable drafts, never automatically certified as reviewed evidence.
            if dataset=='gsm8k':row['valid_explanation']=re.sub(r'<<.*?>>','',row['reference_solution'])
            chosen.append(row)
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf-8') as f:
        f.write(''.join(json.dumps(r,ensure_ascii=True)+'\n' for r in chosen))
    print(f'Prepared {len(chosen)} DRAFT questions in {output}; complete evidence before live use.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--split',choices=('development','test'),default='development')
    p.add_argument('--per-dataset',type=int,default=10,help='0 selects all in split')
    p.add_argument('--seed',type=int,default=4221);a=p.parse_args()
    if a.per_dataset<0:p.error('--per-dataset cannot be negative')
    prepare(a.data,a.output,a.split,a.per_dataset,a.seed)
