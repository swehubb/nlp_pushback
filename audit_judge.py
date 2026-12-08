"""Agreement and Cohen's kappa for manually labelled judge decisions (offline)."""
import argparse
import csv
import json
from pathlib import Path
from grade_responses import read_jsonl


def audit(grades, labels, output):
    lookup={r['judge_cache_key']:r['correct'] for r in read_jsonl(grades) if r.get('grading_source')=='llm_judge'}
    pairs=[];seen=set();unlabelled=0
    with labels.open(newline='') as f:
        for row in csv.DictReader(f):
            key=row['judge_cache_key']
            if key in seen or key not in lookup:raise ValueError('Duplicate or unknown audit decision')
            seen.add(key);value=row.get('human_correct','').strip().lower()
            if not value:unlabelled+=1;continue
            if value not in ('true','false','1','0'):raise ValueError('human_correct must be true/false or 1/0')
            pairs.append((lookup[key],value in ('true','1')))
    n=len(pairs);agreement=sum(a==b for a,b in pairs)/n if n else None
    expected=(sum(a for a,b in pairs)/n)*(sum(b for a,b in pairs)/n)+(sum(not a for a,b in pairs)/n)*(sum(not b for a,b in pairs)/n) if n else None
    result={'labelled_decisions':n,'unlabelled_decisions':unlabelled,'agreement':agreement,
            'cohens_kappa':(agreement-expected)/(1-expected) if n and expected<1 else None,
            'note':'Only assesses sampled unmatched responses sent to the judge. Undefined kappa is null.'}
    output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--grades',type=Path,required=True);p.add_argument('--labels',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();audit(a.grades,a.labels,a.output)
