"""Durable bounded local task exchange. Labels and hashes do not authenticate peers.

No import-time effects, provider calls, shell execution, original-source writes,
or permission changes. A separate explicit owner policy authorizes routine local
intake; packets remain data. Existing downstream controls still govern dispatch.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sqlite3
import time

PARTICIPANTS = frozenset(('ty', 'dot-chatgpt', 'muse-web', 'muse-extension', 'merlin-web',
    'merlin-extension', 'codex', 'viewer-openclaw', 'viewer-omega', 'webui-qwen',
    'webui-helper', 'owner-ai-components'))
DEFAULT_POLICY = {
    'schema': 'mutual-coordination.owner-policy/v1',
    'authorization_source': 'Ty Jackson current direct request, 2026-12-10: routine reciprocal local coordination',
    'operations': ['local_reference_exchange', 'supported_local_calculator_intake', 'local_advisory_intake'],
    'valid_until_revoked': True, 'max_steps': 8, 'max_pending': 64,
    'dispatches_per_24h': 24, 'disk_reserve_bytes': 1073741824,
}
STATES = frozenset(('pending', 'dispatching', 'queued', 'inspection_required',
    'result_observed', 'result_unverified', 'failed', 'blocked_external', 'reference_only'))
ACTIVE = ('pending', 'dispatching', 'queued', 'inspection_required', 'result_unverified')
MAX_STORE = 64 * 1024**2
MAX_JSON = 256 * 1024


def canonical(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                     allow_nan=False).encode('utf8')
    if len(raw) > MAX_JSON:
        raise ValueError('Exchange object exceeds the finite byte limit')
    return raw


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def clone(value):
    return json.loads(canonical(value))


def default_policy():
    return clone(DEFAULT_POLICY)


def _safe(path):
    path = Path(os.path.abspath(path))
    if str(path).startswith(('\\\\', '//')):
        raise ValueError('Local exchange storage required')
    for item in (path, *path.parents):
        if item.exists() and (item.is_symlink() or getattr(item.stat(), 'st_file_attributes', 0) & 0x400):
            raise ValueError('Exchange storage must not use links or junctions')
    if path.exists() and path.is_file() and path.stat().st_nlink != 1:
        raise ValueError('Exchange files must have one link')
    return path


class Board:
    def __init__(self, home, validator, recipient=None, *, clock=time.time, disk_free=None):
        self.home = _safe(home)
        self.validator, self.recipient = validator, recipient
        self.clock = clock
        self.disk_free = disk_free or (lambda path: shutil.disk_usage(path).free)

    def _now(self):
        value = self.clock()
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError('Finite nonnegative clock required')
        return float(value)

    @contextmanager
    def _db(self, create=False):
        path = _safe(self.home / 'exchange.sqlite3')
        for suffix in ('-wal', '-shm', '-journal'):
            _safe(Path(str(path) + suffix))
        if not create and not path.is_file():
            raise ValueError('Standing owner policy has not been installed')
        db = sqlite3.connect(path, timeout=3)
        db.row_factory = sqlite3.Row
        try:
            db.execute('PRAGMA synchronous=FULL')
            with db:
                yield db
        finally:
            db.close()

    def _capacity(self, reserve):
        total = sum(p.stat().st_size for p in self.home.iterdir() if _safe(p).is_file())
        if total + 2 * MAX_JSON > MAX_STORE or self.disk_free(self.home) < reserve + 2 * MAX_JSON:
            raise ValueError('Exchange storage budget or disk reserve reached; evidence retained')

    @staticmethod
    def _policy(value):
        if type(value) is not dict or set(value) != set(DEFAULT_POLICY):
            raise ValueError('Use the documented standing owner policy')
        for key in ('schema', 'operations', 'valid_until_revoked'):
            if value[key] != DEFAULT_POLICY[key] or type(value[key]) is not type(DEFAULT_POLICY[key]):
                raise ValueError('Unsupported standing-policy scope')
        if type(value['authorization_source']) is not str or not 1 <= len(value['authorization_source']) <= 2000:
            raise ValueError('Owner authorization provenance required')
        for key in ('max_steps', 'max_pending', 'dispatches_per_24h'):
            if type(value[key]) is not int or not 1 <= value[key] <= DEFAULT_POLICY[key]:
                raise ValueError('Policy exceeds reviewed finite bound: ' + key)
        if type(value['disk_reserve_bytes']) is not int or not 1048576 <= value['disk_reserve_bytes'] <= 2**53 - 1:
            raise ValueError('Finite disk reserve required')
        return clone(value)

    def initialize(self, policy):
        policy = self._policy(policy)
        self.home.mkdir(parents=True, exist_ok=True)
        self._capacity(policy['disk_reserve_bytes'])
        existing_store = (self.home / 'exchange.sqlite3').exists()
        with self._db(create=True) as db:
            db.execute('BEGIN IMMEDIATE')
            if existing_store:
                tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if not {'meta','exchanges','events','observations'} <= tables:
                    raise ValueError('Existing exchange schema is incomplete; no reset performed')
                self._controls(db)
            db.execute('CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
            old = db.execute("SELECT value FROM meta WHERE key='policy'").fetchone()
            if old:
                if json.loads(old[0]) != policy:
                    raise ValueError('Existing policy differs; retained policy was not replaced')
            else:
                if db.execute('SELECT COUNT(*) FROM meta').fetchone()[0]:
                    raise ValueError('Incomplete existing policy; no repair or reset performed')
                db.executemany('INSERT INTO meta VALUES(?,?)', [('policy', canonical(policy).decode()),
                    ('policy_sha256', json.dumps(digest(policy))), ('enabled', 'true'), ('revoked', 'false')])
            db.execute('CREATE TABLE IF NOT EXISTS exchanges(id TEXT PRIMARY KEY, task_id TEXT NOT NULL, '
                'owner_key TEXT NOT NULL, sender TEXT NOT NULL, recipient TEXT NOT NULL, parent_id TEXT, '
                'depth INTEGER NOT NULL, created REAL NOT NULL, body TEXT NOT NULL, body_sha256 TEXT NOT NULL, '
                'state TEXT NOT NULL, receipt TEXT, receipt_sha256 TEXT, UNIQUE(task_id,owner_key))')
            db.execute('CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT, '
                'exchange_id TEXT NOT NULL, created REAL NOT NULL, kind TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS observations(seq INTEGER PRIMARY KEY AUTOINCREMENT, '
                'exchange_id TEXT NOT NULL, created REAL NOT NULL, receipt TEXT NOT NULL, sha256 TEXT NOT NULL)')
        return self.status()

    def _controls(self, db):
        data = {row['key']: json.loads(row['value']) for row in db.execute('SELECT * FROM meta')}
        policy = self._policy(data['policy'])
        if data.get('policy_sha256') != digest(policy) or type(data.get('enabled')) is not bool or type(data.get('revoked')) is not bool:
            raise ValueError('Owner policy/control integrity failed')
        return data

    def _control(self, operation):
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            controls = self._controls(db)
            if operation == 'resume' and controls['revoked']:
                raise ValueError('Revoked authority cannot be resumed')
            if operation == 'revoke':
                db.execute("UPDATE meta SET value='true' WHERE key='revoked'")
            db.execute("UPDATE meta SET value=? WHERE key='enabled'", ('true' if operation == 'resume' else 'false',))
        return self.status()

    def pause(self): return self._control('pause')
    def resume(self): return self._control('resume')
    def revoke(self): return self._control('revoke')

    @staticmethod
    def _row(row):
        value = dict(row)
        body = json.loads(value['body'])
        if digest(body) != value['body_sha256'] or value['state'] not in STATES:
            raise ValueError('Retained exchange content/state integrity failed')
        for key in ('task_id', 'sender', 'recipient', 'parent_id', 'depth'):
            if body[key] != value[key]:
                raise ValueError('Exchange index binding changed')
        if body['key'] != value['owner_key']:
            raise ValueError('Exchange key binding changed')
        value['body'] = body
        value['receipt'] = json.loads(value['receipt']) if value['receipt'] is not None else None
        if value['receipt'] is not None and digest(value['receipt']) != value['receipt_sha256']:
            raise ValueError('Retained receipt integrity failed')
        value.update(attribution_is_authentication=False, reviewed_by_maren=False,
            physical_application_verified=False, automatic_replay_allowed=False)
        return value

    def status(self):
        with self._db() as db:
            controls = self._controls(db)
            counts = dict(db.execute('SELECT state,COUNT(*) FROM exchanges GROUP BY state'))
            used = db.execute("SELECT COUNT(*) FROM events WHERE kind='dispatch_intent' AND created>=?", (self._now()-86400,)).fetchone()[0]
        return {'enabled': controls['enabled'], 'revoked': controls['revoked'], 'policy': controls['policy'],
            'counts': counts, 'dispatches_last_24h': used, 'external_connections_verified': False}

    def list(self, limit=50, participant=None):
        if type(limit) is not int or not 1 <= limit <= 100 or participant is not None and participant not in PARTICIPANTS:
            raise ValueError('Use a bounded page and registered participant')
        with self._db() as db:
            self._controls(db)
            rows = db.execute('SELECT * FROM exchanges WHERE (? IS NULL OR sender=? OR recipient=?) '
                'ORDER BY created DESC,id DESC LIMIT ?', (participant, participant, participant, limit)).fetchall()
        return [self._row(row) for row in rows]

    def detail(self, ident):
        with self._db() as db:
            self._controls(db)
            row = db.execute('SELECT * FROM exchanges WHERE id=?', (ident,)).fetchone()
            if row is None: raise ValueError('Unknown exchange')
            result = self._row(row)
            result['events'] = [dict(x) for x in db.execute('SELECT * FROM events WHERE exchange_id=? ORDER BY seq', (ident,))]
            result['observation_count'] = db.execute('SELECT COUNT(*) FROM observations WHERE exchange_id=?', (ident,)).fetchone()[0]
        return result

    def propose(self, task_id, key, sender, packet, parent_id=None):
        if type(task_id) is not str or not re.fullmatch(r'TASK-[0-9]{3,6}', task_id):
            raise ValueError('Use TASK-### identity')
        if type(key) is not str or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,160}', key) or sender not in PARTICIPANTS:
            raise ValueError('Use a stable bounded key and registered sender label')
        packet = clone(self.validator(clone(packet)))
        base = packet.get('base_packet', packet)
        if base.get('task', {}).get('task_id') != task_id:
            raise ValueError('Task identity must match the validated packet')
        action = base['task'].get('action')
        if action not in ('calculator', 'planning', 'research', 'evidence'):
            raise ValueError('Only supported calculations, advisory tasks and reference evidence are allowed')
        recipient = self.recipient(packet) if self.recipient else (
            'dot-chatgpt' if packet.get('participant', {}).get('id') == 'dot-chatgpt'
            else base.get('recipient', {}).get('id'))
        if recipient not in PARTICIPANTS: raise ValueError('Unknown concrete recipient')
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            controls = self._controls(db)
            policy = controls['policy']
            parent = db.execute('SELECT * FROM exchanges WHERE id=?', (parent_id,)).fetchone() if parent_id else None
            if parent_id is not None and (parent is None or parent['task_id'] != task_id):
                raise ValueError('Parent must be an existing exchange in the same task')
            parent = self._row(parent) if parent else None
            if parent is not None and (parent['state'] != 'result_observed' or parent['receipt'] is None):
                raise ValueError('Parent must have an observed successful result before a follow-up')
            depth = parent['depth'] + 1 if parent else 1
            body = {'task_id': task_id, 'key': key, 'sender': sender, 'recipient': recipient,
                'parent_id': parent_id, 'parent_body_sha256': parent['body_sha256'] if parent else None,
                'parent_receipt_sha256': parent['receipt_sha256'] if parent else None,
                'depth': depth, 'packet': packet, 'policy_sha256': digest(policy),
                'work_sha256': digest([recipient, packet])}
            old = db.execute('SELECT * FROM exchanges WHERE task_id=? AND owner_key=?', (task_id, key)).fetchone()
            if old:
                result = self._row(old)
                if result['body'] != body: raise ValueError('Stable key already names different work')
                return dict(result, duplicate=True)
            same = db.execute("SELECT * FROM exchanges WHERE json_extract(body,'$.work_sha256')=?", (body['work_sha256'],)).fetchone()
            if same:
                result = self._row(same)
                if result['body']['packet'] != packet or result['recipient'] != recipient:
                    raise ValueError('Content duplicate binding changed')
                return dict(result, duplicate=True, duplicate_content=True)
            if controls['revoked']: raise ValueError('Standing local authority revoked')
            if depth > policy['max_steps']: raise ValueError('Task exchange step limit reached')
            if db.execute('SELECT COUNT(*) FROM exchanges WHERE task_id=?', (task_id,)).fetchone()[0] >= policy['max_steps']:
                raise ValueError('Task total exchange step limit reached')
            pending = db.execute('SELECT COUNT(*) FROM exchanges WHERE state IN (?,?,?,?,?)', ACTIVE).fetchone()[0]
            if pending >= policy['max_pending']: raise ValueError('Pending exchange limit reached')
            self._capacity(policy['disk_reserve_bytes'])
            ident, now = digest([task_id, key])[:32], self._now()
            db.execute('INSERT INTO exchanges VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (ident,task_id,key,sender,recipient,parent_id,depth,now,canonical(body).decode(),digest(body),
                 'reference_only' if action == 'evidence' else 'pending',None,None))
            db.execute('INSERT INTO events(exchange_id,created,kind) VALUES(?,?,?)', (ident,now,'accepted'))
        return dict(self.detail(ident), duplicate=False)

    @contextmanager
    def _worker_lock(self):
        import msvcrt
        path = _safe(self.home / '.worker.lock')
        with path.open('a+b') as stream:
            if path.stat().st_size == 0: stream.write(b'0'); stream.flush()
            stream.seek(0)
            try: msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error: raise RuntimeError('Existing exchange worker active') from error
            try: yield
            finally:
                stream.seek(0); msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)

    def _recover(self, db):
        rows = db.execute("SELECT id FROM exchanges WHERE state='dispatching'").fetchall()
        for row in rows:
            db.execute("UPDATE exchanges SET state='inspection_required' WHERE id=?", (row['id'],))
            db.execute('INSERT INTO events(exchange_id,created,kind) VALUES(?,?,?)', (row['id'],self._now(),'interrupted_intent_no_replay'))

    def _record(self, ident, receipt):
        receipt = clone(receipt)
        status = receipt.get('status', receipt.get('state'))
        if status == 'external_connection_required': state = 'blocked_external'
        elif status in ('failed','cancelled','blocked') or receipt.get('reported_tool_failure') is True or receipt.get('terminal_failure') is True: state = 'failed'
        elif receipt.get('guest_execution_observed') is True or receipt.get('observed_success') is True: state = 'result_observed'
        elif status in ('queued','pending','running','accepted','dispatching'): state = 'queued'
        elif status == 'response_received': state = 'result_unverified'
        else: state = 'inspection_required'
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            controls = self._controls(db)
            previous = self._row(db.execute('SELECT * FROM exchanges WHERE id=?', (ident,)).fetchone())
            if previous['state'] == state and previous['receipt'] == receipt:
                return previous
            self._capacity(controls['policy']['disk_reserve_bytes'])
            db.execute('INSERT INTO observations(exchange_id,created,receipt,sha256) VALUES(?,?,?,?)',
                (ident,self._now(),canonical(receipt).decode(),digest(receipt)))
            db.execute('UPDATE exchanges SET state=?,receipt=?,receipt_sha256=? WHERE id=?',
                (state,canonical(receipt).decode(),digest(receipt),ident))
            db.execute('INSERT INTO events(exchange_id,created,kind) VALUES(?,?,?)', (ident,self._now(),'observation:'+state))
        return self.detail(ident)

    def tick(self, adapter):
        with self._worker_lock():
            with self._db() as db:
                db.execute('BEGIN IMMEDIATE')
                controls = self._controls(db)
                self._recover(db)
                if controls['revoked'] or not controls['enabled']: return {'status':'paused'}
                policy, now = controls['policy'], self._now()
                used = db.execute("SELECT COUNT(*) FROM events WHERE kind='dispatch_intent' AND created>=?", (now-86400,)).fetchone()[0]
                if used >= policy['dispatches_per_24h']: return {'status':'daily_budget_reached'}
                self._capacity(policy['disk_reserve_bytes'])
                row = db.execute("SELECT e.* FROM exchanges e LEFT JOIN exchanges p ON e.parent_id=p.id "
                    "WHERE e.state='pending' AND (e.parent_id IS NULL OR p.state='result_observed') "
                    "AND NOT EXISTS (SELECT 1 FROM exchanges busy WHERE busy.task_id=e.task_id "
                    "AND busy.id<>e.id AND busy.state IN ('queued','dispatching','inspection_required','result_unverified')) "
                    'ORDER BY e.created,e.id LIMIT 1').fetchone()
                if row is None: return {'status':'no_eligible_work'}
                value = self._row(row)
                self.validator(value['body']['packet'])
                if value['parent_id']:
                    parent = self._row(db.execute('SELECT * FROM exchanges WHERE id=?', (value['parent_id'],)).fetchone())
                    if parent['body_sha256'] != value['body']['parent_body_sha256'] or parent['receipt_sha256'] != value['body']['parent_receipt_sha256']:
                        raise ValueError('Parent evidence changed; follow-up was not dispatched')
                db.execute("UPDATE exchanges SET state='dispatching' WHERE id=?", (row['id'],))
                db.execute('INSERT INTO events(exchange_id,created,kind) VALUES(?,?,?)', (row['id'],now,'dispatch_intent'))
            # Pause stops new intents; this committed intent is already accepted.
            # It is never retried, even if the process stops before the adapter call.
            try: receipt = adapter.submit(clone(value['body']['packet']))
            except Exception as error: receipt = {'status':'unknown','error_type':type(error).__name__}
            return self._record(value['id'], receipt)

    def inspect(self, adapter):
        with self._worker_lock():
            with self._db() as db:
                db.execute('BEGIN IMMEDIATE'); self._controls(db); self._recover(db)
                rows = db.execute("SELECT * FROM exchanges WHERE state IN ('queued','inspection_required','result_unverified') "
                    'ORDER BY created,id LIMIT 64').fetchall()
            results = []
            for row in rows:
                value = self._row(row)
                try: receipt = adapter.inspect(clone(value['body']['packet']))
                except Exception as error: receipt = {'status':'unknown','error_type':type(error).__name__}
                results.append(self._record(value['id'], receipt))
            return results
