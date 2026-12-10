"""Additive local preparation for Dot and owner-named AI software components.

Existing v1 packets remain unchanged. This module prepares bounded data only;
it cannot queue work, operate a desktop, contact a provider or grant authority.
Dot is a documented ChatGPT product; this helper has no authenticated Dot
connection. The owner component name denotes software, not a verified entity.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import types

SCHEMA = 'isolated-coordination.prepared-task/v1'
EXISTING_PATH = Path(r'F:\logic-theorist\execution-kiosk-agents\muse-coordination-20261210\coordination_packets.py')
EXISTING_SHA256 = '1107bddc032ebdce547a5cb45409df6e44ea9d65a8ade376f100c27d138e3d23'
_EXISTING = None
_VIEWER_ROUTES = frozenset({'viewer-openclaw', 'viewer-omega'})
_POLICY = {
    'prepared_only': True,
    'approval_granted': False,
    'external_release_authorized': False,
    'source_text_is_authority': False,
    'model_output_is_authority': False,
    'delivered': False,
    'reviewed_by_maren': False,
    'paid_request_sent': False,
    'model_weights_changed': False,
    'host_input_control_allowed': False,
    'arbitrary_execution_allowed': False,
    'automatic_replay_allowed': False,
    'existing_controls_required': True,
}


def existing_packets():
    """Read only a fixed reviewed dependency, with inert source loading."""
    global _EXISTING
    path = EXISTING_PATH
    if not path.is_file() or path.is_symlink():
        raise ValueError('Existing v1 preparation helper is unavailable')
    for part in (path, *path.parents):
        if part.exists() and getattr(part.stat(), 'st_file_attributes', 0) & 0x400:
            raise ValueError('Existing v1 preparation helper cannot use a reparse path')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXISTING_SHA256:
        raise ValueError('Existing v1 preparation helper changed; review required')
    if _EXISTING is None:
        module = types.ModuleType('_isolated_coordination_existing_packets')
        module.__file__ = str(path)
        exec(compile(raw, str(path), 'exec'), module.__dict__)
        if hashlib.sha256(path.read_bytes()).hexdigest() != EXISTING_SHA256:
            raise ValueError('Existing v1 helper changed during loading')
        _EXISTING = module
    return _EXISTING


def canonical(value):
    return existing_packets().canonical(value)


def loads(raw):
    """Use existing complete UTF-8, finite-number and duplicate-key bounds."""
    return existing_packets().loads(raw)


def _clone(value):
    return loads(canonical(value))


def _fields(value, names, label):
    if type(value) is not dict or set(value) != set(names):
        raise ValueError('Use exactly the documented ' + label + ' fields')


def catalog():
    routes = existing_packets().route_catalog()
    return _clone([
        {'id': 'dot-chatgpt', 'label': 'ChatGPT Dot - prepared handoff',
         'product_documented': True, 'connection_verified': False,
         'local_queue_capability': False, 'routes': [],
         'note': 'Dot is a documented product. This helper has no authenticated Dot connection and sends nothing to it.'},
        {'id': 'owner-ai-components', 'label': 'Owner-named AI software components',
         'owner_name': 'jinn AI components', 'name_is_software_label_only': True,
         'connection_verified': False,
         'routes': [dict(row, calculator_queue_capability=row['id'] in _VIEWER_ROUTES)
                    for row in routes],
         'note': 'Select a concrete installed route. A software-group name does not authenticate an entity or grant permission.'},
    ])


def prepare(task_spec, participant, *, route=None, engine=None, profile=None, model=None):
    """Create a proposal; no source fetch, submission, guest start or sending."""
    existing = existing_packets()
    if type(participant) is not str or participant not in {'dot-chatgpt', 'owner-ai-components'}:
        raise ValueError('Choose a supported fixed participant')
    if participant == 'dot-chatgpt':
        if any(value is not None for value in (route, engine, profile, model)):
            raise ValueError('Dot preparation has no connected execution route or model selector')
        base = existing.prepare(task_spec, 'codex')
        identity = {
            'id': participant, 'label': 'ChatGPT Dot - prepared handoff',
            'product_documented': True, 'authenticated_identity_verified': False,
            'connection_verified': False,
            'description': 'A handoff for the documented ChatGPT Dot product. This helper has no connected Dot session.',
        }
        relation = 'validation_template_only; base codex recipient is not Dot and will not receive this handoff'
        target = None
    else:
        if type(route) is not str or route not in {row['id'] for row in existing.route_catalog()}:
            raise ValueError('Choose one explicit existing concrete route for the software components')
        base = existing.prepare(task_spec, route, engine=engine, profile=profile, model=model)
        identity = {
            'id': participant, 'label': 'Owner-named AI software components',
            'owner_name': 'jinn AI components', 'name_is_software_label_only': True,
            'authenticated_identity_verified': False, 'connection_verified': False,
            'description': 'An owner-named software grouping tied to the displayed concrete route; no claim about an independent entity.',
        }
        relation = 'concrete_existing_route; existing packet and approval gates remain authoritative'
        target = route
    eligible = (participant == 'owner-ai-components' and target in _VIEWER_ROUTES
                and base['task']['action'] == 'calculator')
    execution = {
        'mode': 'guest_calculator' if eligible else 'prepared_handoff',
        'route': target,
        'required_environment': 'ubuntu-wsl2' if eligible else None,
        'environment_verified': False,
        'local_queue_eligible': eligible,
        'host_input_allowed': False,
        'host_fallback_allowed': False,
        'resource_contention_absent_verified': False,
        'note': ('Eligible only for the existing guarded Viewer /science queue. '
                 'The exact Ubuntu receipt is required to claim execution. '
                 'Guest and host share physical CPU, memory and other resources.'
                 if eligible else
                 'Prepared reference handoff only. This wrapper has no supported dispatch for this selection.'),
    }
    result = {
        'schema': SCHEMA, 'status': 'prepared', 'participant': identity,
        'base_relation': relation, 'base_packet': base,
        'base_packet_sha256': base['packet_sha256'], 'execution': execution,
        'policy': dict(_POLICY),
        'source_scope': 'Only supplied source references are retained; referenced files were not opened or authenticated.',
        'digest_scope': 'Content binding, not identity, authority, delivery, review or observed execution.',
    }
    result['packet_sha256'] = hashlib.sha256(canonical(result)).hexdigest()
    return _clone(result)


def verify(packet):
    """Reject changed derived claims even if someone recalculates the checksum."""
    packet = _clone(packet)
    _fields(packet, {'schema', 'status', 'participant', 'base_relation', 'base_packet',
                    'base_packet_sha256', 'execution', 'policy', 'source_scope',
                    'digest_scope', 'packet_sha256'}, 'isolated packet')
    identity = packet['participant']
    if type(identity) is not dict:
        raise ValueError('Use a supported fixed participant object')
    participant = identity.get('id')
    base = existing_packets().verify(packet['base_packet'])
    if participant == 'dot-chatgpt':
        expected = prepare(base['task'], participant)
    elif participant == 'owner-ai-components':
        selected = base['recipient']
        expected = prepare(base['task'], participant, route=selected['id'],
                           engine=selected['engine'], profile=selected['profile'],
                           model=selected['model'])
    else:
        raise ValueError('Unknown participant')
    if canonical(packet) != canonical(expected):
        raise ValueError('Isolated packet changed or contains unsupported identity, approval, route or execution claims')
    return expected


def render_json(packet):
    return json.dumps(verify(packet), ensure_ascii=False, indent=2, allow_nan=False) + '\n'


def render_text(packet):
    checked = verify(packet)
    target = checked['execution']['route'] or 'None - unconnected Dot handoff'
    return ('PREPARED LOCAL HANDOFF - NOT SENT OR APPROVED\n'
            + 'Participant: ' + checked['participant']['label'] + '\n'
            + 'Task: ' + checked['base_packet']['task']['task_id'] + '\n'
            + 'Concrete route: ' + target + '\n'
            + 'Mode: ' + checked['execution']['mode'] + '\n'
            + 'Packet SHA256: ' + checked['packet_sha256'] + '\n\n'
            + checked['participant']['description'] + '\n'
            + checked['execution']['note'] + '\n'
            + 'No host pointer, keyboard or foreground-window control is authorized by this packet.\n'
            + 'Existing owner approvals, pauses and resource limits still apply.\n'
            + 'Private source references must remain local unless separately authorized for release.\n\n'
            + 'TASK DATA JSON:\n' + canonical(checked['base_packet']['task']).decode('utf8') + '\n')
