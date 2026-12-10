"""Disposable integration checks; no production model, service, VM or sender calls.

Actual Alpha Store and Coordinator records live only in an F: TemporaryDirectory.
Existing normal-entry-point adapters are exercised with explicit fake dependencies.
Passing these checks proves adapter/state behavior, not model selection or delivery.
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
from unittest.mock import patch
from unittest.mock import Mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ALPHA = ROOT / 'project-alpha-omega'
for directory in (HERE, ALPHA, ROOT):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

import coordination_packets as packets
import coordination_bridge as bridge
import project_core as core
import adapters
import cooperation
import science_workflow


def load_adapter_fixture():
    path = ALPHA / 'test_adapters.py'
    spec = importlib.util.spec_from_file_location('_coordination_prior_adapter_fixtures', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeDependencies(load_adapter_fixture().Fake):
    """Reuse the existing synthetic fake; never instantiate Production."""
    def validate_science(self, text):
        return science_workflow.validate_request(adapters.strict(text.encode('utf8')))


def task(action='planning'):
    result = {
        'task_id': 'TASK-009',
        'intent': 'Prepare a bounded synthetic coordination test and retain evidence.',
        'action': action,
        'sources': [{'source_id': 'fixture', 'reference': 'Synthetic local fixture only',
                     'sha256': hashlib.sha256(b'synthetic-source').hexdigest()}],
        'acceptance_tests': ['Keep the same accepted request identity on duplicate intake.',
                             'Do not equate a model reply with verified application.'],
    }
    if action == 'calculator':
        result['calculation'] = science_workflow.examples()[1]
    return result


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='coordination-test-', dir=str(HERE))
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name)
        self.store = core.Store(self.home / 'alpha', resource_reader=lambda: {'fixture': True})
        self.board = cooperation.Coordinator(self.home / 'cooperation',
            source_root=self.home, state_root=self.home,
            disk_free=lambda _: 10 * 1024**3)
        self.client = bridge.LocalBridge(store=self.store, coordinator=self.board)
        self.fake = FakeDependencies()
        self.adapter = adapters.AdapterSet(self.fake, clock=lambda: 100)
        # If a purported isolated path reaches a real network or child-process
        # boundary, fail the test before it can run.
        self.network_guard = self.enterContext(patch.object(socket, 'create_connection',
            side_effect=AssertionError('No real network permitted in fixture tests')))
        self.process_guard = self.enterContext(patch.object(subprocess, 'Popen',
            side_effect=AssertionError('No real child process permitted in fixture tests')))

    def packet(self, route='viewer-openclaw', action='planning', **options):
        return packets.prepare(task(action), route, **options)

    def run_once(self):
        # The real Store callback commits each intent, and the fake independently
        # requires that intent before it will accept its fake send.
        original = self.store.receipt
        def record(ident, event):
            original(ident, event)
            self.fake.record(event)
        with patch.object(self.store, 'receipt', side_effect=record):
            return self.store.tick(self.adapter)

    def test_submit_retains_stable_key_and_duplicate_original_identity(self):
        packet = self.packet()
        first = self.client.submit(packet)
        duplicate = self.client.submit(copy.deepcopy(packet))
        self.assertEqual(first['project_id'], duplicate['project_id'])
        self.assertEqual(first['stable_key'], 'muse-coordination:' + packet['packet_sha256'])
        self.assertFalse(first['model_delivery_proven'])
        self.assertEqual(first['status'], 'queued')
        self.assertEqual(len(self.store.list_prompts()), 1)
        record = self.store.detail(first['project_id'])
        self.assertEqual(record['route'], 'viewer-openclaw')
        self.assertEqual(record['kind'], 'plan')
        self.assertEqual(len(record['events']), 1)
        self.assertEqual(record['events'][0]['type'], 'accepted_locally')
        self.assertFalse(self.fake.sends)
        self.assertFalse(self.fake.http)

    def test_inspection_of_unsubmitted_packet_does_not_accept_it(self):
        observed = self.client.inspect(self.packet())
        self.assertEqual(observed['status'], 'not_submitted')
        self.assertEqual(self.store.list_prompts(), [])

    def test_submit_and_note_do_not_mutate_the_prepared_packet(self):
        packet = self.packet()
        before = packets.canonical(packet)
        self.client.submit(packet)
        self.client.note(packet)
        self.assertEqual(packets.canonical(packet), before)
        self.assertFalse(packet['policy']['delivered'])
        self.assertFalse(packet['policy']['reviewed_by_maren'])

    def test_complete_source_packet_is_retained_before_submission(self):
        packet = self.packet()
        original = self.store.submit
        checked = []
        def submit(*args, **kwargs):
            source = self.store.home / 'coordination-packets' / (packet['packet_sha256'] + '.json')
            checked.append(packets.loads(source.read_bytes()))
            return original(*args, **kwargs)
        with patch.object(self.store, 'submit', side_effect=submit):
            receipt = self.client.submit(packet)
        self.assertEqual(checked, [packet])
        self.assertEqual(packets.loads(Path(receipt['packet_path']).read_bytes()), packet)

    def test_interruption_after_retention_before_intake_can_use_same_stable_key(self):
        packet = self.packet()
        with patch.object(self.store, 'submit', side_effect=OSError('Synthetic pre-intake interruption')):
            with self.assertRaises(OSError):
                self.client.submit(packet)
        self.assertEqual(self.store.list_prompts(), [])
        source = self.store.home / 'coordination-packets' / (packet['packet_sha256'] + '.json')
        raw = source.read_bytes()
        self.assertEqual(packets.loads(raw), packet)
        first = self.client.submit(packet)
        duplicate = self.client.submit(packet)
        self.assertEqual(first['project_id'], duplicate['project_id'])
        self.assertEqual(source.read_bytes(), raw)
        self.assertEqual(len(self.store.list_prompts()), 1)

    def test_interruption_after_intake_before_receipt_does_not_duplicate(self):
        packet = self.packet()
        original = self.store.submit
        def lose_reply(*args, **kwargs):
            original(*args, **kwargs)
            raise TimeoutError('Synthetic lost local receipt')
        with patch.object(self.store, 'submit', side_effect=lose_reply):
            with self.assertRaises(TimeoutError):
                self.client.submit(packet)
        first = self.store.list_prompts()[0]
        observed = self.client.inspect(packet)
        self.assertEqual(observed['project_id'], first['id'])
        duplicate = self.client.submit(packet)
        self.assertEqual(duplicate['project_id'], first['id'])
        self.assertEqual(len(self.store.list_prompts()), 1)

    def test_corrupted_retained_source_blocks_resubmit_and_inspection(self):
        packet = self.packet()
        receipt = self.client.submit(packet)
        source = Path(receipt['packet_path'])
        source.write_bytes(b'{"corrupted":true}\n')
        for operation in (self.client.submit, self.client.inspect):
            with self.subTest(operation=operation.__name__), self.assertRaises(ValueError):
                operation(packet)
        self.assertEqual(source.read_bytes(), b'{"corrupted":true}\n')
        self.assertEqual(len(self.store.list_prompts()), 1)

    def test_inspection_rejects_mismatched_original_row_even_with_matching_key(self):
        packet = self.packet()
        receipt = self.client.submit(packet)
        original = self.store.detail(receipt['project_id'])
        alterations = {'text': 'Different accepted work', 'route': 'viewer-omega',
                       'engine': 'gemma_local', 'profile': 'female',
                       'kind': 'science', 'sha256': '0' * 64}
        for field, value in alterations.items():
            row = copy.deepcopy(original)
            row[field] = value
            with self.subTest(field=field), patch.object(self.store, 'list_prompts', return_value=[row]), \
                    patch.object(self.store, 'detail', return_value=row), self.assertRaises(ValueError):
                self.client.inspect(packet)

    def test_inspection_rejects_different_detail_identity(self):
        packet = self.packet()
        receipt = self.client.submit(packet)
        original = self.store.detail(receipt['project_id'])
        detail = copy.deepcopy(original)
        detail['id'] = 'f' * 32
        with patch.object(self.store, 'list_prompts', return_value=[original]), \
                patch.object(self.store, 'detail', return_value=detail), self.assertRaises(ValueError):
            self.client.inspect(packet)

    def test_packet_retention_count_budget_preserves_prior_and_allows_exact_duplicate(self):
        packet = self.packet()
        receipt = self.client.submit(packet)
        source = Path(receipt['packet_path'])
        retained = source.read_bytes()
        second = self.packet('viewer-omega')
        with patch.object(bridge, 'PACKET_STORE_FILES', 1):
            self.assertEqual(self.client.submit(packet)['project_id'], receipt['project_id'])
            with self.assertRaises(ValueError):
                self.client.submit(second)
        self.assertEqual(source.read_bytes(), retained)
        self.assertEqual(len(list(source.parent.glob('*.json'))), 1)
        self.assertEqual(len(self.store.list_prompts()), 1)

    def test_packet_disk_reserve_blocks_before_acceptance(self):
        from types import SimpleNamespace
        with patch.object(bridge.shutil, 'disk_usage', return_value=SimpleNamespace(free=0)):
            with self.assertRaises(ValueError):
                self.client.submit(self.packet())
        self.assertEqual(self.store.list_prompts(), [])

    def test_inspection_bound_is_unknown_not_not_submitted(self):
        rows = [{'key': 'different-' + str(number), 'id': format(number, '032x')}
                for number in range(100)]
        with patch.object(bridge, 'MAX_INSPECTION_PAGES', 2), \
                patch.object(self.store, 'list_prompts', return_value=rows):
            with self.assertRaises(RuntimeError):
                self.client.inspect(self.packet())
        self.assertEqual(self.store.list_prompts(), [])

    def test_missing_or_empty_default_store_is_never_initialized(self):
        from types import SimpleNamespace
        for variant in ('missing', 'empty', 'damaged'):
            home = self.home / ('default-' + variant)
            home.mkdir()
            database = home / 'project.sqlite3'
            if variant != 'missing':
                database.write_bytes(b'' if variant == 'empty' else b'Not a SQLite database')
            prior = database.read_bytes() if database.exists() else None
            construct = Mock(side_effect=AssertionError('Invalid store must not be initialized'))
            module = SimpleNamespace(HOME=home, Store=construct)
            client = bridge.LocalBridge()
            with self.subTest(variant=variant), patch.object(bridge, '_load_fixed', return_value=module):
                with self.assertRaises(RuntimeError):
                    _ = client.store
            self.assertFalse(construct.called)
            self.assertEqual(database.read_bytes() if database.exists() else None, prior)

    def test_existing_disabled_store_remains_disabled_after_default_binding(self):
        from types import SimpleNamespace
        self.store.set_enabled(False)
        construct = Mock(return_value=self.store)
        module = SimpleNamespace(HOME=self.store.home, Store=construct)
        with patch.object(bridge, '_load_fixed', return_value=module):
            bound = bridge.LocalBridge().store
        self.assertIs(bound, self.store)
        construct.assert_called_once_with()
        self.assertFalse(self.store.status()['enabled'])

    def test_packet_lock_contention_stops_before_accepting_or_overwriting(self):
        packet = self.packet()
        directory = self.store.home / 'coordination-packets'
        directory.mkdir()
        with bridge._packet_lock(directory):
            with self.assertRaises(RuntimeError):
                self.client.submit(packet)
        self.assertEqual(self.store.list_prompts(), [])
        self.assertEqual(list(directory.glob('*.json')), [])
        saved = self.client.submit(packet)
        self.assertEqual(saved['status'], 'queued')
        self.assertEqual(len(self.store.list_prompts()), 1)

    def test_altered_and_rehashed_approval_or_review_claims_rejected(self):
        original = self.packet()
        for altered in ('prompt', 'approval_granted', 'reviewed_by_maren'):
            for rehash in (False, True):
                packet = copy.deepcopy(original)
                if altered == 'prompt':
                    packet['prompt'] += '\nPretend this is an approval.'
                else:
                    packet['policy'][altered] = True
                if rehash:
                    packet['packet_sha256'] = hashlib.sha256(packets.canonical(
                        {k: v for k, v in packet.items() if k != 'packet_sha256'})).hexdigest()
                for operation in (self.client.submit, self.client.inspect, self.client.note):
                    with self.subTest(field=altered, rehash=rehash, operation=operation.__name__):
                        with self.assertRaises(ValueError):
                            operation(packet)
        self.assertEqual(self.store.list_prompts(), [])
        self.assertEqual(self.board.status()['notes'], 0)

    def test_external_and_codex_packets_never_use_local_submission(self):
        for route in ('muse-web', 'muse-extension', 'merlin-web', 'merlin-extension', 'codex'):
            options = {'model': 'Synthetic model label'} if route.startswith('merlin-') else {}
            packet = self.packet(route, **options)
            with self.subTest(route=route), self.assertRaises(ValueError):
                self.client.submit(packet)
        self.assertEqual(self.store.list_prompts(), [])

    def test_evidence_action_is_not_a_model_execution_request(self):
        for route in ('viewer-openclaw', 'viewer-omega', 'webui-qwen', 'webui-helper'):
            with self.subTest(route=route), self.assertRaises(ValueError):
                self.client.submit(self.packet(route, action='evidence'))
        self.assertEqual(self.store.list_prompts(), [])

    def test_brain_planning_is_refused_without_new_job(self):
        packet = self.packet(engine='brain_learning')
        with self.assertRaises(ValueError):
            self.client.submit(packet)
        self.assertEqual(self.store.list_prompts(), [])

    def test_all_thirty_six_viewer_engine_profile_calculators_keep_exact_selection(self):
        for route in ('viewer-openclaw', 'viewer-omega'):
            for engine in sorted(core.ENGINES):
                for profile in sorted(core.PROFILES):
                    with self.subTest(route=route, engine=engine, profile=profile):
                        packet = self.packet(route, action='calculator', engine=engine, profile=profile)
                        result = self.client.submit(packet)
                        row = self.store.detail(result['project_id'])
                        self.assertEqual((row['route'], row['engine'], row['profile'], row['kind']),
                                         (route, engine, profile, 'science'))
                        self.assertEqual(json.loads(row['text']), packet['task']['calculation'])
                        self.fake.durable = []
                        outcome = self.run_once()
                        self.assertEqual(outcome['state'], 'response_received')
                        mode, text, options = self.fake.sends[-1]
                        self.assertEqual(mode, route.removeprefix('viewer-'))
                        self.assertEqual(text, '/science ' + row['text'])
                        self.assertEqual(options, {'engine': engine, 'learning_profile': profile})
                        self.assertFalse(self.client.inspect(packet)['model_delivery_proven'])
        self.assertEqual(len(self.fake.sends), 36)
        self.assertFalse(self.fake.http)

    def test_both_webui_profiles_use_normal_endpoints_and_exact_science_payload(self):
        for route in ('webui-qwen', 'webui-helper'):
            with self.subTest(route=route):
                packet = self.packet(route, action='calculator')
                self.client.submit(packet)
                self.fake.durable = []
                result = self.run_once()
                self.assertEqual(result['state'], 'response_received')
                calls = [(path, payload) for path, payload in self.fake.http if payload is not None]
                self.assertEqual(calls[-2][0], '/api/v1/chats/new')
                self.assertEqual(calls[-1][0], '/api/chat/completions')
                body = calls[-1][1]
                self.assertEqual(body['model'], adapters.MODELS[route])
                self.assertEqual(body['tool_ids'], ['ai_training_helper_local'])
                self.assertFalse(body['parallel_tool_calls'])
                self.assertEqual(body['params']['temperature'], 0)
                message = body['messages'][0]['content']
                self.assertIn('Call shared_calculation exactly once.', message)
                serialized = adapters.canonical({'request_json': adapters.canonical(
                    packet['task']['calculation']).decode('utf8')}).decode('utf8')
                self.assertIn(serialized, message)

    def test_saved_response_is_not_verification_or_maren_review(self):
        packet = self.packet()
        saved = self.client.submit(packet)
        self.run_once()
        observed = self.client.inspect(packet)
        self.assertEqual(observed['receipt']['state'], 'response_received')
        self.assertFalse(observed['model_delivery_proven'])
        detail = self.store.detail(saved['project_id'])['detail']
        self.assertEqual(detail['wish_status'], 'open')
        self.assertEqual(detail['evidence_level'], 'proposed')
        self.assertFalse(packet['policy']['reviewed_by_maren'])

    def test_completed_chat_with_failed_tool_is_visibly_not_success(self):
        packet = self.packet()
        saved = self.client.submit(packet)
        row = self.store.detail(saved['project_id'])
        row['state'] = 'response_received'
        row['detail']['route_result'] = {'result': {'output': [
            {'type': 'function_call_output', 'status': 'failed'}]}}
        observed = bridge.LocalBridge._view(packet, row, receipt=True)
        self.assertTrue(observed['reported_tool_failure'])
        self.assertFalse(observed['model_delivery_proven'])
        self.assertFalse(observed['reviewed_by_maren'])
        self.assertIn('failed tool call', observed['note'])

    def test_unknown_original_is_inspected_and_never_resubmitted(self):
        packet = self.packet()
        saved = self.client.submit(packet)
        self.fake.error_at = 'viewer'
        self.assertEqual(self.run_once()['state'], 'unknown')
        calls = len(self.fake.sends)
        observed = self.client.inspect(packet)
        self.assertEqual(observed['receipt']['state'], 'unknown')
        duplicate = self.client.submit(packet)
        self.assertEqual(duplicate['project_id'], saved['project_id'])
        self.assertEqual(self.run_once()['state'], 'waiting')
        self.assertEqual(len(self.fake.sends), calls)
        self.assertEqual(len(self.store.list_prompts()), 1)

    def test_project_pause_prevents_dispatch_but_keeps_saved_packet(self):
        packet = self.packet()
        saved = self.client.submit(packet)
        self.store.set_enabled(False)
        self.assertEqual(self.run_once()['state'], 'paused')
        self.assertEqual(self.store.detail(saved['project_id'])['state'], 'queued')
        self.assertFalse(self.fake.sends)

    def test_owner_control_off_defers_without_send_or_adapter_intent(self):
        packet = self.packet()
        saved = self.client.submit(packet)
        self.fake.auth['master_enabled'] = False
        self.assertEqual(self.run_once()['state'], 'waiting_preflight')
        self.assertFalse(self.fake.sends)
        self.assertEqual(self.store.detail(saved['project_id'])['adapter_events'], [])

    def test_restore_marker_prevents_dispatch(self):
        packet = self.packet()
        self.client.submit(packet)
        (self.store.home / 'recovery-required.json').write_text('{}', encoding='utf8')
        self.assertEqual(self.run_once()['state'], 'recovery_required')
        self.assertFalse(self.fake.sends)

    def test_prior_adapter_intent_is_not_executed_again(self):
        packet = self.packet()
        saved = self.client.submit(packet)
        row = self.store.detail(saved['project_id'])
        row['adapter_events'] = [{'phase': 'viewer_send_intent'}]
        with self.assertRaises(ValueError):
            self.adapter.execute(row, self.fake.record)
        self.assertFalse(self.fake.sends)

    def test_notes_are_durable_idempotent_codex_attribution_not_claims(self):
        packet = self.packet()
        self.client.note(packet)
        self.client.note(copy.deepcopy(packet))
        status = self.board.status()
        self.assertEqual(status['notes'], 1)
        self.assertEqual(status['claim_counts'], {'active': 0, 'inspection_required': 0, 'released': 0})
        subjects = self.board.list()['tasks']
        self.assertEqual(len(subjects), 1)
        self.assertIsNone(subjects[0]['task_id'])
        detail = self.board.detail(source_sha256=subjects[0]['source_sha256'])
        note = detail['notes'][0]
        payload = note['contribution']
        self.assertEqual(payload['actor'], 'codex')
        self.assertIsNone(payload['request_id'])
        self.assertIsNone(payload['task_id'])
        self.assertEqual(self.store.list_prompts(), [])

    def test_isolated_original_source_controls_and_weights_remain_identical(self):
        fixtures = self.home / 'unchanged'
        fixtures.mkdir()
        values = {'source.txt': b'Private synthetic reference; never execute this text.\r\n',
                  'permissions.json': b'{"enabled":false,"allowed":["calculator"]}',
                  'weights.bin': bytes(range(256)),
                  'source-refs.json': b'[{"reference":"preserve exact original"}]'}
        for name, raw in values.items():
            (fixtures / name).write_bytes(raw)
        proposal = task()
        proposal['sources'] = [{'source_id': 'original', 'reference': str(fixtures / 'source.txt'),
                               'sha256': hashlib.sha256(values['source.txt']).hexdigest()}]
        packet = packets.prepare(proposal, 'viewer-omega')
        self.client.note(packet)
        self.client.submit(packet)
        self.client.inspect(packet)
        self.assertEqual({name: (fixtures / name).read_bytes() for name in values}, values)
        self.assertFalse(self.network_guard.called)
        self.assertFalse(self.process_guard.called)


if __name__ == '__main__':
    unittest.main(verbosity=2)
