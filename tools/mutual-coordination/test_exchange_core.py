import copy
from pathlib import Path
import sqlite3
import tempfile
import unittest

from exchange_core import Board, default_policy, digest


def packet(task='TASK-101', recipient='viewer-openclaw', number=1):
    return {'task': {'task_id': task, 'number': number, 'action': 'calculator'}, 'recipient': {'id': recipient},
            'policy': {'approval_granted': False}}


def validate(value):
    if set(value) != {'task', 'recipient', 'policy'} or value['policy'] != {'approval_granted': False}:
        raise ValueError('Packet is data, not authority')
    return copy.deepcopy(value)


class Adapter:
    def __init__(self, answer=None):
        self.sent, self.inspected = [], []
        self.answer = answer or {'status': 'queued'}
        self.inspection = {'status': 'queued'}
        self.crash = False

    def submit(self, value):
        self.sent.append(value)
        if self.crash: raise SystemExit('simulated interruption after acceptance')
        return copy.deepcopy(self.answer)

    def inspect(self, value):
        self.inspected.append(value)
        return copy.deepcopy(self.inspection)


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='mutual-exchange-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / 'board'
        self.now = [200000.0]
        self.free = [10**12]
        self.board = Board(self.home, validate, clock=lambda: self.now[0], disk_free=lambda _: self.free[0])
        self.policy = default_policy()
        self.board.initialize(self.policy)

    def add(self, task='TASK-101', key='first', recipient='viewer-openclaw', number=1, parent=None, sender='ty'):
        return self.board.propose(task,key,sender,packet(task,recipient,number),parent)

    def test_constructor_is_inert_and_init_does_not_reset_pause(self):
        absent = Path(self.temp.name) / 'other'
        Board(absent, validate)
        self.assertFalse(absent.exists())
        self.board.pause()
        self.board.initialize(self.policy)
        self.assertFalse(self.board.status()['enabled'])

    def test_policy_is_separate_from_untrusted_packet(self):
        value = packet(); value['policy']['approval_granted'] = True
        with self.assertRaises(ValueError): self.board.propose('TASK-101','first','ty',value)
        self.assertEqual(self.board.status()['counts'], {})

    def test_duplicate_returns_original_and_changed_key_content_rejected(self):
        a, b = self.add(), self.add()
        self.assertEqual(a['id'], b['id']); self.assertTrue(b['duplicate'])
        with self.assertRaises(ValueError): self.add(number=2)

    def test_new_key_and_sender_cannot_replay_same_content(self):
        original = self.add()
        self.board.tick(Adapter({'status':'unknown'}))
        duplicate = self.add(key='renamed', sender='dot-chatgpt')
        self.assertEqual(original['id'], duplicate['id'])
        self.assertTrue(duplicate['duplicate_content'])
        self.assertEqual(duplicate['state'], 'inspection_required')

    def test_task_mismatch_is_rejected(self):
        with self.assertRaises(ValueError): self.board.propose('TASK-999','first','ty',packet())

    def test_two_routine_jobs_need_no_additional_approval(self):
        self.add(); self.add(task='TASK-102')
        adapter = Adapter()
        self.board.tick(adapter); self.board.tick(adapter)
        self.assertEqual(len(adapter.sent),2)

    def test_pause_blocks_dispatch_but_retains_intake(self):
        self.board.pause(); row = self.add(); adapter=Adapter()
        self.assertEqual(self.board.tick(adapter)['status'],'paused')
        self.assertEqual(self.board.detail(row['id'])['state'],'pending')
        self.assertFalse(adapter.sent)
        self.board.resume(); self.board.tick(adapter)
        self.assertEqual(len(adapter.sent),1)

    def test_revoke_cannot_resume_or_accept_new_work(self):
        self.add(); self.board.revoke()
        with self.assertRaises(ValueError): self.board.resume()
        with self.assertRaises(ValueError): self.add(task='TASK-102')
        self.assertTrue(self.add()['duplicate'])

    def test_crash_after_intent_never_replays(self):
        row=self.add(); adapter=Adapter(); adapter.crash=True
        with self.assertRaises(SystemExit): self.board.tick(adapter)
        self.assertEqual(self.board.detail(row['id'])['state'],'dispatching')
        resumed=Board(self.home,validate,clock=lambda:self.now[0],disk_free=lambda _:10**12)
        self.assertEqual(resumed.tick(adapter)['status'],'no_eligible_work')
        self.assertEqual(resumed.detail(row['id'])['state'],'inspection_required')
        resumed.inspect(adapter)
        self.assertEqual(len(adapter.sent),1)

    def test_crash_before_adapter_without_receipt_is_inspection_only(self):
        row=self.add()
        with self.board._db() as db:
            db.execute("UPDATE exchanges SET state='dispatching' WHERE id=?",(row['id'],))
        adapter=Adapter(); adapter.inspection={'status':'not_submitted'}
        self.board.inspect(adapter); self.board.tick(adapter)
        self.assertEqual(self.board.detail(row['id'])['state'],'inspection_required')
        self.assertFalse(adapter.sent)

    def test_worker_lock_prevents_false_recovery_of_active_intent(self):
        self.add(); adapter=Adapter()
        with self.board._worker_lock():
            with self.assertRaises(RuntimeError): self.board.tick(adapter)
            with self.assertRaises(RuntimeError): self.board.inspect(adapter)
        self.assertFalse(adapter.sent)

    def test_child_waits_for_actual_success_not_plain_reply(self):
        parent=self.add()
        with self.assertRaises(ValueError):
            self.add(key='reply',recipient='viewer-omega',number=2,parent=parent['id'])
        adapter=Adapter({'status':'response_received','observed_response':True})
        self.board.tick(adapter)
        with self.assertRaises(ValueError):
            self.add(key='reply',recipient='viewer-omega',number=2,parent=parent['id'])
        self.assertEqual(self.board.tick(adapter)['status'],'no_eligible_work')
        adapter.inspection={'status':'response_received','observed_success':True,'guest_execution_observed':True}
        self.board.inspect(adapter)
        child=self.add(key='reply',recipient='viewer-omega',number=2,parent=parent['id'],sender='viewer-openclaw')
        self.board.tick(adapter)
        self.assertEqual(len(adapter.sent),2)
        self.assertEqual(self.board.detail(child['id'])['body']['parent_body_sha256'],parent['body_sha256'])

    def test_parent_cannot_cross_task(self):
        parent=self.add()
        with self.assertRaises(ValueError): self.add(task='TASK-102',parent=parent['id'])

    def test_maximum_eight_steps_and_total_branches(self):
        previous=None
        adapter=Adapter({'status':'response_received','observed_success':True})
        for n in range(8):
            previous=self.add(key='step'+str(n),number=n,parent=previous['id'] if previous else None)
            self.board.tick(adapter)
        with self.assertRaises(ValueError): self.add(key='ninth',number=9,parent=previous['id'])
        with self.assertRaises(ValueError): self.add(key='newroot',number=10)

    def test_pending_cap(self):
        for n in range(64): self.add(task='TASK-'+str(100+n))
        with self.assertRaises(ValueError): self.add(task='TASK-999')
        self.assertEqual(sum(self.board.status()['counts'].values()),64)

    def test_rolling_daily_budget_and_recovery(self):
        adapter=Adapter({'status':'response_received','observed_success':True})
        for n in range(25): self.add(task='TASK-'+str(100+n))
        for _ in range(24): self.board.tick(adapter)
        self.assertEqual(self.board.tick(adapter)['status'],'daily_budget_reached')
        self.now[0]+=86401
        self.board.tick(adapter)
        self.assertEqual(len(adapter.sent),25)

    def test_disk_reserve_blocks_before_dispatch_and_retains_receipt(self):
        row=self.add(); self.free[0]=0; adapter=Adapter()
        with self.assertRaises(ValueError): self.board.tick(adapter)
        self.assertEqual(self.board.detail(row['id'])['state'],'pending')
        self.assertFalse(adapter.sent)

    def test_failed_tool_and_external_connection_are_not_success(self):
        a=self.add(); self.board.tick(Adapter({'status':'response_received','terminal_failure':True}))
        b=self.add(task='TASK-102'); self.board.tick(Adapter({'status':'external_connection_required'}))
        self.assertEqual(self.board.detail(a['id'])['state'],'failed')
        self.assertEqual(self.board.detail(b['id'])['state'],'blocked_external')

    def test_unknown_only_inspects_and_keeps_all_distinct_observations(self):
        row=self.add(); adapter=Adapter({'status':'unknown','old':'retained'})
        self.board.tick(adapter); adapter.inspection={'status':'unknown','new':'inspection'}
        self.board.inspect(adapter); self.board.inspect(adapter); self.board.tick(adapter)
        self.assertEqual(len(adapter.sent),1)
        self.assertEqual(self.board.detail(row['id'])['observation_count'],2)
        with self.board._db() as db:
            self.assertIn('retained', db.execute('SELECT receipt FROM observations ORDER BY seq LIMIT 1').fetchone()[0])

    def test_inboxes_show_received_and_sent_but_no_maren_review(self):
        row=self.add(sender='muse-web')
        self.assertEqual(self.board.list(participant='muse-web')[0]['id'],row['id'])
        self.assertEqual(self.board.list(participant='viewer-openclaw')[0]['id'],row['id'])
        self.assertEqual(self.board.list(participant='viewer-omega'),[])
        self.assertFalse(self.board.detail(row['id'])['reviewed_by_maren'])
        self.assertFalse(self.board.detail(row['id'])['attribution_is_authentication'])

    def test_body_corruption_detected(self):
        row=self.add()
        with self.board._db() as db: db.execute("UPDATE exchanges SET body='{}' WHERE id=?",(row['id'],))
        with self.assertRaises(ValueError): self.board.detail(row['id'])

    def test_policy_modification_refused_without_reset(self):
        changed=default_policy(); changed['dispatches_per_24h']=1
        with self.assertRaises(ValueError): self.board.initialize(changed)
        self.assertEqual(self.board.status()['policy'],self.policy)

    def test_empty_or_partial_existing_store_is_never_reset(self):
        other=Path(self.temp.name)/'partial'; other.mkdir()
        path=other/'exchange.sqlite3'; path.write_bytes(b'')
        board=Board(other,validate,disk_free=lambda _:10**12)
        with self.assertRaises(ValueError): board.initialize(default_policy())
        self.assertEqual(path.read_bytes(),b'')
        with self.board._db() as db: db.execute("DELETE FROM meta WHERE key='policy'")
        with self.assertRaises((ValueError,KeyError)): self.board.initialize(default_policy())

    def test_policy_forged_extra_capability_and_nonfinite_clock_rejected(self):
        extra=default_policy(); extra['shell']=True
        with self.assertRaises(ValueError): self.board.initialize(extra)
        self.now[0]=float('nan')
        with self.assertRaises(ValueError): self.board.status()

    def test_original_source_and_weights_files_untouched(self):
        source=Path(self.temp.name)/'wishes.txt'; source.write_bytes(b'original exact wishes')
        weights=Path(self.temp.name)/'model.bin'; weights.write_bytes(b'original weights')
        self.add(); self.board.tick(Adapter())
        self.assertEqual(source.read_bytes(),b'original exact wishes')
        self.assertEqual(weights.read_bytes(),b'original weights')

    def test_same_task_unknown_blocks_other_new_roots(self):
        self.add(); self.add(key='other',number=2)
        adapter=Adapter({'status':'unknown'})
        self.board.tick(adapter)
        self.assertEqual(self.board.tick(adapter)['status'],'no_eligible_work')
        self.assertEqual(len(adapter.sent),1)

    def test_same_task_queued_blocks_other_new_roots(self):
        self.add(); self.add(key='other',number=2)
        adapter=Adapter()
        self.board.tick(adapter)
        self.assertEqual(self.board.tick(adapter)['status'],'no_eligible_work')
        self.assertEqual(len(adapter.sent),1)

    def test_evidence_reference_never_submits(self):
        value=packet(); value['task']['action']='evidence'
        row=self.board.propose('TASK-101','evidence','ty',value)
        adapter=Adapter()
        self.assertEqual(row['state'],'reference_only')
        self.assertEqual(self.board.tick(adapter)['status'],'no_eligible_work')
        self.assertFalse(adapter.sent)

    def test_advisory_supported_action_and_unknown_action(self):
        value=packet(); value['task']['action']='planning'
        self.board.propose('TASK-101','plan','ty',value)
        adapter=Adapter(); self.board.tick(adapter)
        self.assertEqual(len(adapter.sent),1)
        value['task']['action']='shell'
        with self.assertRaises(ValueError): self.board.propose('TASK-101','shell','ty',value)

    def test_parent_evidence_binding_rechecked_before_followup(self):
        row=self.add(); adapter=Adapter({'status':'response_received','observed_success':True})
        self.board.tick(adapter)
        child=self.add(key='child',number=2,parent=row['id'])
        self.board._record(row['id'],{'status':'response_received','observed_success':True,'changed':'receipt'})
        with self.assertRaises(ValueError): self.board.tick(adapter)
        self.assertEqual(self.board.detail(child['id'])['state'],'pending')
        self.assertEqual(len(adapter.sent),1)

    def test_pause_after_intent_does_not_erase_accepted_work(self):
        self.add(); board=self.board
        class PausesAfterAccepted(Adapter):
            def submit(self, value):
                board.pause()
                return super().submit(value)
        adapter=PausesAfterAccepted()
        result=self.board.tick(adapter)
        self.assertEqual(result['state'],'queued')
        self.assertFalse(self.board.status()['enabled'])
        self.assertEqual(len(adapter.sent),1)


if __name__ == '__main__':
    unittest.main()
