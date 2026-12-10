"""Closed, caller-bound intake into the existing local coordination board.

No inference, shell commands, external requests, source-file changes, board
initialization or worker controls. A durable intent precedes board intake;
an uncertain acknowledgement is inspected, never automatically resubmitted.
Caller labels are selected by installed wrappers, not model-supplied JSON.
"""
from __future__ import annotations

import builtins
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
import types

ROOT = Path(r'F:\logic-theorist\execution-kiosk-agents')
DEFAULT_HOME = Path(r'F:\ExecutionKiosk\Integrations\CoordinationConnectors')
BOARD_HOME = Path(r'F:\ExecutionKiosk\Integrations\MutualCoordination')
MAX_INPUT, MAX_OUTPUT, MAX_ENTRIES, MAX_STORE = 65536, 262144, 4096, 64 * 1024**2
RESERVE = 1024**3
CALLERS = {'openclaw': 'viewer-openclaw', 'omega': 'viewer-omega',
           'webui-qwen': 'webui-qwen', 'webui-helper': 'webui-helper'}
RECIPIENTS = frozenset(CALLERS.values())
SOURCES = {
    'exchange_core': ('mutual-coordination-20261210/exchange_core.py', '23c75d9084190404caf615ddad6a55449558ad33aa3b4e60fc9aaeefb6ad3051'),
    'exchange_routes': ('mutual-coordination-20261210/exchange_routes.py', 'b312e3d79753b7639077b54ac077777157aa748a282b7a8904bffff8f704aa47'),
    'vm_resources': ('vm-coordination-20261210/vm_resources.py', 'ed7462aede95280d2db7b3eadd90289bdb6f8738e9bb0d5b709f0bdedc8b6931'),
}
_CACHE = {}


def _safe(path):
    path = Path(os.path.abspath(path))
    if str(path).startswith(('\\\\', '//')):
        raise ValueError('Local connector storage required')
    for item in (path, *path.parents):
        if item.exists() and (item.is_symlink() or getattr(item.stat(), 'st_file_attributes', 0) & 0x400):
            raise ValueError('Redirected connector paths are unsupported')
    if path.is_file() and path.stat().st_nlink != 1:
        raise ValueError('Connector files must have one link')
    return path


def _load(name):
    relative, expected = SOURCES[name]
    path = _safe(ROOT / relative)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('Fixed coordination dependency changed; review required')
    if name not in _CACHE:
        module = types.ModuleType('_normal_coordination_' + name)
        module.__file__ = str(path)
        module.__dict__['__builtins__'] = dict(vars(builtins))
        exec(compile(raw, str(path), 'exec'), module.__dict__)
        if path.read_bytes() != raw:
            raise ValueError('Fixed coordination source changed during loading')
        _CACHE[name] = module
    return _CACHE[name]


def _shape(value, depth=0, count=None):
    count = [0] if count is None else count
    count[0] += 1
    if depth > 12 or count[0] > 2048:
        raise ValueError('JSON nesting or item bound exceeded')
    if type(value) is dict:
        if any(type(key) is not str for key in value): raise ValueError('String JSON keys required')
        for item in value.values(): _shape(item, depth + 1, count)
    elif type(value) is list:
        for item in value: _shape(item, depth + 1, count)
    elif type(value) is float:
        if not math.isfinite(value): raise ValueError('Finite numbers required')
    elif type(value) is int:
        if abs(value) > 2**53 - 1: raise ValueError('Exact bounded JSON integer required')
    elif value is not None and type(value) not in (str, bool):
        raise ValueError('Plain JSON data required')


def canonical(value, maximum=MAX_OUTPUT):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf8')
    if len(raw) > maximum: raise ValueError('Complete JSON exceeds the byte limit')
    return raw


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def parse_request(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_INPUT:
        raise ValueError('Complete request must be between 1 and 65536 bytes')
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result: raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    def nonfinite(_): raise ValueError('Finite JSON required')
    try:
        value = json.loads(raw.decode('utf8'), object_pairs_hook=pairs, parse_constant=nonfinite)
        _shape(value)
    except (RecursionError, UnicodeError) as error:
        raise ValueError('Bounded UTF-8 JSON required') from error
    if type(value) is not dict: raise ValueError('JSON object required')
    return value


def validate_request(value):
    _shape(value)
    value = parse_request(canonical(value, MAX_INPUT))
    action = value.get('action')
    if action in ('catalog', 'status', 'resources'):
        if set(value) != {'action'}: raise ValueError('Read action takes no extra fields')
    elif action == 'inspect':
        if set(value) != {'action', 'key'}: raise ValueError('Inspect uses only the caller-owned key')
    elif action == 'submit':
        kind = value.get('kind', 'calculator')
        required = {'action', 'key', 'task_id', 'recipient', 'calculation' if kind == 'calculator' else 'prompt'}
        optional = {'kind', 'engine', 'profile', 'parent_id'}
        if kind not in ('calculator', 'planning', 'research') or not required <= set(value) or set(value) - required - optional:
            raise ValueError('Use the closed calculator or advisory submission schema')
        if value['recipient'] not in RECIPIENTS:
            raise ValueError('Only the four installed local assistant routes are supported')
        if type(value['task_id']) is not str or not re.fullmatch(r'TASK-[0-9]{3,6}', value['task_id']):
            raise ValueError('Use a bounded TASK-### identity')
        if 'parent_id' in value and (type(value['parent_id']) is not str or not re.fullmatch('[0-9a-f]{32}', value['parent_id'])):
            raise ValueError('Parent must identify an observed board result')
        if value['recipient'].startswith('webui-') and {'engine', 'profile'} & set(value):
            raise ValueError('WebUI uses its existing fixed model profile')
        if value['recipient'].startswith('viewer-'):
            value.setdefault('engine', 'local_ai'); value.setdefault('profile', 'default')
        value['kind'] = kind
        if kind != 'calculator' and (type(value['prompt']) is not str or not value['prompt'].strip() or len(value['prompt'].encode('utf8')) > 8000):
            raise ValueError('Advisory text must be complete and at most 8000 UTF-8 bytes')
    else:
        raise ValueError('Supported actions: catalog, status, resources, submit, inspect')
    if action in ('submit', 'inspect') and (type(value['key']) is not str or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,96}', value['key'])):
        raise ValueError('Use a stable bounded caller-owned key')
    return value


def request_contract():
    """Machine-readable closed envelope; nested calculations retain their validator."""
    key = {'type': 'string', 'pattern': r'^[A-Za-z0-9_.:-]{1,96}$'}
    def shape(properties, required):
        return {'type': 'object', 'additionalProperties': False,
                'properties': properties, 'required': required}
    common = {'action': {'const': 'submit'}, 'key': key,
        'task_id': {'type': 'string', 'pattern': r'^TASK-[0-9]{3,6}$'},
        'recipient': {'enum': sorted(RECIPIENTS)},
        'engine': {'enum': ['math_first', 'local_ai', 'symbolic_math', 'brain_learning', 'gemma_local', 'gemma_abliterated'], 'default': 'local_ai'},
        'profile': {'enum': ['default', 'male', 'female'], 'default': 'default'},
        'parent_id': {'type': 'string', 'pattern': r'^[0-9a-f]{32}$',
            'description': 'An observed successful result in this same task in which this caller participated.'}}
    calculator = shape({**common, 'kind': {'const': 'calculator', 'default': 'calculator'},
        'calculation': {'type': 'object', 'description': 'Complete existing finite scientific-workflow request; validated by the pinned installed validator. Use the provided typed example or the existing science protocol.'}},
        ['action', 'key', 'task_id', 'recipient', 'calculation'])
    advisory = shape({**common, 'kind': {'enum': ['planning', 'research']},
        'prompt': {'type': 'string', 'minLength': 1, 'maxLength': 8000, 'pattern': r'\S',
                   'x-maxUtf8Bytes': 8000, 'description': 'Complete bounded advisory request; output never authorizes actions.'}},
        ['action', 'key', 'task_id', 'recipient', 'kind', 'prompt'])
    for branch in (calculator, advisory):
        branch['allOf'] = [{'if': {'properties': {'recipient': {'enum': ['webui-qwen', 'webui-helper']}}},
            'then': {'not': {'anyOf': [{'required': ['engine']}, {'required': ['profile']}]}}}]
    return {'$schema': 'https://json-schema.org/draft/2020-12/schema',
        'title': 'Bounded normal-client coordination request',
        'oneOf': [shape({'action': {'enum': ['catalog', 'status', 'resources']}}, ['action']),
            shape({'action': {'const': 'inspect'}, 'key': key}, ['action', 'key']), calculator, advisory],
        'x-maxUtf8Bytes': MAX_INPUT, 'x-maxDepth': 12, 'x-maxItemsIncludingContainers': 2048,
        'x-finiteNumbersOnly': True, 'x-maxAbsoluteInteger': 2**53 - 1,
        'x-noCallerOrApprovalFields': True,
        'x-existingControlsApply': 'Pause, revocation, queue capacity, observed parent, uncertainty and resource gates still apply.'}


def calculation_catalog_example():
    """Read one existing pinned synthetic fixture; do not compute or submit it."""
    packets = _load('exchange_routes')._load('coordination_packets')
    science = packets._load('science_workflow')
    calculation = science.validate_request(science.examples()[0])
    request = validate_request({'action': 'submit', 'key': 'synthetic-water-example-v1',
        'task_id': 'TASK-901', 'recipient': 'viewer-omega', 'kind': 'calculator',
        'engine': 'local_ai', 'profile': 'default', 'calculation': calculation})
    return {'request': request, 'request_sha256': digest(request),
        'calculation_protocol': science.protocol(),
        'origin': 'existing_pinned_science_workflow.examples()[0]',
        'synthetic': True, 'submitted': False, 'computed_here': False,
        'instructions': 'For new intended work choose your own stable key and task ID before first submission. After any attempted submission keep that same key; use inspect, never a new key to retry.'}


class Connector:
    def __init__(self, caller, *, board=None, routes=None, home=DEFAULT_HOME,
                 resource_report=None, clock=time.time, disk_free=None, cancelled=None):
        if caller not in CALLERS: raise ValueError('Trusted wrapper must select a supported caller')
        self.caller, self.sender = caller, CALLERS[caller]
        self.home = _safe(home)
        self.routes = routes or _load('exchange_routes').ExistingRoutes()
        self.board = board or _load('exchange_core').Board(BOARD_HOME, self.routes.validate, self.routes.recipient)
        self.resource_report = resource_report or (lambda: _load('vm_resources').report())
        self.clock, self.disk_free = clock, disk_free or (lambda path: shutil.disk_usage(path).free)
        self.cancelled = cancelled or (lambda: False)

    @contextmanager
    def _lock(self):
        import msvcrt
        with _safe(self.home / '.intake.lock').open('a+b') as stream:
            if stream.seek(0, 2) == 0: stream.write(b'0'); stream.flush()
            stream.seek(0)
            try: msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error: raise RuntimeError('Another connector intake is active; inspect later') from error
            try: yield
            finally:
                stream.seek(0); msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)

    def _capacity(self):
        parent = self.home
        while not parent.exists(): parent = parent.parent
        total = sum(_safe(p).stat().st_size for p in self.home.iterdir() if p.is_file()) if self.home.is_dir() else 0
        if total + 4 * MAX_INPUT > MAX_STORE or self.disk_free(parent) < RESERVE + 4 * MAX_INPUT:
            raise ValueError('Connector storage budget or disk reserve reached; receipts retained')

    @contextmanager
    def _db(self, create=False):
        path = _safe(self.home / 'intake.sqlite3')
        for suffix in ('-wal', '-shm', '-journal'): _safe(Path(str(path) + suffix))
        existed = path.exists()
        if not existed and not create: raise ValueError('No saved caller intake exists')
        db = sqlite3.connect(path, timeout=3)
        db.row_factory = sqlite3.Row
        try:
            db.execute('PRAGMA synchronous=FULL')
            if not existed and create:
                with db:
                    db.execute('CREATE TABLE intake(caller TEXT,key TEXT,request TEXT,request_sha256 TEXT,packet TEXT,packet_sha256 TEXT, '
                        'task_id TEXT,board_key TEXT,expected_id TEXT,exchange_id TEXT,state TEXT,created REAL, '
                        'PRIMARY KEY(caller,key))')
            with db: yield db
        finally: db.close()

    @staticmethod
    def _row(row):
        result = dict(row)
        for name in ('request', 'packet'):
            result[name] = json.loads(result[name])
            if digest(result[name]) != result[name + '_sha256']: raise ValueError('Connector receipt integrity failed')
        if result['state'] not in ('intent', 'accepted', 'inspection_required'):
            raise ValueError('Unknown intake state; no repair or replay performed')
        if result['caller'] not in CALLERS or result['request']['key'] != result['key'] or result['request']['task_id'] != result['task_id']:
            raise ValueError('Caller receipt binding failed')
        expected_key = 'connector:' + result['caller'] + ':' + result['key']
        if result['board_key'] != expected_key or result['expected_id'] != digest([result['task_id'], expected_key])[:32]:
            raise ValueError('Retained board intent binding failed')
        return result

    def _packet(self, request):
        kind = request['kind']
        payload = request['calculation'] if kind == 'calculator' else request['prompt']
        task = {'task_id': request['task_id'], 'action': kind,
            'intent': 'Compute the complete supplied bounded calculation and retain actual tool evidence.' if kind == 'calculator' else payload,
            'sources': [{'source_id': 'normal-client-' + self.caller,
                'reference': 'Normal local coordination tool; caller=' + self.caller + '; task=' + request['task_id'],
                'sha256': digest(payload)}],
            'acceptance_tests': ['Preserve the exact task and existing resource, pause and permission controls.',
                'Retain the actual computation receipt; a predicted answer is insufficient.' if kind == 'calculator'
                else 'Return advisory text only; no commands or downstream actions are approved by the reply.']}
        if kind == 'calculator': task['calculation'] = payload
        args = {key: request[key] for key in ('engine', 'profile') if key in request}
        packet = self.routes.validate(self.routes.build_packet(task, request['recipient'], **args))
        if self.routes.recipient(packet) != request['recipient']: raise ValueError('Prepared recipient binding failed')
        return packet

    def _parent(self, request):
        if 'parent_id' not in request: return
        parent = self.board.detail(request['parent_id'])
        if parent['task_id'] != request['task_id'] or parent['state'] != 'result_observed' or not parent.get('receipt'):
            raise ValueError('Follow-up needs an observed successful result in the same task')
        if self.sender not in (parent['sender'], parent['recipient']):
            raise ValueError('Caller is not a participant in the referenced parent exchange')

    def _bind(self, row, observed):
        if observed['task_id'] != row['task_id'] or observed['body']['packet'] != row['packet'] or observed['recipient'] != row['request']['recipient']:
            raise ValueError('Board acknowledgement does not match the retained intake')
        # The board can return a content duplicate with a different owner key.
        # The complete matching packet binds it; hashes/labels are not peer authentication.
        if observed.get('parent_id') != row['request'].get('parent_id'):
            raise ValueError('Board parent binding differs from this intake')
        return observed

    def _reconcile(self, db, row):
        ident = row['exchange_id'] or row['expected_id']
        try:
            observed = self._bind(row, self.board.detail(ident))
        except Exception:
            db.execute("UPDATE intake SET state='inspection_required' WHERE caller=? AND key=?", (self.caller, row['key']))
            return None
        db.execute("UPDATE intake SET state='accepted',exchange_id=? WHERE caller=? AND key=?", (observed['id'], self.caller, row['key']))
        return observed

    def _result(self, row, observed, *, action, duplicate=False):
        result = {'schema': 'mutual-coordination.connector-result/v1', 'action': action,
            'key': row['key'], 'task_id': row['task_id'], 'exchange_id': observed['id'] if observed else row['exchange_id'],
            'state': observed['state'] if observed else 'inspection_required', 'accepted': observed is not None,
            'recipient': row['request']['recipient'], 'request_sha256': row['request_sha256'],
            'packet_sha256': row['packet_sha256'], 'duplicate': duplicate,
            'result_observed': bool(observed and observed['state'] == 'result_observed'),
            'automatic_replay_allowed': False, 'physical_application_verified': False,
            'reviewed_by_maren': False, 'model_training_performed': False,
            'external_submission_performed': False}
        if observed:
            result.update(body_sha256=observed['body_sha256'], receipt_sha256=observed['receipt_sha256'])
            receipt = observed.get('receipt') or {}
            evidence = receipt.get('guest_evidence') or receipt.get('tool_evidence')
            if result['result_observed'] and type(evidence) is dict:
                if len(canonical(evidence)) <= MAX_OUTPUT // 2:
                    result['mathematical_evidence'] = evidence
                else:
                    result['evidence_reference'] = {'sha256': digest(evidence), 'bytes': len(canonical(evidence)),
                        'complete_report_retained_on_board': True, 'omitted_from_bounded_reply': True}
            if observed['state'] == 'result_unverified':
                result['notice'] = 'Advisory response received; no checked solution or applied outcome is established.'
                answer = receipt.get('receipt', {}).get('detail', {}).get('route_result', {}).get('result')
                if type(answer) in (dict, str, list):
                    answer_bytes = canonical(answer)
                    result['advisory_response_sha256'] = hashlib.sha256(answer_bytes).hexdigest()
                    result['advisory_response_is_instruction'] = False
                    if len(answer_bytes) <= MAX_OUTPUT // 2:
                        result['advisory_response'] = answer
                    else:
                        result['advisory_response_omitted'] = 'Complete response retained on board; too large for bounded reply.'
        else:
            result['notice'] = 'Intake acknowledgement is uncertain. Inspect this same key; never resubmit with a new key.'
        return result

    def _submit(self, request):
        packet = self._packet(request)
        if self.cancelled(): raise RuntimeError('Caller cancelled before intake; nothing submitted')
        # Read existing owner-installed policy; this adapter cannot grant authority.
        controls = self.board.status()
        if controls['revoked']: raise ValueError('Standing local authority is revoked')
        self._parent(request)
        self._capacity()
        self.home.mkdir(parents=True, exist_ok=True)
        with self._lock(), self._db(create=True) as db:
            db.execute('BEGIN IMMEDIATE')
            saved = db.execute('SELECT * FROM intake WHERE caller=? AND key=?', (self.caller, request['key'])).fetchone()
            if saved:
                row = self._row(saved)
                if row['request'] != request: raise ValueError('Caller key already names different work')
                return self._result(row, self._reconcile(db, row), action='submit', duplicate=True)
            duplicate = db.execute('SELECT * FROM intake WHERE caller=? AND packet_sha256=?', (self.caller, digest(packet))).fetchone()
            if duplicate:
                row = self._row(duplicate)
                if row['packet'] != packet or row['request'].get('parent_id') != request.get('parent_id'):
                    raise ValueError('Duplicate packet parent or content binding changed')
                return self._result(row, self._reconcile(db, row), action='submit', duplicate=True)
            if db.execute("SELECT 1 FROM intake WHERE caller=? AND task_id=? AND state!='accepted'", (self.caller, request['task_id'])).fetchone():
                raise ValueError('This caller/task has unresolved intake; inspect its existing key first')
            if db.execute('SELECT COUNT(*) FROM intake').fetchone()[0] >= MAX_ENTRIES:
                raise ValueError('Connector receipt-count limit reached; existing work retained')
            self._capacity()
            now = self.clock()
            if type(now) not in (int, float) or not math.isfinite(now) or now < 0: raise ValueError('Finite clock required')
            board_key = 'connector:' + self.caller + ':' + request['key']
            expected = digest([request['task_id'], board_key])[:32]
            db.execute('INSERT INTO intake VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                (self.caller, request['key'], canonical(request).decode(), digest(request), canonical(packet).decode(),
                 digest(packet), request['task_id'], board_key, expected, None, 'intent', now))
            db.commit()  # Intent survives process termination before or during Board.propose.
            row = self._row(db.execute('SELECT * FROM intake WHERE caller=? AND key=?', (self.caller, request['key'])).fetchone())
            if self.cancelled():
                db.execute("UPDATE intake SET state='inspection_required' WHERE caller=? AND key=?", (self.caller, row['key']))
                return self._result(row, None, action='submit')
            try:
                observed = self._bind(row, self.board.propose(request['task_id'], board_key, self.sender, packet, request.get('parent_id')))
            except Exception:
                db.execute("UPDATE intake SET state='inspection_required' WHERE caller=? AND key=?", (self.caller, row['key']))
                return self._result(row, None, action='submit')
            db.execute("UPDATE intake SET state='accepted',exchange_id=? WHERE caller=? AND key=?", (observed['id'], self.caller, row['key']))
            return self._result(row, observed, action='submit')

    def handle(self, request):
        request = validate_request(request)
        action = request['action']
        if action == 'submit': result = self._submit(request)
        elif action == 'inspect':
            if not self.home.is_dir(): raise ValueError('No saved caller intake exists')
            with self._lock(), self._db() as db:
                db.execute('BEGIN IMMEDIATE')
                saved = db.execute('SELECT * FROM intake WHERE caller=? AND key=?', (self.caller, request['key'])).fetchone()
                if not saved: raise ValueError('No saved intake exists for this caller/key')
                row = self._row(saved)
                result = self._result(row, self._reconcile(db, row), action='inspect')
        elif action == 'status':
            controls = self.board.status()
            own = {}
            if (self.home / 'intake.sqlite3').is_file():
                with self._db() as db:
                    own = dict(db.execute('SELECT state,COUNT(*) FROM intake WHERE caller=? GROUP BY state', (self.caller,)))
            result = {'action': action, 'enabled': controls['enabled'], 'revoked': controls['revoked'],
                'policy': controls['policy'], 'caller_receipts': own,
                'dispatches_last_24h': controls['dispatches_last_24h'], 'automatic_replay_allowed': False}
        elif action == 'catalog':
            result = {'action': action, 'recipients': [x for x in self.routes.catalog() if x['id'] in RECIPIENTS],
                'actions': ['catalog', 'status', 'resources', 'submit', 'inspect'],
                'kinds': ['calculator', 'planning', 'research'], 'external_routes_supported': False,
                'caller_selected_by_wrapper': True, 'advisory_results_are_unverified': True,
                'request_contract': request_contract(), 'calculator_example': calculation_catalog_example()}
        else:
            result = {'action': action, 'preview': self.resource_report(), 'resources_changed': False,
                'job_admission_performed': False}
        canonical(result, MAX_OUTPUT - 1024)
        return result
