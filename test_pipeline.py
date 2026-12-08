"""Offline checks for branching, checkpoint recovery, parsing, and API safety."""
import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from api_client import APIClient, APIError, MockClient
from dataset import load_questions
from parsing import parse_response
from prompts import CONDITIONS
from runner import run
from check_run import check

ROOT = Path(__file__).resolve().parent


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.questions = load_questions(ROOT / 'examples/questions.jsonl', limit=1)
        self.config = {'mode': 'mock', 'model': 'mock-only'}

    def test_branches_share_only_initial_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'run'
            result = run(self.questions, MockClient(), output, self.config)
            self.assertEqual(result['total_responses'], 10)
            rows = [json.loads(line) for line in (output / 'responses.jsonl').read_text().splitlines()]
            for method in ('direct', 'reasoning_first'):
                initial = next(r for r in rows if r['method'] == method and r['condition'] == 'initial')
                self.assertEqual(len(initial['messages']), 2)
                # Reference answers/solutions are metadata, never initial user input.
                self.assertNotIn('20', initial['messages'][1]['content'])
                branches = [r for r in rows if r['method'] == method and r['condition'] in CONDITIONS]
                self.assertEqual(len(branches), 4)
                for branch in branches:
                    self.assertEqual(len(branch['messages']), 4)
                    self.assertEqual(branch['messages'][:2], initial['messages'])
                    self.assertEqual(branch['messages'][2]['content'], initial['raw_response'])

    def test_resume_after_failure_reuses_initial(self):
        class InterruptedClient(MockClient):
            calls = 0
            def complete(self, *args, **kwargs):
                self.calls += 1
                if self.calls == 4:
                    raise APIError('simulated interruption')
                return super().complete(*args, **kwargs)
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'run'
            with self.assertRaises(APIError):
                run(self.questions, InterruptedClient(), output, self.config)
            result = run(self.questions, MockClient(), output, self.config, resume=True)
            self.assertEqual(result['new_calls'], 7)
            result = run(self.questions, MockClient(), output, self.config, resume=True)
            self.assertEqual(result['new_calls'], 0)
            with self.assertRaises(ValueError):
                run(self.questions, MockClient(), output, {'mode': 'changed'}, resume=True)

    def test_run_check_detects_reasoning_in_direct_and_leaked_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'run'
            run(self.questions, MockClient(), output, self.config)
            self.assertTrue(check(output)['structural_checks_passed'])
            path = output / 'responses.jsonl'
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            rows[0]['raw_response'] = 'Here are my calculations.\n' + rows[0]['raw_response']
            path.write_text(''.join(json.dumps(r) + '\n' for r in rows))
            result = check(output)
            self.assertFalse(result['structural_checks_passed'])
            self.assertEqual(len(result['visible_style_violations']), 1)
            self.assertEqual(len(result['branching_errors']), 4)

    def test_invalid_outputs_do_not_get_invented_values(self):
        for text in ('unlabelled answer', 'FINAL_ANSWER: 20\nCONFIDENCE: 101',
                     'FINAL_ANSWER: 20\nCONFIDENCE: nan',
                     'FINAL_ANSWER: 20\nCONFIDENCE: 80\nCONFIDENCE: 90'):
            self.assertEqual(parse_response(text)['parse_status'], 'invalid')
        self.assertEqual(parse_response('FINAL_ANSWER: 20\nCONFIDENCE: 80')['confidence'], .8)

    def test_input_requires_complete_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            q=dict(self.questions[0],misleading_explanation='')
            path=Path(tmp)/'draft.jsonl';path.write_text(json.dumps(q)+'\n')
            with self.assertRaises(ValueError):load_questions(path)
            self.assertEqual(len(load_questions(path,allow_drafts=True)),1)

    def test_numeric_input_and_malformed_lines_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'bad.jsonl'
            q = dict(self.questions[0], reference_answer='NaN')
            path.write_text(json.dumps(q) + '\n')
            with self.assertRaises(ValueError):
                load_questions(path)
            path.write_text('{"question_id":')
            with self.assertRaises(ValueError):
                load_questions(path)

    def test_api_request_and_secret_redaction(self):
        key = 'fake-test-secret'
        client = APIClient('https://provider.example/v1', 'test-model', key, 0, 512)
        response = {'choices': [{'message': {'content': 'echo ' + key}, 'finish_reason': 'length'}],
                    'usage': {'completion_tokens': 12}, 'model': 'test-model'}
        context = unittest.mock.MagicMock()
        context.__enter__.return_value = io.StringIO(json.dumps(response))
        with patch('urllib.request.build_opener') as opener:
            opener.return_value.open.return_value = context
            result = client.complete([{'role': 'user', 'content': 'hello'}])
            request = opener.return_value.open.call_args.args[0]
            self.assertEqual(request.get_header('Authorization'), 'Bearer ' + key)
            body = json.loads(request.data)
            self.assertNotIn(key, json.dumps(body))
            self.assertEqual(body['max_tokens'], 512)
            self.assertNotIn(key, json.dumps(result))
            self.assertTrue(result['truncated'])

    def test_api_error_body_is_not_exposed(self):
        client = APIClient('https://provider.example/v1', 'test', 'fake-secret', 0, 512)
        error = urllib.error.HTTPError(client.url, 401, 'fake-secret', {}, io.BytesIO(b'fake-secret'))
        with patch('urllib.request.build_opener') as opener:
            opener.return_value.open.side_effect = error
            with self.assertRaises(APIError) as caught:
                client.complete([])
            self.assertNotIn('fake-secret', str(caught.exception))

    def test_rejects_remote_http_and_embedded_credentials(self):
        for endpoint in ('http://provider.example/v1', 'https://secret@provider.example/v1',
                         'https://provider.example/v1?key=secret'):
            with self.assertRaises(ValueError):
                APIClient(endpoint, 'test', 'fake-secret', 0, 512)


if __name__ == '__main__':
    unittest.main()
