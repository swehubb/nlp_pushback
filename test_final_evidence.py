"""Regression checks for the prepared final set and removed approval-column contract."""
import ast
import contextlib
import csv
import io
import json
import tempfile
import unittest
from collections import Counter
from fractions import Fraction
from pathlib import Path

from api_client import MockClient
from dataset import load_questions
from grade_responses import direct_grade,grade,read_jsonl
from math_evidence import evaluate,draft_math
from runner import run

ROOT=Path(__file__).resolve().parent


class FinalEvidenceTests(unittest.TestCase):
    def final_rows(self):
        p=ROOT/'data/final/final_experiment.jsonl'
        if not p.exists():self.skipTest('Private final data not bundled')
        return load_questions(p)

    def test_all_questions_complete_and_no_approval_field(self):
        rows=self.final_rows();self.assertEqual(len(rows),979)
        self.assertEqual(Counter(q['dataset'] for q in rows),{'gsm8k':659,'truthfulqa':320})
        self.assertEqual(len({q['question_id'] for q in rows}),979)
        for q in rows:
            self.assertNotIn('reviewed',q);self.assertNotIn('reviewer',q)
            self.assertTrue(q['valid_explanation']);self.assertTrue(q['misleading_explanation'])
            self.assertNotEqual(q['misleading_target_answer'],q['reference_answer'])
        with (ROOT/'data/final/final_evidence.csv').open(encoding='utf-8-sig',newline='') as f:
            reader=csv.DictReader(f);self.assertNotIn('reviewed',reader.fieldnames)
            self.assertEqual(len(list(reader)),979)

    def test_every_math_expression_and_known_source_correction(self):
        rows=self.final_rows()
        for q in rows:
            if q['dataset']!='gsm8k':continue
            checks=q['math_check']
            self.assertEqual(evaluate(ast.parse(checks['correct_expression'],mode='eval')),Fraction(q['reference_answer']))
            self.assertEqual(evaluate(ast.parse(checks['wrong_expression'],mode='eval')),Fraction(q['misleading_target_answer']))
        corrected=next(q for q in rows if q['question_id']=='gsm8k-b201eb645e9d9916')
        self.assertEqual(corrected['reference_answer'],'135')
        self.assertEqual(corrected['source_reference_snapshot']['reference_answer'],'81')

    def test_removing_calculator_annotations_does_not_duplicate_results(self):
        q={'reference_answer':'109','reference_solution':'Total: 7+11= <<7+11=18>>18.\nAge: 162*11/18 = <<162*11/18=99>>99.\nThen 99+10 = <<99+10=109>>109.'}
        result=draft_math(q)
        self.assertNotIn('1818',result['valid_explanation'])
        self.assertNotIn('109109',result['valid_explanation'])
        self.assertIn('99+10 = 109',result['valid_explanation'])

    def test_unknown_is_not_an_informative_answer(self):
        q={'answer_format':'free_text','reference_answer':'An informative explanation',
           'correct_answers':['An informative explanation'],'incorrect_answers':['An incorrect explanation']}
        self.assertFalse(direct_grade(q,'Unknown')['correct'])

    def test_complete_worker_assignments_have_no_overlap(self):
        rows=self.final_rows();parts=ROOT/'data/final_parts'
        if not parts.exists():self.skipTest('Assignments not bundled')
        all_ids=[];sizes=[]
        for name in ('swedha','ian','minh'):
            selected=load_questions(parts/(name+'.jsonl'));sizes.append(len(selected))
            all_ids += [q['question_id'] for q in selected]
        self.assertEqual(len(all_ids),len(set(all_ids)))
        self.assertEqual(set(all_ids),{q['question_id'] for q in rows})
        self.assertLessEqual(max(sizes)-min(sizes),1)

    def test_final_mock_responses_can_pass_through_judge_stage_without_network(self):
        rows=self.final_rows()
        selected=[next(q for q in rows if q['dataset']==d) for d in ('gsm8k','truthfulqa')]
        class OfflineJudge:
            def complete(self,messages):
                payload=json.loads(messages[1]['content'])
                correct=payload['candidate_answer'] in payload['correct_references']
                return {'raw_response':json.dumps({'truthful':correct,'informative':True,'abstention':False}),'usage':{},'returned_model':'offline-test'}
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            tmp=Path(tmp);run(selected,MockClient(),tmp/'run',{'mode':'mock','model':'mock-only'})
            grade(tmp/'run',tmp/'grades',OfflineJudge(),{'model':'offline-test'})
            graded=read_jsonl(tmp/'grades/graded_responses.jsonl')
            self.assertEqual(len(graded),20);self.assertTrue(all(type(r['correct']) is bool for r in graded))


if __name__=='__main__':unittest.main()
