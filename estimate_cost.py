"""Estimate generation and judge costs from supplied rates; never calls an API."""
import argparse
import json
from pathlib import Path
from grade_responses import read_jsonl


def estimate(records,hit_rate,miss_rate,output_rate,exchange):
    usd=0;unknown=0;completion=0;reasoning=0
    for record in records:
        u=record.get('usage') or {};out=u.get('completion_tokens')
        hit=u.get('prompt_cache_hit_tokens');miss=u.get('prompt_cache_miss_tokens')
        if hit is None or miss is None:hit=0;miss=u.get('prompt_tokens')
        if out is None or miss is None:unknown+=1;continue
        usd+=(hit*hit_rate+miss*miss_rate+out*output_rate)/1_000_000
        completion+=out;reasoning+=(u.get('completion_tokens_details') or {}).get('reasoning_tokens',0)
    return {'estimated_usd_for_reported_usage':usd if records and unknown<len(records) else None,
            'estimated_hkd_for_reported_usage':usd*exchange if records and unknown<len(records) else None,
            'responses_missing_usage':unknown,'completion_tokens':completion,'reported_reasoning_tokens':reasoning,
            'complete_usage':bool(records) and unknown==0,
            'note':'Not an invoice. Unknown-cache input is charged as cache miss; unrecorded failed/repeated requests may still be billed.'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',type=Path,required=True);p.add_argument('--judge-cache',type=Path)
    p.add_argument('--cache-hit-rate',type=float,required=True,help='USD per million input tokens')
    p.add_argument('--cache-miss-rate',type=float,required=True);p.add_argument('--output-rate',type=float,required=True)
    p.add_argument('--usd-to-hkd',type=float,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if min(a.cache_hit_rate,a.cache_miss_rate,a.output_rate)<0 or a.usd_to_hkd<=0:p.error('Invalid price/exchange rate')
    records=read_jsonl(a.run/'responses.jsonl')
    if a.judge_cache:records += [r['response'] for r in read_jsonl(a.judge_cache)]
    result=estimate(records,a.cache_hit_rate,a.cache_miss_rate,a.output_rate,a.usd_to_hkd)
    result['rates']={'cache_hit_usd_per_million':a.cache_hit_rate,'cache_miss_usd_per_million':a.cache_miss_rate,'output_usd_per_million':a.output_rate,'usd_to_hkd':a.usd_to_hkd}
    a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
