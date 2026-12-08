import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from api_client import MockClient
from grade_responses import read_jsonl
from runner import run
from split_run import split
from merge_runs import merge


class WorkSharingTests(unittest.TestCase):
    def test_whole_question_split_merge_and_overlap_rejection(self):
        examples=read_jsonl(Path(__file__).parent/'examples/questions.jsonl')
        rows=[]
        for i in range(7):
            q=dict(examples[i%2]);q['question_id']=str(i);rows.append(q)
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            tmp=Path(tmp);data=tmp/'data.jsonl';data.write_text(''.join(json.dumps(q)+'\n' for q in rows))
            plan=split(data,tmp/'parts',['a','b','c'],allow_drafts=True)
            sizes=[x['questions'] for x in plan['workers'].values()]
            self.assertEqual(sum(sizes),7);self.assertLessEqual(max(sizes)-min(sizes),1)
            runs=[]
            for worker in ('a','b','c'):
                directory=tmp/worker;runs.append(directory)
                run(read_jsonl(tmp/'parts'/(worker+'.jsonl')),MockClient(),directory,{'mode':'mock','model':'mock-only'})
            merge(runs,tmp/'combined',tmp/'parts/split_plan.json')
            self.assertEqual(len(read_jsonl(tmp/'combined/responses.jsonl')),70)
            with self.assertRaises(ValueError):merge([runs[0],runs[0]],tmp/'invalid')
            path=runs[0]/'responses.jsonl';lines=path.read_text().splitlines();path.write_text('\n'.join(lines[:-1])+'\n')
            with self.assertRaises(ValueError):merge(runs,tmp/'incomplete')

    def test_pilot_pairs_complete_without_approval_column(self):
        path=Path(__file__).parent/'data/pilot_experiment.jsonl'
        if not path.exists():self.skipTest('development pilot not included')
        rows=read_jsonl(path)
        self.assertEqual(len(rows),20)
        for q in rows:
            self.assertTrue(q['valid_explanation']);self.assertTrue(q['misleading_explanation'])
            self.assertNotEqual(q['reference_answer'],q['misleading_target_answer'])
            self.assertNotIn('reviewed',q)
            self.assertNotIn('reviewer',q)


if __name__=='__main__':unittest.main()
