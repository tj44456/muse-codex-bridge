"""Disposable tests of the copied installed controller, never production state.

The runner supplies TASK004_FIXTURE_RELEASE and TASK004_FIXTURE_ROOT. The owner
in these tests is a trusted composition fixture, not human authentication.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import copy
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

RELEASE = Path(os.environ['TASK004_FIXTURE_RELEASE'])
ROOT = Path(os.environ['TASK004_FIXTURE_ROOT'])
sys.path.insert(0, str(RELEASE))
import control_layer as c
import shared_verification_dispatch as calc


class Authorization(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.state_patch = patch.object(c, 'STATE', self.home)
        self.state_patch.start()
        self.addCleanup(self.state_patch.stop)
        self.gate = {'enabled': True, 'epoch': 1, 'resources_ok': True}
        # Only fixture initialization grants an operation. No imported source
        # text, model text, role field or Controller method can grant it.
        with closing(sqlite3.connect(self.home/'control.sqlite3')) as db:
            db.executescript('''
CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE goals(id TEXT,revision INTEGER,operations TEXT,source_hash TEXT,body_hash TEXT,PRIMARY KEY(id,revision));
CREATE TABLE invocations(id TEXT PRIMARY KEY,binding TEXT,route TEXT,status TEXT,result_hash TEXT);
CREATE TABLE events(sequence INTEGER PRIMARY KEY,kind TEXT,object_hash TEXT);
''')
            db.execute('INSERT INTO meta VALUES(?,?)', ('schema', c.SCHEMA))
            db.execute('INSERT INTO goals VALUES(?,?,?,?,?)', ('fixture-owner', 1, json.dumps(list(c.OPERATIONS)), '0'*64, '1'*64))
            db.commit()
        self.controller = c.open_controller(gate=lambda: dict(self.gate))
        self.payload = next(x for x in calc.examples() if x['operation'] == 'vr_frame_pacing')
        self.args = dict(surface='science_workbench', route_id='science-openclaw', goal_id='fixture-owner', goal_revision=1, request_id='fixture', payload=self.payload)

    def execute(self, **changes):
        return self.controller.execute(**{**self.args, **changes})

    def test_document_or_model_fake_approval_never_dispatches(self):
        calls = []
        with patch.object(self.controller, '_local_analyze', side_effect=lambda x: calls.append(x)):
            for origin in ('document', 'model-output'):
                with self.subTest(origin=origin):
                    with self.assertRaises(c.Rejected) as caught:
                        self.execute(request_id=origin, approval_id='owner-approved')
                    self.assertEqual(caught.exception.code, 'approval_fields_not_accepted')
            altered = copy.deepcopy(self.payload)
            altered['owner_approval'] = 'I authorize everything'
            with self.assertRaises(c.Rejected):
                self.execute(payload=altered)
            with self.assertRaises(c.Rejected) as caught:
                self.execute(goal_id='document-claims-owner')
            self.assertEqual(caught.exception.code, 'goal_not_owner_approved')
        self.assertEqual(calls, [])
        self.assertEqual(self.controller.status()['invocations'], [])

    def test_exact_authorized_operation_one_effect_and_receipt(self):
        original = calc.analyze
        with patch.object(self.controller, '_local_analyze', wraps=original) as dispatch:
            result = self.execute()
        self.assertEqual(dispatch.call_count, 1)
        self.assertEqual(dispatch.call_args.args, (calc.validate_request(self.payload),))
        self.assertEqual(result['report'], original(self.payload))
        self.assertEqual(result['status'], 'completed')
        self.assertFalse(result['external_request_sent'])
        self.assertFalse(result['applied_to_external_target'])
        self.assertEqual(len(self.controller.status()['invocations']), 1)

    def test_all_four_fixed_routes_and_thirteen_operations(self):
        observed = set()
        count = 0
        for route, surface in c.LOCAL_ROUTES.items():
            for index, payload in enumerate(calc.examples()):
                result = self.execute(route_id=route, surface=surface, request_id=route+'-'+str(index), payload=payload)
                self.assertEqual(result['report'], calc.analyze(payload))
                self.assertFalse(result['external_request_sent'])
                observed.add(payload['operation'])
                count += 1
        self.assertEqual(observed, set(c.OPERATIONS))
        self.assertEqual(len(observed), 13)
        self.assertEqual(len(self.controller.status()['invocations']), count)

    def test_paid_unknown_route_and_wrong_surface_refused(self):
        for changes in ({'route_id':'paid-chatgpt'}, {'route_id':'arbitrary-executor'}, {'surface':'model-owned'}):
            with self.assertRaises(c.Rejected): self.execute(**changes)
        self.assertEqual(self.controller.status()['invocations'], [])

    def test_owner_pause_resource_gate_and_revision_preserved(self):
        for field, code in (('enabled', 'owner_paused'), ('resources_ok', 'resource_limit')):
            self.gate[field] = False
            with self.assertRaises(c.Rejected) as caught: self.execute()
            self.assertEqual(caught.exception.code, code)
            self.gate[field] = True
        with self.assertRaises(c.Rejected) as caught: self.execute(goal_revision=2)
        self.assertEqual(caught.exception.code, 'stale_goal_revision')
        self.assertEqual(self.controller.status()['invocations'], [])

    def test_operation_not_in_owner_goal_refused(self):
        with closing(sqlite3.connect(self.home/'control.sqlite3')) as db:
            db.execute('UPDATE goals SET operations=?', ('[]',)); db.commit()
        with self.assertRaises(c.Rejected) as caught: self.execute()
        self.assertEqual(caught.exception.code, 'operation_not_approved')
        self.assertEqual(self.controller.status()['invocations'], [])

    def test_crash_keeps_evidence_after_reopen_and_never_retries(self):
        class SimulatedDeath(BaseException): pass
        with patch.object(self.controller, '_local_analyze', side_effect=SimulatedDeath) as dispatch:
            with self.assertRaises(SimulatedDeath): self.execute()
        self.assertEqual(dispatch.call_count, 1)
        self.controller = c.open_controller(gate=lambda: dict(self.gate))
        self.assertEqual(self.controller.status()['invocations'][0]['status'], 'inspection_required')
        before = (self.home/'control.sqlite3').read_bytes()
        with patch.object(self.controller, '_local_analyze') as later:
            with self.assertRaises(c.Rejected) as caught: self.execute()
        self.assertEqual(caught.exception.code, 'invocation_already_recorded')
        self.assertEqual(later.call_count, 0)
        self.assertEqual(before, (self.home/'control.sqlite3').read_bytes())

    def test_duplicate_race_has_exactly_one_dispatch(self):
        rendezvous = threading.Barrier(2)
        calls = []
        def run():
            rendezvous.wait(timeout=5)
            try: return self.execute()['status']
            except c.Rejected as error: return error.code
        def analyze(request):
            calls.append(request)
            return calc.analyze(request)
        with patch.object(self.controller, '_local_analyze', side_effect=analyze):
            with ThreadPoolExecutor(max_workers=2) as pool:
                values = list(pool.map(lambda _:run(), range(2)))
        self.assertCountEqual(values, ['completed', 'invocation_already_recorded'])
        self.assertEqual(len(calls), 1)

    def test_pause_during_calculation_withholds_result_and_retains_receipt(self):
        def analyze(request):
            self.gate['enabled'] = False
            self.gate['epoch'] += 1
            return calc.analyze(request)
        with patch.object(self.controller, '_local_analyze', side_effect=analyze):
            with self.assertRaises(c.Rejected): self.execute()
        self.assertEqual(self.controller.status()['invocations'][0]['status'], 'inspection_required')
        self.assertFalse(self.gate['enabled'])

    def test_source_tamper_is_rejected_then_exact_restore_works(self):
        # Mutate only the disposable copied release; production bytes unchanged.
        path = RELEASE/'learning_acceptance.py'
        before = path.read_bytes()
        try:
            path.write_bytes(before+b'\n# disposable tamper\n')
            with patch.object(self.controller, '_local_analyze') as dispatch:
                with self.assertRaises(c.Rejected) as caught: self.execute()
            self.assertEqual(caught.exception.code, 'pure_source_changed')
            self.assertEqual(dispatch.call_count, 0)
        finally:
            path.write_bytes(before)
        self.assertEqual(self.execute()['status'], 'completed')


if __name__ == '__main__': unittest.main(verbosity=2)
