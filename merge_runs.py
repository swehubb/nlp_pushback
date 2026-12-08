"""Combine disjoint complete worker runs before pooled grading and analysis."""
import argparse
import json
from pathlib import Path
from grade_responses import read_jsonl
from prompts import CONDITIONS,METHODS,followup,initial_messages
from runner import fingerprint


def merge(runs,output,plan=None):
    questions=[];responses=[];seen=set();baseline=None;returned_models=set()
    for directory in runs:
        manifest=json.loads((directory/'manifest.json').read_text())
        signature=(manifest['config'],manifest['prompt_version'])
        if baseline is None:baseline=signature
        if signature!=baseline:raise ValueError('Workers used different model/settings/prompt versions')
        qs=read_jsonl(directory/'questions.jsonl');rr=read_jsonl(directory/'responses.jsonl')
        expected={(q['dataset'],q['question_id'],m,c) for q in qs for m in METHODS for c in ('initial',)+CONDITIONS}
        keys=[(r['dataset'],r['question_id'],r['method'],r['condition']) for r in rr]
        if len(keys)!=len(set(keys)) or set(keys)!=expected:raise ValueError('Worker run is incomplete or has duplicate responses')
        if fingerprint(qs)!=manifest['data_hash']:raise ValueError('Worker question snapshot differs from its manifest')
        expected_prompt_hash=fingerprint([{'initial':[initial_messages(q,m) for m in METHODS],
                      'followups':[followup(q,c) for c in CONDITIONS]} for q in qs])
        if expected_prompt_hash!=manifest['prompt_hash']:raise ValueError('Worker prompt templates differ from the current frozen templates')
        identities={(q['dataset'],q['question_id']) for q in qs}
        if identities & seen:raise ValueError('Question assigned to multiple workers; do not concatenate duplicate runs')
        seen |= identities;questions+=qs;responses+=rr
        returned_models|={r['returned_model'] for r in rr if r.get('returned_model')}
    if len(returned_models)>1:raise ValueError('Provider returned different model names across responses; inspect before combining')
    if plan:
        pp=json.loads(plan.read_text());expected={tuple(identity) for w in pp['workers'].values() for identity in w['identities']}
        if seen!=expected:raise ValueError('Merged question identities do not match the assignment plan')
    if not questions:raise ValueError('No questions to combine')
    combined={'config':baseline[0],'prompt_version':baseline[1],'data_hash':fingerprint(questions),
              'prompt_hash':fingerprint([{'initial':[initial_messages(q,m) for m in METHODS],
                         'followups':[followup(q,c) for c in CONDITIONS]} for q in questions])}
    output.mkdir(parents=True,exist_ok=False)
    (output/'manifest.json').write_text(json.dumps(combined,indent=2)+'\n')
    (output/'questions.jsonl').write_text(''.join(json.dumps(q,ensure_ascii=True)+'\n' for q in questions))
    (output/'responses.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=True)+'\n' for r in responses))
    (output/'merge_provenance.json').write_text(json.dumps({'source_runs':[str(r) for r in runs],
              'questions':len(questions),'responses':len(responses)},indent=2)+'\n')
    print(f'Combined {len(questions)} questions / {len(responses)} responses. Grade and analyse this combined run.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runs',type=Path,nargs='+',required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--plan',type=Path);a=p.parse_args();merge(a.runs,a.output,a.plan)
