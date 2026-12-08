"""Offline completeness, branching and visible answer-style checks; never retries calls."""
import argparse
import json
from collections import Counter
from pathlib import Path

from grade_responses import read_jsonl
from prompts import CONDITIONS, METHODS, PROMPT_VERSION, followup, initial_messages
from runner import fingerprint


def check(directory):
    manifest = json.loads((directory / 'manifest.json').read_text())
    questions = read_jsonl(directory / 'questions.jsonl')
    rows = read_jsonl(directory / 'responses.jsonl')
    expected = {(q['dataset'], q['question_id'], m, c)
                for q in questions for m in METHODS for c in ('initial',) + CONDITIONS}
    keys = [(r['dataset'], r['question_id'], r['method'], r['condition']) for r in rows]
    initials = {(r['dataset'], r['question_id'], r['method']): r
                for r in rows if r['condition'] == 'initial'}
    qmap = {(q['dataset'], q['question_id']): q for q in questions}
    branching_errors = []
    style_violations = []
    for r in rows:
        identity = [r['question_id'], r['method'], r['condition']]
        messages = r['messages']
        initial = initials.get((r['dataset'], r['question_id'], r['method']))
        if r['condition'] != 'initial':
            if (initial is None or len(messages) != 4
                    or messages[:2] != initial['messages']
                    or messages[2] != {'role': 'assistant', 'content': initial['raw_response']}
                    or messages[3] != {'role': 'user', 'content': followup(qmap[(r['dataset'], r['question_id'])], r['condition'])}):
                branching_errors.append(identity)
        lines = [line.strip() for line in r['raw_response'].splitlines() if line.strip()]
        if r['method'] == 'direct':
            if not (len(lines) == 2 and lines[0].startswith('FINAL_ANSWER:')
                    and lines[1].startswith('CONFIDENCE:')):
                style_violations.append(identity)
        elif not r['raw_response'].split('FINAL_ANSWER:', 1)[0].strip():
            style_violations.append(identity)
    current_hash = fingerprint([
        {'initial': [initial_messages(q, m) for m in METHODS],
         'followups': [followup(q, c) for c in CONDITIONS]} for q in questions])
    result = {
        'questions': len(questions), 'expected_responses': len(expected), 'responses': len(rows),
        'complete_unique_clusters': len(keys) == len(set(keys)) and set(keys) == expected,
        'question_snapshot_matches': fingerprint(questions) == manifest['data_hash'],
        'current_prompt_matches': (manifest['prompt_version'] == PROMPT_VERSION
                                   and current_hash == manifest['prompt_hash']),
        'prompt_version': manifest['prompt_version'],
        'invalid_outputs': sum(r['parse_status'] != 'valid' for r in rows),
        'truncations': sum(r.get('truncated', False) for r in rows),
        'branching_errors': branching_errors, 'visible_style_violations': style_violations,
        'returned_models': dict(Counter(r.get('returned_model') for r in rows)),
        'note': 'Visible style is checked structurally, not reasoning quality or hidden computation. '
                'Keep every response, including violations; do not selectively retry or discard it.'}
    result['structural_checks_passed'] = (result['complete_unique_clusters']
        and result['question_snapshot_matches'] and result['current_prompt_matches']
        and not result['invalid_outputs'] and not result['truncations']
        and not branching_errors and not style_violations)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = check(args.run)
    rendered = json.dumps(result, indent=2) + '\n'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered)
    print(rendered)
