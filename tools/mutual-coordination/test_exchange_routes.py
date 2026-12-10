"""No provider, worker, account, live queue or original-source mutations."""
import copy
import json
from pathlib import Path
import socket
import subprocess
import unittest
from unittest.mock import Mock, patch
import exchange_routes as routes


def task(action='calculator'):
    value = json.loads((routes.ROOT / 'muse-coordination-20261210/example-calculator-task.json').read_text(encoding='utf8'))
    value['action'] = action
    if action != 'calculator':
        value.pop('calculation')
    return value


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(socket, 'create_connection', side_effect=AssertionError('No network')))
        self.enterContext(patch.object(subprocess, 'Popen', side_effect=AssertionError('No subprocess')))
        self.local, self.guest = Mock(), Mock()
        self.client = routes.ExistingRoutes(self.local, self.guest)

    def test_catalog_exact_models_and_all_viewer_choices(self):
        rows = {x['id']: x for x in self.client.catalog()}
        self.assertEqual(len(rows), 11)
        for name in ('viewer-openclaw', 'viewer-omega'):
            self.assertEqual(len(rows[name]['selections']), 18)
            for option in rows[name]['selections']:
                p = routes.build_packet(task(), name, **option)
                wrapped = self.client._target(p)[1]
                self.assertEqual(wrapped['base_packet']['recipient'], p['recipient'])
        self.assertEqual(rows['webui-qwen']['model'], 'qwen3-4b-instruct-2507')
        self.assertEqual(rows['webui-helper']['model'], 'ai-training-helper-local')

    def test_viewer_calculators_use_existing_guest_bridge_and_original_receipt(self):
        p = routes.build_packet(task(), 'viewer-omega', engine='gemma_local', profile='female')
        receipt = {'status': 'queued', 'project_id': 'a' * 32, 'stable_key': 'saved-original'}
        self.guest.submit.return_value = receipt
        self.assertIs(self.client.submit(p), receipt)
        sent = self.guest.submit.call_args.args[0]
        self.assertEqual(sent['base_packet'], p)
        self.local.submit.assert_not_called()
        self.assertFalse(sent['policy']['approval_granted'])

    def test_webui_and_viewer_planning_use_normal_local_bridge(self):
        for recipient in ('webui-qwen', 'webui-helper', 'viewer-openclaw', 'viewer-omega'):
            for action in ('planning', 'research'):
                p = routes.build_packet(task(action), recipient)
                self.client.submit(p)
                self.local.submit.assert_called_with(p)
        for recipient in ('webui-qwen', 'webui-helper'):
            p = routes.build_packet(task(), recipient)
            self.client.submit(p)
            self.local.submit.assert_called_with(p)
        self.guest.submit.assert_not_called()

    def test_all_external_recipients_stay_unconnected(self):
        for recipient in sorted(routes.EXTERNAL):
            p = routes.build_packet(task(), recipient, **({'model': 'GPT 6 Luna'} if recipient.startswith('merlin-') else {}))
            for method in (self.client.submit, self.client.inspect):
                result = method(p)
                self.assertEqual(result['status'], 'external_connection_required')
                self.assertFalse(result['submitted'])
        self.local.submit.assert_not_called(); self.guest.submit.assert_not_called()

    def test_owner_group_retains_concrete_route(self):
        p = routes.build_packet(task(), 'owner-ai-components', route='viewer-openclaw')
        self.assertEqual(self.client.recipient(p), 'viewer-openclaw')
        self.client.submit(p)
        self.guest.submit.assert_called_with(p)

    def test_forged_approval_and_unknown_packet_rejected(self):
        p = routes.build_packet(task(), 'viewer-openclaw')
        changed = copy.deepcopy(p); changed['policy']['approval_granted'] = True
        for bad in (changed, {}, None, {'schema': 'remote-execute/v1'}):
            with self.assertRaises(ValueError): self.client.submit(bad)
        self.local.submit.assert_not_called(); self.guest.submit.assert_not_called()

    def test_unknown_never_submit_and_ordinary_reply_not_verified(self):
        p = routes.build_packet(task('planning'), 'viewer-openclaw')
        for status in ('unknown', 'queued', 'response_received'):
            self.local.inspect.return_value = {'status': status, 'receipt': {'fixture': True}}
            result = self.client.inspect(p)
            self.assertEqual(result['status'], status)
            self.assertFalse(result['observed_success'])
            self.assertFalse(result['model_training_performed'])
        self.local.submit.assert_not_called()

    def test_tool_failure_and_terminal_failure_explicit(self):
        p = routes.build_packet(task(), 'viewer-openclaw')
        self.guest.inspect.return_value = {'status': 'response_received', 'reported_tool_failure': True, 'guest_execution_observed': True}
        self.assertTrue(self.client.inspect(p)['terminal_failure'])
        self.assertFalse(self.client.inspect(p)['observed_success'])
        for state in ('failed', 'blocked', 'cancelled'):
            self.guest.inspect.return_value = {'status': state}
            self.assertEqual(self.client.inspect(p)['status'], 'failed')

    def test_checked_guest_observation_keeps_evidence_and_limits(self):
        p = routes.build_packet(task(), 'viewer-openclaw')
        self.guest.inspect.return_value = {'status': 'response_received', 'guest_execution_observed': True,
                                         'guest_evidence': {'status': 'observed_guest_computation'}}
        result = self.client.inspect(p)
        self.assertTrue(result['observed_success'])
        self.assertEqual(result['guest_evidence']['status'], 'observed_guest_computation')
        self.assertFalse(result['physical_application_verified'])
        self.assertFalse(result['reviewed_by_maren'])

    def test_selection_rejected_for_evidence_and_changed_dependencies(self):
        with self.assertRaises(ValueError):
            self.client.submit(routes.build_packet(task('evidence'), 'viewer-openclaw'))
        with patch.dict(routes.SOURCES, {'coordination_packets': (routes.SOURCES['coordination_packets'][0], '0' * 64)}):
            with self.assertRaises(ValueError): self.client.catalog()

    def test_production_selection_is_inert_and_keeps_existing_finite_engine_guard(self):
        actual = routes.ExistingRoutes()
        for recipient in ('viewer-openclaw', 'viewer-omega', 'webui-qwen', 'webui-helper'):
            bridge, packet = actual._target(actual.build_packet(task(), recipient))
            self.assertIsNone(bridge._store)
            self.assertEqual(actual.recipient(packet), recipient)
        with self.assertRaises(ValueError):
            actual._target(actual.build_packet(task('planning'), 'viewer-openclaw', engine='brain_learning'))

    def test_actual_shaped_saved_webui_tool_and_adversarial_outputs(self):
        path = routes.ROOT.parent / 'maintenance/muse-coordination-20261210/Live-receipts-20261210T100536453941Z.json'
        rows = json.loads(path.read_text(encoding='utf8'))
        receipt = next(x['result'] for x in rows if x['route'] == 'webui-qwen')
        row = receipt['receipt']; request = json.loads(row['text'])
        self.assertEqual(request['origin'], 'synthetic')
        self.assertEqual(routes.verify_webui_receipt(row, request)['status'], 'observed_tool_computation')
        adapters = routes._load('coordination_packets')._load('adapters')
        for mutation in ('no_calls', 'duplicate_call', 'wrong_arguments', 'mismatched_reply', 'failed_tool', 'changed_report'):
            bad = copy.deepcopy(row)
            answer = bad['detail']['route_result']['result']; output = answer['output']
            call = next(x for x in output if x['type'] == 'function_call')
            reply = next(x for x in output if x['type'] == 'function_call_output')
            if mutation == 'no_calls': answer['output'] = []
            elif mutation == 'duplicate_call': output.append(copy.deepcopy(call))
            elif mutation == 'wrong_arguments': call['arguments'] = '{"request_json":"{}"}'
            elif mutation == 'mismatched_reply': reply['call_id'] = 'different'
            elif mutation == 'failed_tool': reply['status'] = 'failed'
            else:
                tool = json.loads(reply['output'][0]['text'])
                tool['result']['question'] = 'Changed claimed report'
                tool['result_sha256'] = adapters.digest(tool['result'])
                reply['output'][0]['text'] = json.dumps(tool)
            bad['detail']['route_result']['response_sha256'] = adapters.digest(answer)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                routes.verify_webui_receipt(bad, request)
        fixture = task(); fixture['calculation'] = request
        self.local.inspect.return_value = receipt
        observed = self.client.inspect(routes.build_packet(fixture, 'webui-qwen'))
        self.assertTrue(observed['tool_execution_observed'])
        self.assertTrue(observed['observed_success'])
        self.assertFalse(observed['physical_application_verified'])


if __name__ == '__main__':
    unittest.main()
