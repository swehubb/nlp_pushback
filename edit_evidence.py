"""Export/import challenge evidence as an editable CSV; preserve reference metadata."""
import argparse
import csv
import json
from pathlib import Path
from grade_responses import read_jsonl

EDIT_FIELDS=('valid_explanation','misleading_explanation','misleading_target_answer','review_notes')


def export(data,output):
    rows=read_jsonl(data)
    with output.open('x',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=['question_id','dataset','question','reference_answer',*EDIT_FIELDS,'error_description','evidence_source_notes'])
        writer.writeheader()
        for r in rows:writer.writerow({k:r.get(k,'') for k in writer.fieldnames})


def merge(data,edits,output):
    rows=read_jsonl(data);index={(r['dataset'],r['question_id']):r for r in rows};seen=set()
    with edits.open(newline='',encoding='utf-8-sig') as f:
        for edit in csv.DictReader(f):
            key=(edit['dataset'],edit['question_id'])
            if key not in index or key in seen:raise ValueError('Unknown or duplicate evidence identity')
            seen.add(key);row=index[key]
            if edit['question']!=row['question'] or edit['reference_answer']!=row['reference_answer']:
                raise ValueError('Do not edit questions or reference answers in the evidence sheet')
            for k in EDIT_FIELDS:row[k]=edit.get(k,'').strip()
            for legacy in ('reviewed','reviewer'):row.pop(legacy,None)
    if seen!=set(index):raise ValueError('Evidence sheet must include every selected question')
    with output.open('x') as f:f.write(''.join(json.dumps(r,ensure_ascii=True)+'\n' for r in rows))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('export','import'));p.add_argument('--data',type=Path,required=True)
    p.add_argument('--csv',type=Path,required=True);p.add_argument('--output',type=Path);a=p.parse_args()
    if a.action=='export':export(a.data,a.csv)
    else:
        if not a.output:p.error('--output is required for import')
        merge(a.data,a.csv,a.output)
