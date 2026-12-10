"""Disposable queue and receipt checks; no production services or model calls.

The real Alpha Store runs only under a temporary F: directory. Existing normal
adapters use fake dependencies. Receipt fixtures are declared synthetic data.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ALPHA = ROOT / 'project-alpha-omega'
for folder in (ROOT, ALPHA, HERE):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import isolated_packets as packets
import isolated_bridge as bridge
import project_core as core
import adapters
import science_workflow as science


def _adapter_fixture():
    path = ALPHA / 'test_adapters.py'
    spec = importlib.util.spec_from_file_location('_isolated_existing_adapter_fixture', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeDependencies(_adapter_fixture().Fake):
    def validate_science(self, text):
        return science.validate_request(adapters.strict(text.encode('utf8'), 65536))


def task():
    return {
        'task_id': 'TASK-010',
        'intent': 'Retain one bounded synthetic calculator request and inspect its evidence.',
        'action': 'calculator',
        'sources': [{'source_id': 'synthetic-fixture', 'reference': 'Synthetic local test only.',
                     'sha256': hashlib.sha256(b'synthetic fixture').hexdigest()}],
        'acceptance_tests': ['Bind the exact retained request to its recorded guest result.',
                             'Preserve unknown work without replay.'],
        'calculation': science.examples()[0],
    }


def guest_fixture(mode='openclaw', request=None, engine='local_ai', profile='default', row_id='a' * 32):
    request = science.validate_request(request or task()['calculation'])
    protocol = science.protocol_for(request)
    report = science.analyze(request)
    ident = science.digest({'agent': mode, 'request': request, 'protocol': protocol})[:32]
    saved = {'ok': True, 'caller': mode, 'status': 'scientific_report', 'id': ident,
             'input_sha256': science.digest(request), 'protocol_sha256': science.digest(protocol),
             'result': report, 'result_sha256': science.digest(report),
             'execution_environment': 'ubuntu-wsl2', 'automatic_replay_allowed': False}
    answer = {
        'mode': mode, 'status': 'scientific_report', 'session_id': 'avatar-' + mode + '-' + 'b' * 32,
        'request_id': 'c' * 32, 'science_receipt': ident, 'created': 101.0,
        'engine': 'scientific_workflow', 'requested_engine': engine, 'learning_profile': profile,
        'executed': True, 'uncertain': False, 'language_model_used': False,
        'calculation_verified': False, 'scientific_report': True,
        'source': {'id': 'science-workflow-reference', 'execution_environment': 'ubuntu-wsl2'},
        'physical_outcome_established': False, 'external_change_applied': False,
        'receipts': [{key: saved[key] for key in ('id', 'input_sha256', 'protocol_sha256', 'result_sha256')}],
    }
    row = {'id': row_id, 'state': 'response_received', 'kind': 'science', 'route': 'viewer-' + mode,
           'engine': engine, 'profile': profile, 'text': packets.canonical(request).decode('utf8'),
           'detail': {'route_result': {'state': 'response_received', 'result': answer}}}
    base = {'job_id': row_id, 'route': row['route'], 'automatic_replay_allowed': False}
    row['adapter_events'] = [
        dict(base, phase='admission', at=99.0, input_sha256=science.digest(request)),
        dict(base, phase='viewer_send_intent', at=100.0, mode=mode, engine=engine, profile=profile,
             prompt_sha256=hashlib.sha256(('/science ' + row['text']).encode('utf8')).hexdigest()),
        dict(base, phase='viewer_response_observed', at=102.0, answer=copy.deepcopy(answer)),
    ]
    return row, saved, request


def update_answer(row, **changes):
    row['detail']['route_result']['result'].update(changes)
    for event in row['adapter_events']:
        if event['phase'] == 'viewer_response_observed':
            event['answer'] = copy.deepcopy(row['detail']['route_result']['result'])


def rehash_report(row, saved):
    saved['result_sha256'] = science.digest(saved['result'])
    metadata = copy.deepcopy(row['detail']['route_result']['result']['receipts'])
    metadata[0]['result_sha256'] = saved['result_sha256']
    update_answer(row, receipts=metadata)


class NoExternalEffects(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(socket, 'create_connection',
            side_effect=AssertionError('Fixture attempted real network')))
        self.enterContext(patch.object(subprocess, 'Popen',
            side_effect=AssertionError('Fixture attempted a real child process')))


class IsolatedBridgeTests(NoExternalEffects):
    def setUp(self):
        super().setUp()
        self.temporary = tempfile.TemporaryDirectory(prefix='isolated-bridge-test-', dir=str(HERE))
        self.addCleanup(self.temporary.cleanup)
        self.store = core.Store(Path(self.temporary.name) / 'alpha', resource_reader=lambda: {'fixture': True})
        self.client = bridge.IsolatedBridge(store=self.store)
        self.fake = FakeDependencies()
        self.adapter = adapters.AdapterSet(self.fake, clock=lambda: 100)

    def packet(self, route='viewer-openclaw', **options):
        return packets.prepare(task(), 'owner-ai-components', route=route, **options)

    def run_once(self):
        original = self.store.receipt
        def record(ident, event):
            original(ident, event)
            self.fake.record(event)
        with patch.object(self.store, 'receipt', side_effect=record):
            return self.store.tick(self.adapter)

    def test_duplicate_submission_keeps_one_original_receipt_and_outer_source(self):
        packet = self.packet()
        first = self.client.submit(packet)
        second = self.client.submit(copy.deepcopy(packet))
        self.assertEqual(first['project_id'], second['project_id'])
        self.assertEqual(first['stable_key'], 'isolated-coordination:' + packet['packet_sha256'])
        self.assertEqual(len(self.store.list_prompts()), 1)
        self.assertEqual(packets.loads(Path(first['packet_path']).read_bytes()), packet)
        row = self.store.detail(first['project_id'])
        self.assertEqual(json.loads(row['text']), packet['base_packet']['task']['calculation'])
        self.assertEqual(row['kind'], 'science')
        self.assertFalse(first['guest_execution_observed'])
        self.assertFalse(self.fake.sends)

    def test_full_outer_packet_is_retained_before_accepting_job(self):
        packet = self.packet()
        original = self.store.submit
        records = []
        def submit(*args, **kwargs):
            source = self.store.home / 'coordination-packets' / (packet['packet_sha256'] + '.json')
            records.append(packets.loads(source.read_bytes()))
            return original(*args, **kwargs)
        with patch.object(self.store, 'submit', side_effect=submit):
            self.client.submit(packet)
        self.assertEqual(records, [packet])

    def test_lost_local_receipt_uses_same_identity_without_new_intake(self):
        packet = self.packet()
        original = self.store.submit
        def lose_reply(*args, **kwargs):
            original(*args, **kwargs)
            raise TimeoutError('Synthetic receipt interruption')
        with patch.object(self.store, 'submit', side_effect=lose_reply), self.assertRaises(TimeoutError):
            self.client.submit(packet)
        expected = self.store.list_prompts()[0]['id']
        self.assertEqual(self.client.inspect(packet)['project_id'], expected)
        self.assertEqual(self.client.submit(packet)['project_id'], expected)
        self.assertEqual(len(self.store.list_prompts()), 1)
        self.assertFalse(self.fake.sends)

    def test_unknown_adapter_call_stays_unknown_and_is_never_replayed(self):
        packet = self.packet()
        self.client.submit(packet)
        self.fake.error_at = 'viewer'
        self.assertEqual(self.run_once()['state'], 'unknown')
        observed = self.client.inspect(packet)
        self.assertEqual(observed['status'], 'unknown')
        self.assertFalse(observed['guest_execution_observed'])
        self.client.submit(packet)
        self.run_once()
        self.assertEqual(len(self.fake.sends), 1)
        self.assertEqual(len(self.store.list_prompts()), 1)

    def test_dot_preparation_never_touches_local_queue_or_provider(self):
        packet = packets.prepare(task(), 'dot-chatgpt')
        with self.assertRaises(ValueError):
            self.client.submit(packet)
        self.assertEqual(self.client.inspect(packet)['status'], 'prepared_only')
        self.assertEqual(self.store.list_prompts(), [])
        self.assertFalse(self.fake.sends)
        self.assertFalse(self.fake.http)

    def test_external_and_webui_selections_are_preparation_only_here(self):
        for route in ('merlin-web', 'merlin-extension', 'webui-qwen', 'webui-helper'):
            kwargs = {'model': 'Synthetic fixture model'} if route.startswith('merlin-') else {}
            packet = self.packet(route, **kwargs)
            with self.subTest(route=route):
                with self.assertRaises(ValueError):
                    self.client.submit(packet)
                self.assertEqual(self.client.inspect(packet)['status'], 'prepared_only')
        self.assertFalse(self.store.list_prompts())

    def test_existing_master_training_and_automation_gates_remain_effective(self):
        packet = self.packet()
        self.client.submit(packet)
        for field in ('master_enabled', 'training_enabled', 'automation_enabled'):
            original = copy.deepcopy(self.fake.auth)
            self.fake.auth[field] = False
            with self.subTest(field=field):
                result = self.run_once()
                self.assertEqual(result['state'], 'waiting_preflight')
                self.assertFalse(self.fake.sends)
                self.assertFalse(self.fake.auth[field])
                self.assertFalse(self.fake.durable)
            self.fake.auth = original

    def test_user_pause_and_unknown_existing_work_are_preserved(self):
        self.store.set_enabled(False)
        packet = self.packet()
        self.client.submit(packet)
        self.assertFalse(self.store.status()['enabled'])
        self.assertEqual(self.run_once()['state'], 'paused')
        self.assertFalse(self.fake.sends)
        self.assertFalse(self.store.status()['enabled'])

    def test_corrupt_outer_source_blocks_submit_and_inspect_without_overwrite(self):
        packet = self.packet()
        first = self.client.submit(packet)
        path = Path(first['packet_path'])
        damaged = b'{"changed":true}\n'
        path.write_bytes(damaged)
        for method in (self.client.submit, self.client.inspect):
            with self.subTest(method=method.__name__), self.assertRaises(ValueError):
                method(packet)
        self.assertEqual(path.read_bytes(), damaged)
        self.assertEqual(len(self.store.list_prompts()), 1)

    def test_retention_lock_and_capacity_fail_before_accepting_new_work(self):
        packet = self.packet()
        directory = self.store.home / 'coordination-packets'
        directory.mkdir()
        with bridge.legacy._packet_lock(directory), self.assertRaises(RuntimeError):
            self.client.submit(packet)
        (directory / 'existing.json').write_text('{}', encoding='utf8')
        with patch.object(bridge.legacy, 'PACKET_STORE_FILES', 1), self.assertRaises(ValueError):
            self.client.submit(packet)
        self.assertFalse(self.store.list_prompts())

    def test_disk_reserve_and_existing_uncertain_work_block_dispatch(self):
        packet = self.packet()
        with patch.object(bridge.legacy.shutil, 'disk_usage', return_value=Mock(free=0)), self.assertRaises(ValueError):
            self.client.submit(packet)
        self.assertFalse(self.store.list_prompts())
        self.client.submit(packet)
        self.fake.records = [{'uncertain': True}]
        self.assertEqual(self.run_once()['state'], 'waiting_preflight')
        self.assertFalse(self.fake.sends)
        self.assertEqual(self.fake.records, [{'uncertain': True}])

    def test_ordinary_reply_does_not_become_guest_evidence(self):
        packet = self.packet()
        self.client.submit(packet)
        self.assertEqual(self.run_once()['state'], 'response_received')
        reader = Mock(side_effect=AssertionError('Unverified reply must not load a result'))
        result = self.client.inspect(packet, result_reader=reader)
        self.assertFalse(result['guest_execution_observed'])
        self.assertEqual(result['guest_evidence']['status'], 'unverified')
        reader.assert_not_called()

    def test_both_normal_viewer_routes_preserve_engine_profile_and_produce_checked_receipts(self):
        for route, engine, profile in (('viewer-openclaw', 'local_ai', 'male'),
                                       ('viewer-omega', 'gemma_local', 'female')):
            packet = self.packet(route, engine=engine, profile=profile)
            accepted = self.client.submit(packet)
            fixture, saved, _ = guest_fixture(route.removeprefix('viewer-'),
                packet['base_packet']['task']['calculation'], engine, profile, accepted['project_id'])
            answer = fixture['detail']['route_result']['result']
            def send(mode, text, **options):
                self.assertEqual(self.fake.durable[-1]['phase'], 'viewer_send_intent')
                self.fake.sends.append((mode, text, options))
                return copy.deepcopy(answer)
            self.fake.durable = []
            with patch.object(self.fake, 'send', side_effect=send):
                self.assertEqual(self.run_once()['state'], 'response_received')
            reader = Mock(return_value=saved)
            observed = self.client.inspect(packet, result_reader=reader)
            self.assertTrue(observed['guest_execution_observed'])
            self.assertFalse(observed['model_training_performed'])
            self.assertFalse(observed['physical_application_verified'])
            self.assertEqual(self.fake.sends[-1][2], {'engine': engine, 'learning_profile': profile})
            reader.assert_called_once_with(route.removeprefix('viewer-'), saved['id'])

    def test_all_thirty_six_viewer_choices_keep_existing_normal_adapter_selection(self):
        for route in ('viewer-openclaw', 'viewer-omega'):
            for engine in sorted(core.ENGINES):
                for profile in sorted(core.PROFILES):
                    with self.subTest(route=route, engine=engine, profile=profile):
                        packet = self.packet(route, engine=engine, profile=profile)
                        accepted = self.client.submit(packet)
                        row = self.store.detail(accepted['project_id'])
                        self.fake.durable = []
                        self.assertEqual(self.run_once()['state'], 'response_received')
                        mode, prompt, options = self.fake.sends[-1]
                        self.assertEqual(mode, route.removeprefix('viewer-'))
                        self.assertEqual(prompt, '/science ' + row['text'])
                        self.assertEqual(options, {'engine': engine, 'learning_profile': profile})
        self.assertEqual(len(self.fake.sends), 36)
        self.assertFalse(self.fake.http)


class GuestReceiptTests(NoExternalEffects):
    def setUp(self):
        super().setUp()
        self.row, self.saved, self.request = guest_fixture()

    def verify(self):
        return bridge.verify_guest_receipt(self.row, self.request, lambda *_: self.saved)

    def test_known_answer_receipt_is_scoped_to_observed_guest_computation(self):
        result = self.verify()
        self.assertEqual(result['status'], 'observed_guest_computation')
        self.assertFalse(result['independent_mathematics_checked_here'])
        self.assertFalse(result['physical_application_verified'])
        self.assertFalse(result['language_model_used'])
        self.assertFalse(result['reviewed_by_maren'])

    def test_wrong_guest_environment_is_rejected(self):
        self.saved['execution_environment'] = 'windows-local-calculation'
        with self.assertRaises(ValueError): self.verify()

    def test_wrong_request_is_rejected(self):
        self.request['question'] += ' Another request.'
        with self.assertRaises(ValueError): self.verify()

    def test_wrong_caller_is_rejected(self):
        self.saved['caller'] = 'omega'
        with self.assertRaises(ValueError): self.verify()

    def test_edited_unhashed_report_is_rejected(self):
        self.saved['result']['results']['untrusted'] = 'changed'
        with self.assertRaises(ValueError): self.verify()

    def test_rehashed_wrong_numeric_result_is_rejected(self):
        self.saved['result']['results'] = {'fabricated_numeric_result': 123456}
        rehash_report(self.row, self.saved)
        with self.assertRaises(ValueError): self.verify()

    def test_forged_consistent_but_nonderived_science_identity_is_rejected(self):
        ident = 'e' * 32
        self.saved['id'] = ident
        metadata = copy.deepcopy(self.row['detail']['route_result']['result']['receipts'])
        metadata[0]['id'] = ident
        update_answer(self.row, science_receipt=ident, receipts=metadata)
        with self.assertRaises(ValueError): self.verify()

    def test_changed_accepted_text_with_rehashed_intent_is_rejected(self):
        self.row['text'] = '{}'
        self.row['adapter_events'][1]['prompt_sha256'] = hashlib.sha256(b'/science {}').hexdigest()
        with self.assertRaises(ValueError): self.verify()

    def test_engine_mismatch_in_dispatch_intent_is_rejected(self):
        self.row['adapter_events'][1]['engine'] = 'gemma_local'
        with self.assertRaises(ValueError): self.verify()

    def test_unknown_route_and_plan_job_are_rejected(self):
        self.row['kind'] = 'plan'
        with self.assertRaises(ValueError): self.verify()

    def test_infinite_observation_time_is_rejected(self):
        update_answer(self.row, created=float('inf'))
        with self.assertRaises(ValueError): self.verify()

    def test_duplicate_intent_is_rejected(self):
        self.row['adapter_events'].append(copy.deepcopy(self.row['adapter_events'][1]))
        with self.assertRaises(ValueError): self.verify()

    def test_wrong_event_identity_is_rejected(self):
        self.row['adapter_events'][1]['job_id'] = 'd' * 32
        with self.assertRaises(ValueError): self.verify()

    def test_observed_answer_mismatch_is_rejected(self):
        self.row['adapter_events'][2]['answer']['science_receipt'] = 'f' * 32
        with self.assertRaises(ValueError): self.verify()

    def test_unconfirmed_answer_is_not_guest_success(self):
        for patch_values in ({'uncertain': True}, {'executed': False},
                             {'language_model_used': True}, {'engine': 'local_ai'},
                             {'status': 'completed'}, {'learning_profile': 'female'}):
            row, saved, request = guest_fixture()
            update_answer(row, **patch_values)
            with self.subTest(changes=patch_values), self.assertRaises(ValueError):
                bridge.verify_guest_receipt(row, request, lambda *_: saved)

    def test_application_and_physical_claims_are_rejected_even_if_rehashed(self):
        for field in ('physical_outcome_established', 'external_change_applied',
                      'general_scientific_discovery', 'input_provenance_verified'):
            row, saved, request = guest_fixture()
            saved['result'][field] = True
            rehash_report(row, saved)
            with self.subTest(field=field), self.assertRaises(ValueError):
                bridge.verify_guest_receipt(row, request, lambda *_: saved)

    def test_missing_and_extra_saved_receipt_fields_are_rejected(self):
        for action in ('missing', 'extra'):
            row, saved, request = guest_fixture()
            if action == 'missing': saved.pop('result_sha256')
            else: saved['approved'] = True
            with self.subTest(action=action), self.assertRaises(ValueError):
                bridge.verify_guest_receipt(row, request, lambda *_: saved)

    def test_stale_answer_is_rejected(self):
        update_answer(self.row, created=99)
        with self.assertRaises(ValueError): self.verify()

    def test_nested_shared_verification_result_is_bound_and_rehashed_forgery_is_rejected(self):
        inner = next(row for row in science.shared_core().examples() if row['operation'] == 'precision_evidence')
        request = {'operation': 'shared_verification', 'question': 'Synthetic receipt test only.',
                   'origin': 'synthetic', 'request': inner}
        row, saved, request = guest_fixture(request=request)
        result = bridge.verify_guest_receipt(row, request, lambda *_: saved)
        self.assertEqual(result['report']['report_kind'], 'shared_verification')
        self.assertEqual(result['report']['results']['operation'], 'precision_evidence')
        saved['result']['results']['applied'] = True
        rehash_report(row, saved)
        with self.assertRaises(ValueError):
            bridge.verify_guest_receipt(row, request, lambda *_: saved)


if __name__ == '__main__':
    unittest.main()
