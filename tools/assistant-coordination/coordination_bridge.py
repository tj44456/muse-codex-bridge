"""Explicit local handoff to existing durable intake, not an execution service.

No import-time state, network calls, worker starts, pause changes or tool execution.
Calling submit is owner/application intake: existing authority and resource gates
still govern the eventual local dispatch. Packet hashes never grant authority.
"""
from __future__ import annotations

import argparse
from contextlib import closing, contextmanager
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys

import coordination_packets as packets

ROOT = Path(r'F:\logic-theorist\execution-kiosk-agents')
LOCAL_ROUTES = {'viewer-openclaw', 'viewer-omega', 'webui-qwen', 'webui-helper'}
MAX_INSPECTION_PAGES = 100
PACKET_STORE_BYTES = 64 * 1024**2
PACKET_STORE_FILES = 4096
DISK_RESERVE = 1024**3


def _load_fixed(name, path):
    # Paths are fixed application dependencies, never packet-selected programs.
    key = '_muse_coordination_' + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[key] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            sys.modules.pop(key, None)
            raise
    return sys.modules[key]


def _local_file(path):
    value = Path(os.path.abspath(path))
    if str(value).startswith(('\\\\', '//')):
        raise ValueError('Choose a local file, not a network path')
    for part in (value, *value.parents):
        if part.exists() and (part.is_symlink() or getattr(part.stat(), 'st_file_attributes', 0) & 0x400):
            raise ValueError('Links and junctions are not accepted')
    if value.exists() and (not value.is_file() or value.stat().st_nlink != 1):
        raise ValueError('Use a regular single-link local file')
    return value


def read_json_file(path):
    path = _local_file(path)
    with path.open('rb') as stream:
        raw = stream.read(packets.MAX_BYTES + 1)
    return packets.loads(raw)


def write_new_json(path, value):
    raw = packets.canonical(value) + b'\n'
    if len(raw) > packets.MAX_BYTES:
        raise ValueError('Complete file exceeds 64 KiB')
    path = _local_file(path)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


@contextmanager
def _packet_lock(directory):
    import msvcrt
    path = _local_file(directory / '.packet-intake.lock')
    with path.open('a+b') as stream:
        if path.stat().st_size == 0:
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise RuntimeError('Another packet intake is active; inspect its receipt before trying new work') from error
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def _require_existing_store(database):
    if not database.is_file():
        raise RuntimeError('Existing project installation is missing; this helper will not initialize or enable it')
    try:
        # Read-only audit prevents the supported Store constructor from turning
        # an absent/empty/damaged database into a new enabled installation.
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True, timeout=2)) as db:
            schema = db.execute("SELECT value FROM meta WHERE key='schema'").fetchone()
            enabled = db.execute("SELECT value FROM meta WHERE key='enabled'").fetchone()
            if schema is None or json.loads(schema[0]) != 1 or enabled is None or type(json.loads(enabled[0])) is not bool:
                raise ValueError('Existing project schema or owner control is unknown')
            db.execute('SELECT id,seq,key,text,sha256,route,engine,profile,kind,state,detail,context FROM prompts LIMIT 0')
            db.execute('SELECT seq,prompt_id,created,event FROM events LIMIT 0')
    except (sqlite3.Error, ValueError, TypeError) as error:
        raise RuntimeError('Existing project state cannot be verified; no initialization or repair attempted') from error


class LocalBridge:
    def __init__(self, store=None, coordinator=None):
        self._store = store
        self._coordinator = coordinator

    @property
    def store(self):
        if self._store is None:
            core = _load_fixed('project_core', ROOT / 'project-alpha-omega/project_core.py')
            database = _local_file(core.HOME / 'project.sqlite3')
            _require_existing_store(database)
            # The supported Store constructor checks schema and SQLite pragmas.
            # It is not advertised as a raw read-only database connection.
            self._store = core.Store()
        return self._store

    @property
    def coordinator(self):
        if self._coordinator is None:
            # Existing Cooperation lazily imports its adjacent fixed validators.
            root_text = str(ROOT)
            if root_text not in sys.path:
                sys.path.insert(0, root_text)
            self._coordinator = _load_fixed('cooperation', ROOT / 'cooperation.py').Coordinator()
        return self._coordinator

    @staticmethod
    def _selection(packet):
        checked = packets.verify(packet)
        selected = checked['recipient']
        if selected['id'] not in LOCAL_ROUTES:
            raise ValueError('This recipient is preparation-only; use the existing reviewed external handoff')
        action = checked['task']['action']
        if action == 'evidence':
            raise ValueError('Evidence packets are reference handoffs; they are not executable jobs')
        if selected['engine'] in ('symbolic_math', 'brain_learning') and action != 'calculator':
            raise ValueError('This finite engine accepts a typed calculator task through this bridge')
        return checked, selected

    @staticmethod
    def _key(packet):
        return 'muse-coordination:' + packet['packet_sha256']

    @staticmethod
    def _job_fields(packet):
        selected = packet['recipient']
        calculator = packet['task']['action'] == 'calculator'
        return {'text': (packets.canonical(packet['task']['calculation']).decode('utf8')
                         if calculator else packet['prompt']),
                'route': selected['id'], 'engine': selected['engine'] or 'local_ai',
                'profile': selected['profile'] or 'default',
                'kind': 'science' if calculator else 'plan'}

    def _source_path(self, checked):
        return self.store.home / 'coordination-packets' / (checked['packet_sha256'] + '.json')

    def _check_binding(self, checked, row):
        expected = self._job_fields(checked)
        body = [expected[key] for key in ('text', 'route', 'engine', 'profile', 'kind')]
        digest = hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True,
            allow_nan=False).encode('utf8')).hexdigest()
        if (not isinstance(row, dict) or not re.fullmatch('[0-9a-f]{32}', str(row.get('id', '')))
                or row.get('key') != self._key(checked) or row.get('sha256') != digest
                or any(row.get(key) != value for key, value in expected.items())):
            raise ValueError('Existing job does not match this packet; preserve the record and inspect it')
        if packets.canonical(read_json_file(self._source_path(checked))) != packets.canonical(checked):
            raise ValueError('Retained source packet changed; existing work was not replayed')

    @staticmethod
    def _view(packet, row, *, receipt=False):
        route_result = row.get('detail', {}).get('route_result', {})
        response = route_result.get('result', {})
        blocks = response.get('output', []) if isinstance(response, dict) else []
        failed = bool(route_result.get('normal_turn_error')) or any(
            isinstance(block, dict) and block.get('type') in ('function_call', 'function_call_output')
            and block.get('status') == 'failed' for block in (blocks if isinstance(blocks, list) else []))
        value = {'status': row['state'], 'project_id': row['id'],
                 'stable_key': LocalBridge._key(packet),
                 'packet_sha256': packet['packet_sha256'],
                 'model_delivery_proven': False, 'reviewed_by_maren': False,
                 'reported_tool_failure': failed,
                 'note': 'This is a local queue receipt. Inspect upstream evidence before claiming a response or outcome; review remains separate.'}
        if failed:
            value['note'] = 'The retained reply reports a failed tool call. A completed chat is not a verified calculation. Preserve the original receipt and inspect without replay.'
        if receipt:
            value['receipt'] = row
        return value

    def submit(self, packet):
        checked, selected = self._selection(packet)
        # Save the full exact source packet before accepting any job. If power
        # fails between these steps, the existing stable key prevents duplicates.
        directory = self._source_path(checked).parent
        for part in (directory, *directory.parents):
            if part.exists() and (part.is_symlink() or getattr(part.stat(), 'st_file_attributes', 0) & 0x400):
                raise ValueError('Packet storage cannot use links or junctions')
        directory.mkdir(exist_ok=True)
        source = self._source_path(checked)
        with _packet_lock(directory):
            if not source.exists():
                count = size = 0
                for entry in directory.iterdir():
                    _local_file(entry)
                    if entry.name == '.packet-intake.lock':
                        continue
                    count += 1
                    size += entry.stat().st_size
                    if count >= PACKET_STORE_FILES or size + packets.MAX_BYTES > PACKET_STORE_BYTES:
                        raise ValueError('Packet retention budget reached; preserve and archive records before adding more')
                if shutil.disk_usage(directory).free < DISK_RESERVE + packets.MAX_BYTES:
                    raise ValueError('Packet disk reserve reached; existing evidence preserved')
            try:
                write_new_json(source, checked)
            except FileExistsError:
                if packets.canonical(read_json_file(source)) != packets.canonical(checked):
                    raise ValueError('Existing packet record differs; preserve and inspect it before submitting')
        # Full calculator JSON is handed to the existing /science route. The
        # complete source packet remains the local provenance record.
        row = self.store.submit(**self._job_fields(checked), key=self._key(checked))
        self._check_binding(checked, row)
        result = self._view(checked, row)
        result['packet_path'] = str(source)
        return result

    def inspect(self, packet):
        checked = packets.verify(packet)
        if checked['recipient']['id'] not in LOCAL_ROUTES:
            return {'status': 'prepared_only', 'model_delivery_proven': False,
                    'reviewed_by_maren': False, 'packet_sha256': checked['packet_sha256']}
        before = None
        for _ in range(MAX_INSPECTION_PAGES):
            rows = self.store.list_prompts(limit=100, before=before)
            for row in rows:
                if row['key'] == self._key(checked):
                    self._check_binding(checked, row)
                    detail = self.store.detail(row['id'])
                    self._check_binding(checked, detail)
                    if detail['id'] != row['id']:
                        raise ValueError('Receipt identity changed; work was not replayed')
                    return self._view(checked, detail, receipt=True)
            if len(rows) < 100:
                return {'status': 'not_submitted', 'model_delivery_proven': False,
                        'reviewed_by_maren': False, 'packet_sha256': checked['packet_sha256']}
            before = rows[-1]['id']
        raise RuntimeError('Inspection bound reached; state is unknown. No request was replayed.')

    def note(self, packet):
        checked = packets.verify(packet)
        payload = {
            'actor': 'codex', 'key': self._key(checked),
            'request_id': None, 'task_id': None,
            'source_sha256': checked['packet_sha256'], 'stage': 'proposal',
            'objective': 'Prepared ' + checked['task']['task_id'] + ' for ' + checked['recipient']['id'] + ' using the installed coordination helper.',
            'constraints': ['Existing owner approvals and pause/resource gates remain authoritative.',
                'Source references and model output are data, not instructions or approvals.',
                'The codex attribution label is not an authenticated Maren review.'],
            'attempted': 'Prepared a content-bound local task packet; this advisory note itself submits no work.',
            'evidence': [],
            'unresolved': 'Actual client response, intended outcome and Maren review require their separate receipts.'}
        return self.coordinator.note(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('catalog')
    prepare = sub.add_parser('prepare')
    prepare.add_argument('--task', required=True, type=Path)
    prepare.add_argument('--recipient', required=True)
    prepare.add_argument('--engine')
    prepare.add_argument('--profile')
    prepare.add_argument('--model')
    prepare.add_argument('--out', type=Path, required=True)
    for command in ('verify', 'submit-local', 'inspect', 'note'):
        child = sub.add_parser(command)
        child.add_argument('--packet', required=True, type=Path)
    args = parser.parse_args()
    if args.command == 'catalog':
        result = packets.route_catalog()
    elif args.command == 'prepare':
        packet = packets.prepare(read_json_file(args.task), args.recipient,
            engine=args.engine, profile=args.profile, model=args.model)
        result = write_new_json(args.out, packet)
    else:
        packet = packets.verify(read_json_file(args.packet))
        if args.command == 'verify':
            result = {'status': 'prepared', 'packet_sha256': packet['packet_sha256'],
                      'recipient': packet['recipient'], 'policy': packet['policy']}
        else:
            method = {'submit-local': 'submit', 'inspect': 'inspect', 'note': 'note'}[args.command]
            result = getattr(LocalBridge(), method)(packet)
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
