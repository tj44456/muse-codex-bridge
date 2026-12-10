"""Read-only receipt regression tests. Network inspection is always mocked.

Uses the retained local synthetic fixture; never emits private row context.
"""
import copy
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('coordination_receipt_verifier', HERE / 'verify_live_receipts.py')
v = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(v)


class ReceiptChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        items = v.read(sorted(HERE.glob('Live-receipts-*.json'))[-1])
        cls.item = next(x for x in items if x['route'] == 'webui-qwen')
        cls.packet, cls.row, cls.request = v.bind('webui-qwen', cls.item)
        cls.observed = cls.row['detail']['route_result']
        reply = next(x for x in cls.observed['result']['output'] if x['type'] == 'function_call_output')
        cls.report = json.loads(reply['output'][0]['text'])['result']

    def reject_report_change(self, path, value):
        changed = copy.deepcopy(self.report)
        node = changed
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = value
        with self.assertRaises(v.CheckFailed):
            v.verify_report(changed, self.request)

    def test_original_known_answer(self):
        actual = v.verify_report(self.report, self.request)
        self.assertEqual(actual['motion_pixels_per_second'], {'numerator': 120, 'denominator': 1})
        self.assertFalse(actual['solution_applied'])

    def test_changed_input_hash(self):
        self.reject_report_change(('input_sha256',), '0' * 64)

    def test_applied_claim(self):
        self.reject_report_change(('results', 'applied'), True)

    def test_failed_stationary_control(self):
        self.reject_report_change(('results', 'result', 'control', 'stationary_position'), False)

    def test_wrong_exact_answer(self):
        self.reject_report_change(('results', 'result', 'candidates', 0, 'exact_pixels_per_second', 'numerator'), 121)

    def test_wrong_borderline_threshold(self):
        self.reject_report_change(('results', 'result', 'candidates', 2, 'threshold_met_exactly'), True)

    def test_physical_outcome_claim(self):
        self.reject_report_change(('physical_outcome_established',), True)

    def test_missing_sources(self):
        self.reject_report_change(('results', 'source_refs'), [])

    def test_changed_saved_project_text(self):
        changed = copy.deepcopy(self.item)
        changed['result']['receipt']['text'] = '{}'
        with self.assertRaises(v.CheckFailed):
            v.bind('webui-qwen', changed)

    def reject_output(self, output):
        observed = copy.deepcopy(self.observed)
        observed['result']['output'] = output
        observed['response_sha256'] = v.adapters.digest(observed['result'])
        with patch.object(v.adapters.AdapterSet, 'inspect', return_value=observed), self.assertRaises(v.CheckFailed):
            v.verify_webui(self.row, self.request)

    def test_prose_alone_is_not_tool_evidence(self):
        self.reject_output([])

    def test_duplicate_calls_refused(self):
        output = copy.deepcopy(self.observed['result']['output'])
        self.reject_output(output + [output[0]])

    def test_incomplete_reply_is_unverified(self):
        with patch.object(v.adapters.AdapterSet, 'inspect', return_value={'state': 'unknown', 'result': {}}):
            self.assertEqual(v.verify_webui(self.row, self.request)['status'], 'unverified')

    def test_no_completion_intent_makes_no_inspection_call(self):
        row = copy.deepcopy(self.row)
        row['adapter_events'] = []
        with patch.object(v.adapters.AdapterSet, 'inspect') as inspection:
            self.assertEqual(v.verify_webui(row, self.request)['status'], 'unverified')
            inspection.assert_not_called()

    def test_new_helper_fixture_is_distinct_and_bound(self):
        files = sorted(HERE.glob('Helper-distinct-receipt-*.json'))
        if not files:
            self.skipTest('No distinct Helper receipt yet')
        item = {'route': 'webui-helper', 'result': v.read(files[-1])}
        _, _, request = v.bind('webui-helper', item, distinct_helper=True)
        self.assertNotEqual(v.science.digest(request), v.science.digest(self.request))
        data = request['request']['data']
        self.assertEqual(data['threshold_pixels_per_second'], 150)
        motion = next(x for x in data['candidates'] if x['id'] == 'motion')
        self.assertEqual(motion['pixels_per_frame'] * motion['frames_per_second'], 150)


if __name__ == '__main__':
    unittest.main(verbosity=2)
