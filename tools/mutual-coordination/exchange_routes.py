"""Additive adapters: exact existing packets, normal local intake, no external sender."""
from __future__ import annotations
import builtins
import hashlib
from pathlib import Path
import types

ROOT = Path(r'F:\logic-theorist\execution-kiosk-agents')
SOURCES = {
    'coordination_packets': ('muse-coordination-20261210/coordination_packets.py', '1107bddc032ebdce547a5cb45409df6e44ea9d65a8ade376f100c27d138e3d23'),
    'coordination_bridge': ('muse-coordination-20261210/coordination_bridge.py', '632bf1e0dc869f476341aa0ba7cd338aada9d29b675db21afa75b5f943ae9ab4'),
    'isolated_packets': ('isolated-coordination-20261210/isolated_packets.py', '88fec63290c086341f50130c280cdb862f4c9d5134619afec15ee31979e4ce89'),
    'isolated_bridge': ('isolated-coordination-20261210/isolated_bridge.py', '27c30f37f409fee1ed4b35562d1e320e07cef3c89a57f93c38a10ebd95dd8381'),
}
LOCAL = frozenset({'viewer-openclaw', 'viewer-omega', 'webui-qwen', 'webui-helper'})
EXTERNAL = frozenset({'dot-chatgpt', 'muse-web', 'muse-extension', 'merlin-web', 'merlin-extension', 'codex'})
_CACHE = {}


def _load(name):
    relative, expected = SOURCES[name]
    path = ROOT / relative
    if not path.is_file() or any(p.exists() and (p.is_symlink() or getattr(p.stat(), 'st_file_attributes', 0) & 0x400) for p in (path, *path.parents)):
        raise ValueError('Fixed adapter source is unavailable or redirected')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('Fixed adapter source changed; review required')
    if name not in _CACHE:
        def imports(target, globals=None, locals=None, fromlist=(), level=0):
            return _load(target) if not level and target in SOURCES else builtins.__import__(target, globals, locals, fromlist, level)
        module = types.ModuleType('_mutual_existing_' + name)
        module.__file__ = str(path)
        module.__dict__['__builtins__'] = dict(vars(builtins), __import__=imports)
        exec(compile(raw, str(path), 'exec'), module.__dict__)
        if path.read_bytes() != raw:
            raise ValueError('Fixed source changed during loading')
        _CACHE[name] = module
    return _CACHE[name]


def build_packet(task, recipient, *, route=None, engine=None, profile=None, model=None):
    if recipient in ('dot-chatgpt', 'owner-ai-components'):
        return _load('isolated_packets').prepare(task, recipient, route=route, engine=engine, profile=profile, model=model)
    if route is not None:
        raise ValueError('Only the owner software group selects a separate concrete route')
    return _load('coordination_packets').prepare(task, recipient, engine=engine, profile=profile, model=model)


def read_json_file(path):
    return _load('coordination_bridge').read_json_file(Path(path))


def write_new_json(path, value):
    return _load('coordination_bridge').write_new_json(Path(path), value)


def verify_webui_receipt(row, request):
    """Verify retained actual normal tool output; no GET, inference, or resubmission."""
    prepared = _load('coordination_packets')
    science, adapters = prepared._load('science_workflow'), prepared._load('adapters')
    request = science.validate_request(request)
    def need(value):
        if not value:
            raise ValueError('Exact completed WebUI calculator evidence is unavailable')
    need(type(row) is dict and row.get('state') == 'response_received' and row.get('kind') == 'science'
         and row.get('route') in adapters.MODELS and row.get('text') == prepared.canonical(request).decode('utf8'))
    events = row.get('adapter_events', [])
    need(type(events) is list and all(type(x) is dict and x.get('job_id') == row.get('id')
         and x.get('route') == row['route'] and x.get('automatic_replay_allowed') is False for x in events))
    intents = [x for x in events if x.get('phase') == 'webui_completion_intent']
    need(len(intents) == 1)
    intent = intents[0]
    need(intent.get('model') == adapters.MODELS[row['route']]
         and adapters.CHAT.fullmatch(str(intent.get('chat_id', '')))
         and adapters.CHAT.fullmatch(str(intent.get('assistant_message_id', ''))))
    observed = row.get('detail', {}).get('route_result', {})
    answer = observed.get('result', {})
    need(observed.get('state') == 'response_received' and not observed.get('normal_turn_error')
         and answer.get('id') == intent['assistant_message_id'] and answer.get('role') == 'assistant'
         and answer.get('model') == intent['model'] and answer.get('done') is True and answer.get('error') is None
         and observed.get('response_sha256') == adapters.digest(answer))
    output = answer.get('output')
    need(type(output) is list and all(type(x) is dict for x in output))
    calls = [x for x in output if x.get('type') == 'function_call']
    replies = [x for x in output if x.get('type') == 'function_call_output']
    need(len(calls) == len(replies) == 1)
    call, reply = calls[0], replies[0]
    need(call.get('name') == 'shared_calculation' and call.get('tool_id') == adapters.TOOL
         and type(call.get('call_id')) is str and 0 < len(call['call_id']) <= 256
         and call['call_id'] == reply.get('call_id') and call.get('status') == reply.get('status') == 'completed')
    args = prepared.loads(call['arguments'].encode('utf8'))
    need(type(args) is dict and set(args) == {'request_json'} and type(args['request_json']) is str
         and prepared.loads(args['request_json'].encode('utf8')) == request)
    chunks = reply.get('output')
    need(type(chunks) is list and len(chunks) == 1 and chunks[0].get('type') == 'input_text')
    tool = prepared.loads(chunks[0]['text'].encode('utf8'))
    need(type(tool) is dict and tool.get('ok') is True and tool.get('caller') == 'local_ai'
         and tool.get('execution_environment') == 'ubuntu-wsl2' and tool.get('input_sha256') == science.digest(request)
         and all(tool.get(k) is False for k in ('model_inference_used', 'external_change_applied',
                 'physical_outcome_established', 'automatic_external_submission')))
    report = tool.get('result')
    need(type(report) is dict and tool.get('result_sha256') == science.digest(report)
         and prepared.canonical(report) == prepared.canonical(science.analyze(request)))
    return {'status': 'observed_tool_computation', 'execution_environment': 'ubuntu-wsl2',
            'tool_call_id': call['call_id'], 'input_sha256': tool['input_sha256'],
            'result_sha256': tool['result_sha256'], 'report': report,
            'same_implementation_recheck_passed': True, 'independent_mathematics_checked_here': False,
            'physical_application_verified': False, 'model_training_performed': False}


class ExistingRoutes:
    """Optional injected bridges are for isolated tests; production uses fixed classes."""
    def __init__(self, local_bridge=None, isolated_bridge=None):
        self.local_bridge, self.isolated_bridge = local_bridge, isolated_bridge

    build_packet = staticmethod(build_packet)

    @staticmethod
    def validate(packet):
        if type(packet) is not dict:
            raise ValueError('Complete existing prepared packet required')
        schema = packet.get('schema')
        if schema == 'muse-coordination.prepared-task/v1':
            return _load('coordination_packets').verify(packet)
        if schema == 'isolated-coordination.prepared-task/v1':
            return _load('isolated_packets').verify(packet)
        raise ValueError('Unsupported prepared packet schema')

    def recipient(self, packet):
        checked = self.validate(packet)
        if 'base_packet' in checked:
            return checked['execution']['route'] or 'dot-chatgpt'
        return checked['recipient']['id']

    @staticmethod
    def catalog():
        rows = _load('coordination_packets').route_catalog()
        for row in rows:
            row.update(connection_tested_here=False, host_input_control=False,
                       delivery='existing_local_queue' if row['id'] in LOCAL else 'external_connection_required')
            if row['id'].startswith('viewer-'):
                row['selections'] = [{'engine': e, 'profile': p} for e in row['engines'] for p in row['profiles']]
        rows.extend([{'id': 'dot-chatgpt', 'delivery': 'external_connection_required', 'connection_tested_here': False},
                     {'id': 'owner-ai-components', 'delivery': 'explicit_concrete_route_required', 'connection_tested_here': False}])
        return rows

    def _target(self, packet):
        checked = self.validate(packet)
        route = self.recipient(checked)
        if route in EXTERNAL:
            return None, checked
        if route not in LOCAL:
            raise ValueError('No supported local route')
        base = checked.get('base_packet', checked)
        action = base['task']['action']
        if action == 'evidence':
            raise ValueError('Evidence handoff is reference data, not an executable job')
        if route.startswith('viewer-') and action == 'calculator':
            selected = base['recipient']
            wrapped = checked if 'base_packet' in checked else build_packet(base['task'], 'owner-ai-components',
                route=route, engine=selected['engine'], profile=selected['profile'])
            bridge = self.isolated_bridge
            if bridge is None:
                bridge = _load('isolated_bridge').IsolatedBridge()
            bridge._selection(wrapped)
            return bridge, wrapped
        bridge = self.local_bridge
        if bridge is None:
            bridge = _load('coordination_bridge').LocalBridge()
        bridge._selection(base)
        return bridge, base

    def _external(self, packet):
        return {'status': 'external_connection_required', 'state': 'external_connection_required',
                'recipient': self.recipient(packet), 'submitted': False, 'observed_success': False,
                'guest_execution_observed': False, 'model_training_performed': False,
                'note': 'Prepared locally only; this adapter has no authenticated sender for this recipient.'}

    def submit(self, packet):
        bridge, checked = self._target(packet)
        return bridge.submit(checked) if bridge is not None else self._external(checked)

    def inspect(self, packet):
        bridge, checked = self._target(packet)
        if bridge is None:
            return self._external(checked)
        result = bridge.inspect(checked)
        if type(result) is not dict or type(result.get('status')) is not str:
            raise ValueError('Existing adapter did not return a usable observation')
        observed = result.get('status') == 'response_received'
        failed = result.get('reported_tool_failure') is True or result['status'] in {'failed', 'blocked', 'cancelled'}
        guest = observed and not failed and result.get('guest_execution_observed') is True
        base = checked.get('base_packet', checked)
        tool = False
        if observed and not failed and self.recipient(checked).startswith('webui-') and base['task']['action'] == 'calculator':
            try:
                result['tool_evidence'] = verify_webui_receipt(result.get('receipt'), base['task']['calculation'])
                tool = True
            except (ValueError, TypeError, KeyError, AttributeError):
                result['tool_evidence'] = {'status': 'unverified', 'note': 'Saved calculator evidence did not verify; no replay.'}
        return {**result, 'status': 'failed' if failed else result['status'],
                'state': 'failed' if failed else result['status'], 'source_status': result['status'],
                'observed_response': observed, 'observed_success': guest or tool, 'terminal_failure': failed,
                'tool_execution_observed': tool,
                'guest_execution_observed': guest, 'model_training_performed': False,
                'physical_application_verified': False, 'reviewed_by_maren': False}
