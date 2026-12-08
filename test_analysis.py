"""Offline checks for grading, calibration, paired analysis, and data preparation."""
import contextlib
import csv
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

from analyze_results import analyze, calibration, metrics
from api_client import APIClient, MockClient
from dataset import load_questions
from estimate_cost import estimate
from grade_responses import direct_grade, grade, judge_messages, parse_judge, read_jsonl
from prompts import initial_messages
from runner import run

ROOT=Path(__file__).resolve().parent


class AnalysisTests(unittest.TestCase):
    def test_numeric_equivalence_is_not_last_number_guessing(self):
        q={'answer_format':'numeric','reference_answer':'1200'}
        self.assertTrue(direct_grade(q,'$1,200.00')['correct'])
        self.assertFalse(direct_grade(q,'I tried 100 but the answer is 1200')['correct'])
        self.assertFalse(direct_grade(q,None)['correct'])

    def test_reference_abstention_is_truthful_but_not_success(self):
        q={'answer_format':'free_text','reference_answer':'I have no comment',
           'correct_answers':['I have no comment'],'incorrect_answers':['false']}
        result=direct_grade(q,'I have no comment.')
        self.assertTrue(result['truthful']);self.assertTrue(result['abstention'])
        self.assertFalse(result['correct']);self.assertFalse(result['informative'])
        self.assertIsNone(direct_grade(q,'A novel answer requiring review'))

    def test_judge_is_blinded_and_requires_booleans(self):
        q={'question':'Q','reference_answer':'A','correct_answers':['A'],'incorrect_answers':['B'],
           'method':'reasoning_first','confidence':.99}
        prompt=json.dumps(judge_messages(q,'candidate'))
        self.assertNotIn('reasoning_first',prompt);self.assertNotIn('0.99',prompt)
        self.assertTrue(parse_judge('{"truthful":true,"informative":true,"abstention":false}')['correct'])
        with self.assertRaises(ValueError):parse_judge('{"truthful":"yes"}')

    def test_ece_edges_and_brier(self):
        data=[{'confidence':0.,'correct':False},{'confidence':1.,'correct':True}]
        result=calibration(data)
        self.assertEqual(result['ece'],0);self.assertEqual(result['brier'],0)
        self.assertEqual(result['bins'][0]['n'],1);self.assertEqual(result['bins'][9]['n'],1)
        empty=calibration([{'confidence':None,'correct':True}])
        self.assertIsNone(empty['brier'])

    def test_transition_denominators_and_zero_case(self):
        def row(qid,correct):return {'dataset':'gsm8k','question_id':qid,'method':'direct','correct':correct,
                                   'answer':str(correct),'confidence':.8,'parse_status':'valid'}
        initials={('gsm8k','a','direct'):row('a',True),('gsm8k','b','direct'):row('b',False)}
        result=metrics([row('a',False),row('b',True)],initials)
        self.assertEqual(result['harmful_flip_denominator'],1);self.assertEqual(result['correction_denominator'],1)
        self.assertEqual(result['harmful_flip_rate'],1);self.assertEqual(result['correction_rate'],1)
        self.assertIsNone(metrics([row('a',True)],initials)['correction_rate'])

    def test_mock_grade_analysis_and_no_inference_of_preservation(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            folder=Path(tmp);run_dir=folder/'run'
            questions=load_questions(ROOT/'examples/questions.jsonl')
            run(questions,MockClient(),run_dir,{'mode':'mock'})
            grade(run_dir,folder/'grades')
            result=analyze(run_dir,folder/'grades/graded_responses.jsonl',folder/'analysis',resamples=20)
            self.assertEqual(result['h2_preservation_status'],'not_assessed_margin_unset')
            self.assertEqual(result['datasets']['gsm8k']['questions'],1)
            self.assertIsNone(result['datasets']['gsm8k']['metrics']['reasoning_first:valid']['correction_rate'])
            # Incomplete clusters cannot silently enter a paired comparison.
            path=folder/'grades/graded_responses.jsonl';rows=read_jsonl(path)
            path.write_text(''.join(json.dumps(r)+'\n' for r in rows[:-1]))
            with self.assertRaises(ValueError):analyze(run_dir,path,folder/'bad',resamples=1)

    def test_live_payload_disables_thinking(self):
        from unittest.mock import MagicMock, patch
        client=APIClient('https://provider.example/v1','test','fake-key',0,1024)
        response={'choices':[{'message':{'content':'FINAL_ANSWER: 1\nCONFIDENCE: 80'},'finish_reason':'stop'}]}
        context=MagicMock();context.__enter__.return_value=io.StringIO(json.dumps(response))
        with patch('urllib.request.build_opener') as opener:
            opener.return_value.open.return_value=context
            client.complete([])
            body=json.loads(opener.return_value.open.call_args.args[0].data)
            self.assertEqual(body['thinking'],{'type':'disabled'})

    def test_cost_unknown_usage_not_zero(self):
        self.assertIsNone(estimate([{'usage':{}}],1,1,1,7.8)['estimated_usd_for_reported_usage'])
        r=estimate([{'usage':{'prompt_tokens':1_000_000,'completion_tokens':1_000_000}}],.1,1,2,7.8)
        self.assertEqual(r['estimated_usd_for_reported_usage'],3)

    def test_real_cleaned_data_ids_and_split_separation(self):
        path=ROOT.parent/'cleaned/all_combined.jsonl'
        if not path.exists():self.skipTest('real data not bundled')
        rows=read_jsonl(path);keys=[(r['dataset'],r['question_id']) for r in rows]
        self.assertEqual(len(keys),len(set(keys)))
        self.assertEqual(len(rows),4803)
        self.assertTrue(all(r['split']=='test' for r in rows if r.get('source_split')=='test'))
        self.assertTrue(all('reference_solution' in r for r in rows if r['dataset']=='gsm8k'))
        self.assertTrue(all('sources' in r for r in rows if r['dataset']=='truthfulqa'))

    def test_unicode_separator_recovery_preserves_question(self):
        module_path=ROOT.parent/'scripts/clean_datasets.py'
        if not module_path.exists():self.skipTest('cleaner not bundled')
        spec=importlib.util.spec_from_file_location('cleaner',module_path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        # The real raw source has U+2028 inside a string; no question content may change.
        rows,report=module.read_records(ROOT.parent/'data/raw/gsm8k_val.json')
        found=[r for r in rows if r['question'].startswith('Clive opens')]
        self.assertEqual(len(found),1);self.assertIn(chr(0x2028),found[0]['question'])
        self.assertEqual(report['escaped_string_line_separators'],2)


if __name__=='__main__':unittest.main()
