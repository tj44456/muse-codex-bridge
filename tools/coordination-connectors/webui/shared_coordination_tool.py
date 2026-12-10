"""
title: Shared Assistant Coordination
author: Local owner integration
description: Bounded local task coordination with authenticated owner and model-profile binding.
required_open_webui_version: 0.6.0
version: 1.0.0
license: MIT
"""
from __future__ import annotations
import asyncio
import hashlib
import importlib.util
import json
from pathlib import Path

_CLIENT = Path(r'F:\logic-theorist\execution-kiosk-agents\coordination-connectors-20261210\coordination_client.py')
_BINDING = Path(r'F:\ExecutionKiosk\Integrations\CoordinationConnectors\webui\owner-binding.json')
_PROFILES = {'qwen3-4b-instruct-2507': 'webui-qwen',
             'ai-training-helper-local': 'webui-helper'}
_MAX_INPUT, _MAX_OUTPUT = 65536, 262144


def _read(path, maximum):
    if any(p.is_symlink() or getattr(p.stat(), 'st_file_attributes', 0) & 0x400
           for p in (path, *path.parents) if p.exists()):
        raise ValueError('Redirected local integration path refused')
    with path.open('rb') as stream:
        raw = stream.read(maximum + 1)
    if not raw or len(raw) > maximum:
        raise ValueError('Local integration file size invalid')
    return raw


def _json(raw, maximum):
    if type(raw) is not str or not 0 < len(raw.encode('utf8')) <= maximum:
        raise ValueError('Use one complete bounded JSON object')
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError('Duplicate JSON key')
            out[key] = value
        return out
    def invalid(_):
        raise ValueError('Finite JSON required')
    value = json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)
    count = 0
    def visit(item, depth=0):
        nonlocal count
        count += 1
        if depth > 20 or count > 8192:
            raise ValueError('JSON structure bound exceeded')
        if isinstance(item, dict):
            for key, child in item.items():
                if key.startswith('__'):
                    raise ValueError('Reserved identity fields are never task arguments')
                visit(child, depth + 1)
        elif isinstance(item, list):
            for child in item:
                visit(child, depth + 1)
    visit(value)
    if type(value) is not dict:
        raise ValueError('JSON object required')
    return value


def _context(user, model, metadata):
    binding = _json(_read(_BINDING, 4096).decode('utf8'), 4096)
    if set(binding) != {'version', 'owner_id', 'client_sha256'} or binding['version'] != 1:
        raise ValueError('Reviewed owner binding required')
    owner = binding['owner_id']
    if type(owner) is not str or not owner or len(owner) > 256:
        raise ValueError('Owner identity unavailable')
    if (type(user) is not dict or user.get('role') != 'admin' or user.get('id') != owner
            or type(metadata) is not dict or metadata.get('user_id') != owner
            or type(model) is not dict or model.get('id') not in _PROFILES):
        raise ValueError('Authenticated owner and supported model context required')
    original = metadata.get('model_id')
    if original not in _PROFILES:
        raise ValueError('Unsupported original model profile')
    original_model = metadata.get('model')
    if type(original_model) is not dict or original_model.get('id') != original:
        raise ValueError('Original server model context mismatch')
    # __model__ may be the configured task model. The original model_id is
    # constructed by Open WebUI's authenticated server middleware, not a tool arg.
    raw = _read(_CLIENT, 131072)
    if hashlib.sha256(raw).hexdigest() != binding['client_sha256']:
        raise ValueError('Fixed local coordination client changed')
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader('_fixed_webui_coordination_client', loader=None))
    module.__file__ = str(_CLIENT)
    exec(compile(raw, str(_CLIENT), 'exec'), module.__dict__)
    return _PROFILES[original], module


class Tools:
    async def shared_coordination(self, request_json: str, __user__: dict = None,
                                  __model__: dict = None, __metadata__: dict = None) -> dict:
        """Call the bounded local shared-board protocol. Start with {"action":"catalog"};
        submit only supported typed work and inspect the same stable key after
        uncertainty. Accepted/queued is not completed. No external providers,
        arbitrary commands, permission changes, or model-supplied caller names.
        :param request_json: One complete JSON request using the installed catalog.
        """
        try:
            request = _json(request_json, _MAX_INPUT)
            caller, client = _context(__user__, __model__, __metadata__)
        except Exception:
            return {'ok': False, 'status': 'rejected',
                    'detail': 'Valid bounded request and authenticated installed owner/model context required.',
                    'automatic_replay_allowed': False}
        try:
            answer = await asyncio.to_thread(client.call, caller, request)
            encoded = json.dumps(answer, ensure_ascii=True, allow_nan=False)
            if len(encoded.encode('ascii')) > _MAX_OUTPUT:
                raise ValueError('Response exceeds bound')
            request_hash = hashlib.sha256(json.dumps(request, allow_nan=False, ensure_ascii=True, separators=(',', ':')).encode('ascii')).hexdigest()
            if (type(answer) is not dict or set(answer) != {'ok', 'caller', 'input_sha256', 'result'}
                    or answer['ok'] is not True or answer['caller'] != caller
                    or answer['input_sha256'] != request_hash
                    or type(answer['result']) is not dict):
                raise ValueError('Matching local acknowledgement required')
            return answer
        except Exception:
            return {'ok': False, 'status': 'inspection_required',
                    'detail': 'Local acknowledgement unavailable. Inspect the same caller/key; never replay with a new key.',
                    'automatic_replay_allowed': False}
