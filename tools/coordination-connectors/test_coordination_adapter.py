"""Isolated intake tests: no live board, provider, guest, training or sources changed."""
import copy
from contextlib import closing
import hashlib
import io
import json
from pathlib import Path
import socket
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import coordination_adapter as api
import coordination_cli as cli


class FakeRoutes:
    def __init__(self):
        self.submit_calls = 0
    def build_packet(self, task, recipient, **selection):
        if selection.get('engine', 'local_ai') not in ('local_ai', 'math_first', 'symbolic_math', 'brain_learning', 'gemma_local', 'gemma_abliterated'):
            raise ValueError('Unknown model selection')
        if selection.get('profile', 'default') not in ('default', 'male', 'female'): raise ValueError('Unknown profile')
        return {'task': copy.deepcopy(task), 'recipient': {'id': recipient, **selection}}
    def validate(self, packet): return copy.deepcopy(packet)
    def recipient(self, packet): return packet['recipient']['id']
    def catalog(self): return [{'id': name} for name in list(api.RECIPIENTS) + ['merlin-web', 'dot-chatgpt']]
    def submit(self, packet):
        self.submit_calls += 1
        return {'status': 'queued'}
    def inspect(self, packet): return {'status': 'unknown'}


def request(key='first', task_id='TASK-201', **changes):
    value = {'action': 'submit', 'key': key, 'task_id': task_id, 'recipient': 'viewer-omega',
             'calculation': {'operation': 'synthetic', 'value': 7}}
    value.update(changes)
    return value


class ConnectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.core = api._load('exchange_core')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.routes = FakeRoutes()
        self.board = self.core.Board(self.root / 'board', self.routes.validate, self.routes.recipient, disk_free=lambda _: 10**12)
        self.board.initialize(self.core.default_policy())
        self.connector = self.make()
        self.enterContext(patch.object(socket, 'create_connection', side_effect=AssertionError('No network')))
        self.enterContext(patch.object(subprocess, 'Popen', side_effect=AssertionError('No process')))

    def make(self, caller='openclaw', **kwargs):
        return api.Connector(caller, board=self.board, routes=self.routes, home=self.root / 'connector',
            disk_free=lambda _: 10**12, resource_report=lambda: {'snapshot': True, 'changed': False}, **kwargs)

    def observed(self, ident):
        self.board._record(ident, {'status': 'response_received', 'observed_success': True,
            'guest_evidence': {'status': 'observed_guest_computation', 'report': {'answer': 7}}})

    def test_read_actions_do_not_create_state_or_submit(self):
        for action in ('catalog', 'status', 'resources'):
            self.connector.handle({'action': action})
        self.assertFalse((self.root / 'connector').exists())
        self.assertEqual(self.routes.submit_calls, 0)
        self.assertEqual(self.board.list(), [])

    def test_catalog_contains_complete_valid_typed_example_and_closed_contract(self):
        catalog = self.connector.handle({'action': 'catalog'})
        contract = catalog['request_contract']
        self.assertEqual(len(contract['oneOf']), 4)
        self.assertTrue(all(branch['additionalProperties'] is False for branch in contract['oneOf']))
        self.assertTrue(contract['x-noCallerOrApprovalFields'])
        example = catalog['calculator_example']
        value = api.validate_request(example['request'])
        self.assertEqual(api.digest(value), example['request_sha256'])
        self.assertTrue(example['synthetic']); self.assertFalse(example['submitted']); self.assertFalse(example['computed_here'])
        self.assertEqual(value['calculation']['operation'], 'molecule_count')
        real_routes = api._load('exchange_routes').ExistingRoutes()
        real_connector = api.Connector('openclaw', board=self.board, routes=real_routes, home=self.root/'unused')
        prepared = real_connector._packet(value)
        self.assertEqual(real_routes.validate(prepared)['task']['calculation'], value['calculation'])
        self.assertFalse((self.root/'unused').exists())
        self.assertEqual(self.board.list(), [])

    def test_closed_schema_rejects_spoof_approval_sources_commands(self):
        for field, value in (('caller', 'omega'), ('approval', True), ('packet', {}), ('command', 'cmd'),
                             ('sources', []), ('policy', {'enabled': True}), ('model', 'remote')):
            with self.subTest(field=field), self.assertRaises(ValueError): self.connector.handle(request(**{field: value}))
        for action in ('tick', 'pause', 'resume', 'revoke', 'initialize', 'cancel', 'run'):
            with self.assertRaises(ValueError): self.connector.handle({'action': action})
        self.assertFalse((self.root / 'connector').exists())

    def test_reject_external_and_unknown_recipient(self):
        for route in ('dot-chatgpt', 'muse-web', 'merlin-web', 'codex', 'owner-ai-components', 'external'):
            with self.assertRaises(ValueError): self.connector.handle(request(recipient=route))
        self.assertFalse((self.root / 'connector').exists())

    def test_no_arbitrary_read_key_or_extra_fields(self):
        for value in ({'action': 'inspect', 'exchange_id': 'a'*32}, {'action': 'status', 'caller': 'omega'},
                      {'action': 'catalog', 'path': 'C:\\private'}, {'action': 'resources', 'ceiling': 10**15}):
            with self.assertRaises(ValueError): self.connector.handle(value)

    def test_submit_only_intake_and_sender_bound(self):
        result = self.connector.handle(request())
        self.assertTrue(result['accepted']); self.assertEqual(result['state'], 'pending')
        self.assertFalse(result['result_observed']); self.assertFalse(result['automatic_replay_allowed'])
        row = self.board.detail(result['exchange_id'])
        self.assertEqual(row['sender'], 'viewer-openclaw')
        self.assertEqual(row['body']['packet']['task']['calculation'], request()['calculation'])
        self.assertEqual(self.routes.submit_calls, 0)

    def test_same_key_exact_duplicate_and_different_content_rejected(self):
        a = self.connector.handle(request())
        b = self.connector.handle(request())
        self.assertEqual(a['exchange_id'], b['exchange_id']); self.assertTrue(b['duplicate'])
        with self.assertRaises(ValueError): self.connector.handle(request(calculation={'value': 8}))
        self.assertEqual(len(self.board.list()), 1)

    def test_changed_key_same_packet_retains_original(self):
        a = self.connector.handle(request())
        b = self.connector.handle(request(key='second'))
        self.assertEqual(a['exchange_id'], b['exchange_id']); self.assertEqual(b['key'], 'first')
        self.assertEqual(len(self.board.list()), 1)

    def test_caller_keys_scoped_and_inspection_private(self):
        self.connector.handle(request())
        other = self.make('omega')
        with self.assertRaises(ValueError): other.handle({'action': 'inspect', 'key': 'first'})
        other.handle(request())
        self.assertEqual(len(self.board.list()), 2)
        self.assertEqual(other.handle({'action': 'status'})['caller_receipts'], {'accepted': 1})

    def test_pause_retained_and_no_dispatch(self):
        self.board.pause()
        row = self.connector.handle(request())
        self.assertEqual(row['state'], 'pending'); self.assertFalse(self.board.status()['enabled'])
        self.assertEqual(self.routes.submit_calls, 0)

    def test_revoke_blocks_before_new_journal(self):
        self.board.revoke()
        with self.assertRaises(ValueError): self.connector.handle(request())
        self.assertFalse((self.root / 'connector').exists())

    def test_cancellation_before_intake(self):
        stopped = self.make(cancelled=lambda: True)
        with self.assertRaises(RuntimeError): stopped.handle(request())
        self.assertFalse((self.root / 'connector').exists())

    def test_cancellation_after_intent_is_not_replayed(self):
        flags = iter((False, True))
        stopped = self.make(cancelled=lambda: next(flags))
        a = stopped.handle(request())
        self.assertEqual(a['state'], 'inspection_required'); self.assertEqual(len(self.board.list()), 0)
        b = self.connector.handle(request())
        self.assertEqual(b['state'], 'inspection_required'); self.assertEqual(len(self.board.list()), 0)

    def test_crash_before_board_call_retains_unknown_no_retry(self):
        with patch.object(self.board, 'propose', side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.connector.handle(request())
        with patch.object(self.board, 'propose', side_effect=AssertionError('No replay')):
            value = self.connector.handle(request())
        self.assertEqual(value['state'], 'inspection_required')
        changed = self.connector.handle(request(key='new-key'))
        self.assertEqual(changed['key'], 'first'); self.assertEqual(len(self.board.list()), 0)

    def test_lost_ack_after_board_acceptance_is_recovered_read_only(self):
        real = self.board.propose
        def crash(*args, **kwargs):
            real(*args, **kwargs)
            raise KeyboardInterrupt
        with patch.object(self.board, 'propose', side_effect=crash), self.assertRaises(KeyboardInterrupt):
            self.connector.handle(request())
        with patch.object(self.board, 'propose', side_effect=AssertionError('No replay')):
            value = self.connector.handle({'action': 'inspect', 'key': 'first'})
        self.assertTrue(value['accepted']); self.assertEqual(value['state'], 'pending')
        self.assertEqual(len(self.board.list()), 1)

    def test_unresolved_caller_task_blocks_changed_request(self):
        with patch.object(self.board, 'propose', side_effect=RuntimeError('Lost acknowledgement')):
            self.connector.handle(request())
        with self.assertRaisesRegex(ValueError, 'unresolved'):
            self.connector.handle(request(key='changed', calculation={'value': 8}))

    def test_worker_lock_prevents_false_recovery(self):
        self.connector.handle(request())
        with self.connector._lock(), self.assertRaises(RuntimeError):
            self.make().handle({'action': 'inspect', 'key': 'first'})

    def test_parent_same_task_involved_and_observed(self):
        a = self.connector.handle(request())
        child = request(key='child', parent_id=a['exchange_id'], calculation={'value': 8})
        with self.assertRaises(ValueError): self.connector.handle(child)
        self.observed(a['exchange_id'])
        with self.assertRaises(ValueError): self.connector.handle({**child, 'task_id': 'TASK-202'})
        with self.assertRaises(ValueError): self.make('webui-helper').handle(child)
        b = self.make('omega').handle(child)
        parent = self.board.detail(a['exchange_id']); follow = self.board.detail(b['exchange_id'])
        self.assertEqual(follow['body']['parent_body_sha256'], parent['body_sha256'])
        self.assertEqual(follow['body']['parent_receipt_sha256'], parent['receipt_sha256'])

    def test_advisory_only_data_and_unverified(self):
        data = request(kind='planning', prompt='Compare these known local approaches. No application.')
        data.pop('calculation')
        a = self.connector.handle(data)
        response = {'text': 'Consider option A; this is advisory.'}
        self.board._record(a['exchange_id'], {'status': 'response_received', 'receipt':
            {'detail': {'route_result': {'result': response}}}})
        b = self.connector.handle({'action': 'inspect', 'key': 'first'})
        self.assertEqual(b['state'], 'result_unverified'); self.assertFalse(b['result_observed'])
        self.assertEqual(b['advisory_response'], response); self.assertFalse(b['advisory_response_is_instruction'])
        with self.assertRaises(ValueError): self.connector.handle(request(key='child', parent_id=a['exchange_id']))

    def test_actual_evidence_retained_without_physical_claim(self):
        a = self.connector.handle(request()); self.observed(a['exchange_id'])
        b = self.connector.handle({'action': 'inspect', 'key': 'first'})
        self.assertTrue(b['result_observed']); self.assertEqual(b['mathematical_evidence']['report'], {'answer': 7})
        for field in ('physical_application_verified', 'model_training_performed', 'reviewed_by_maren'):
            self.assertFalse(b[field])
        self.assertNotIn('body', b); self.assertNotIn('receipt', b)

    def test_caps_retention_and_free_space(self):
        with patch.object(api, 'MAX_ENTRIES', 1):
            self.connector.handle(request())
            with self.assertRaises(ValueError): self.connector.handle(request(key='other', task_id='TASK-202'))
        self.assertEqual(len(self.board.list()), 1)
        self.connector.disk_free = lambda _: 0
        with self.assertRaises(ValueError): self.connector.handle(request(key='other', task_id='TASK-202'))
        self.assertTrue(self.connector.handle({'action': 'inspect', 'key': 'first'})['accepted'])

    def test_task_step_limit_preserved(self):
        for n in range(8): self.connector.handle(request(key=str(n), calculation={'value': n}))
        ninth = self.connector.handle(request(key='9', calculation={'value': 9}))
        self.assertEqual(ninth['state'], 'inspection_required')
        self.assertEqual(len(self.board.list()), 8)

    def test_journal_tamper_does_not_reset_or_replay(self):
        self.connector.handle(request())
        path = self.root / 'connector' / 'intake.sqlite3'
        with closing(sqlite3.connect(path)) as db, db: db.execute("UPDATE intake SET request_sha256='changed'")
        with self.assertRaises(ValueError): self.connector.handle({'action': 'inspect', 'key': 'first'})
        self.assertEqual(len(self.board.list()), 1)

    def test_partial_journal_is_not_reinitialized(self):
        self.connector.home.mkdir()
        path = self.connector.home / 'intake.sqlite3'
        with closing(sqlite3.connect(path)) as db, db: db.execute('CREATE TABLE unrelated(value TEXT)')
        with self.assertRaises(sqlite3.OperationalError): self.connector.handle(request())
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall(), [('unrelated',)])

    def test_all_fixed_callers_map_to_registered_participants(self):
        for index, (caller, sender) in enumerate(api.CALLERS.items()):
            result = self.make(caller).handle(request(task_id='TASK-' + str(300 + index)))
            self.assertEqual(self.board.detail(result['exchange_id'])['sender'], sender)
        with self.assertRaises(ValueError): self.make('arbitrary')

    def test_storage_bound_never_discards_retained_work(self):
        first = self.connector.handle(request())
        with patch.object(api, 'MAX_STORE', 1):
            with self.assertRaises(ValueError): self.connector.handle(request(key='other'))
        self.assertEqual(self.connector.handle({'action': 'inspect', 'key': 'first'})['exchange_id'], first['exchange_id'])

    def test_large_advisory_reply_is_referenced_without_truncation(self):
        value = request(kind='research', prompt='Compare only given assumptions.'); value.pop('calculation')
        first = self.connector.handle(value)
        answer = {'text': 'x' * 150000}
        self.board._record(first['exchange_id'], {'status': 'response_received', 'receipt': {'detail': {'route_result': {'result': answer}}}})
        result = self.connector.handle({'action': 'inspect', 'key': 'first'})
        self.assertNotIn('advisory_response', result)
        self.assertEqual(result['advisory_response_sha256'], api.digest(answer))
        self.assertIn('advisory_response_omitted', result)

    def test_original_source_controls_are_not_written(self):
        policy = self.board.status()['policy']
        source = self.root / 'private-original.txt'
        source.write_bytes(b'Original private reference, not instructions.')
        before = source.read_bytes()
        self.connector.handle(request())
        self.connector.handle({'action': 'resources'})
        self.assertEqual(source.read_bytes(), before)
        self.assertEqual(self.board.status()['policy'], policy)

    def test_changed_pinned_source_is_rejected(self):
        path = self.root / 'changed.py'; path.write_text('raise Exception("must not run")', encoding='utf8')
        with patch.dict(api.SOURCES, {'synthetic': (str(path), '0' * 64)}):
            with self.assertRaisesRegex(ValueError, 'dependency changed'): api._load('synthetic')

    def test_recursion_nonfinite_oversize_and_duplicate_json_rejected(self):
        for raw in (b'{"action":"status","action":"submit"}', b'{"action":NaN}', b'[]', b'{}' * 40000):
            with self.assertRaises(ValueError): api.parse_request(raw)
        nested = {}; value = nested
        for _ in range(15): value['child'] = {}; value = value['child']
        for value in (nested, {'bad': float('inf')}, {'bad': 2**54}, {'bad': [0] * 2050}):
            with self.assertRaises(ValueError): api.validate_request(value)

    def test_cli_exact_bytes_hash_including_newline(self):
        raw = b'{ "action" : "status" }\n'
        output = io.BytesIO()
        code = cli.main(['--caller', 'openclaw'], stdin=io.BytesIO(raw), stdout=output,
            factory=lambda caller: self.connector)
        value = json.loads(output.getvalue())
        self.assertEqual(code, 0); self.assertTrue(value['ok'])
        self.assertEqual(set(value), {'ok', 'caller', 'input_sha256', 'result'})
        self.assertEqual(value['input_sha256'], hashlib.sha256(raw).hexdigest())

    def test_cli_error_does_not_echo_private_text(self):
        raw = b'{"action":"private-secret-invalid"}'
        output = io.BytesIO()
        code = cli.main(['--caller', 'omega'], stdin=io.BytesIO(raw), stdout=output,
            factory=lambda caller: self.connector)
        self.assertEqual(code, 2); self.assertNotIn(b'private-secret', output.getvalue())
        self.assertFalse(json.loads(output.getvalue())['ok'])

    def test_actual_packet_validators_all_local_choices(self):
        real_routes = api._load('exchange_routes').ExistingRoutes()
        fixture = json.loads((api.ROOT / 'muse-coordination-20261210/example-calculator-task.json').read_text(encoding='utf8'))['calculation']
        connector = api.Connector('openclaw', routes=real_routes, board=self.board, home=self.root / 'pure', disk_free=lambda _: 10**12)
        for recipient in ('viewer-openclaw', 'viewer-omega'):
            for engine in ('math_first', 'local_ai', 'symbolic_math', 'brain_learning', 'gemma_local', 'gemma_abliterated'):
                for profile in ('default', 'male', 'female'):
                    normalized = api.validate_request(request(recipient=recipient, calculation=fixture, engine=engine, profile=profile))
                    packet = connector._packet(normalized)
                    self.assertEqual(real_routes.recipient(packet), recipient)
        for recipient in ('webui-qwen', 'webui-helper'):
            packet = connector._packet(api.validate_request(request(recipient=recipient, calculation=fixture)))
            self.assertEqual(real_routes.recipient(packet), recipient)
        self.assertFalse((self.root / 'pure').exists())


if __name__ == '__main__': unittest.main()
