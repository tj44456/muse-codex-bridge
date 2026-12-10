"""Explicit Omega caller companion for the separately installed Execution Kiosk.

This module does not import, repair, run, or infer agents from the original
ETERNAL_TRUTH_CAUSATION_IMPLEMENTATION.py. It submits one typed request through
the fixed bridge. Current kiosk switches and the omega pairing still apply.
"""
from __future__ import annotations

import argparse
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

__version__ = '0.2.1'
PYTHON = r"C:\Python314\python.exe" if os.name == "nt" else "/mnt/c/Python314/python.exe"
BRIDGE = r"F:\logic-theorist\execution-kiosk-agents\bridge.py"
TRAINING_HELPER = r"F:\logic-theorist\execution-kiosk-agents\training_helper_link.py"
MAX_REQUEST_BYTES = 65536
MAX_RESPONSE_BYTES = 1024 * 1024
TIMEOUT_SECONDS = 40
KINDS = frozenset({
    "capabilities", "message", "memory", "task", "telemetry", "vm", "result",
    "work", "cancel", "source", "generation", "training_helper", "science",
})
_SCIENCE_MODULE = None
_QUEUE_MODULE = None
_COMPANION_MODULE = None

def _companion_core():
    global _COMPANION_MODULE
    if _COMPANION_MODULE is None:
        path=(Path(r'F:\logic-theorist\execution-kiosk-agents\companion_context.py')
              if os.name=='nt' else Path('/mnt/f/logic-theorist/execution-kiosk-agents/companion_context.py'))
        if path.is_symlink():raise KioskError('The fixed companion source cannot be linked')
        spec=importlib.util.spec_from_file_location('_omega_fixed_companion_context',path)
        if spec is None or spec.loader is None:raise KioskError('Companion context is unavailable')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        _COMPANION_MODULE=module
    return _COMPANION_MODULE

def _context_hash(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('utf8')).hexdigest()

def _companion_query(value):
    if type(value) is not str or len(value)>256:raise KioskError('Use a companion query of at most 256 characters')
    value.encode('utf8')
    return value

def _queue_core():
    global _QUEUE_MODULE
    if _QUEUE_MODULE is None:
        path = (Path(r'F:\logic-theorist\execution-kiosk-agents\science_queue_adapter.py')
                if os.name == 'nt' else Path('/mnt/f/logic-theorist/execution-kiosk-agents/science_queue_adapter.py'))
        if path.is_symlink():
            raise KioskError('The fixed queue validator cannot be a symbolic link')
        spec = importlib.util.spec_from_file_location('_omega_fixed_queue_validator',path)
        if spec is None or spec.loader is None:
            raise KioskError('The fixed queue validator is unavailable')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        _QUEUE_MODULE=module
    return _QUEUE_MODULE


class KioskError(RuntimeError):
    """A request failed locally or the paired bridge rejected it."""

    def __init__(self, message, *, integration_receipt=None, request_id=None):
        super().__init__(message)
        self.integration_receipt = self._receipt_id(integration_receipt)
        self.request_id = self._receipt_id(request_id)

    @staticmethod
    def _receipt_id(value):
        if type(value) is str and re.fullmatch(r"[a-f0-9]{32}", value):
            return value
        return None


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate JSON field: " + key)
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError("Non-finite JSON numbers are not accepted")


def _parse(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                      parse_constant=_invalid_constant)


def _science_core():
    """Load only the fixed inert scientific validator, never legacy Omega code."""
    global _SCIENCE_MODULE
    if _SCIENCE_MODULE is None:
        path = (Path(r'F:\logic-theorist\execution-kiosk-agents\science_workflow.py')
                if os.name == 'nt' else Path('/mnt/f/logic-theorist/execution-kiosk-agents/science_workflow.py'))
        spec = importlib.util.spec_from_file_location('_omega_fixed_science_workflow', path)
        if spec is None or spec.loader is None:
            raise KioskError('The fixed scientific validator is unavailable')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _SCIENCE_MODULE = module
    return _SCIENCE_MODULE


def _science_payload(payload):
    if type(payload) is not dict:
        raise KioskError('Supply one closed scientific action object')
    if payload.get('action') == 'companion_context':
        if set(payload) not in ({'action'},{'action','query'}):
            raise KioskError('Companion context takes action and optional query only')
        _companion_query(payload.get('query',''))
    elif payload.get('action') == 'queue':
        if set(payload) != {'action','command'}:
            raise KioskError('Queue takes action and a closed command')
        _queue_core().validate_request(payload['command'])
    elif payload.get('action') == 'protocol':
        if set(payload) != {'action'}:
            raise KioskError('Science protocol inspection takes action only')
    elif payload.get('action') == 'result':
        if (set(payload) != {'action', 'id'} or type(payload['id']) is not str
                or re.fullmatch('[a-f0-9]{32}', payload['id']) is None):
            raise KioskError('Science result takes only action and the actual saved id')
    elif payload.get('action') == 'analyze':
        if set(payload) != {'action', 'request'}:
            raise KioskError('Science analyze takes only action and one closed typed request')
        try:
            _science_core().validate_request(payload['request'])
        except (ValueError, TypeError, OverflowError, UnicodeError, RecursionError) as error:
            raise KioskError('Scientific input does not match a finite supported method') from error
    else:
        raise KioskError('Only scientific analyze and result are exposed')


def _science_reply(payload, answer):
    if payload.get('action') == 'companion_context':
        fields={'ok','caller','status','query_sha256','snapshot','snapshot_sha256',
                'execution_authority','external_change_applied','automatic_external_submission'}
        if (type(answer) is not dict or set(answer)!=fields or answer.get('ok') is not True
                or answer.get('caller')!='omega' or answer.get('status')!='companion_context'
                or answer.get('query_sha256')!=_context_hash(payload.get('query',''))
                or any(answer.get(k) is not False for k in ('execution_authority','external_change_applied','automatic_external_submission'))):
            raise KioskError('Companion reply does not match the exact caller and query')
        snapshot=_companion_core().validate_snapshot(answer.get('snapshot'))
        if (len(json.dumps(snapshot,ensure_ascii=True,allow_nan=False).encode('utf8'))>16384
                or answer.get('snapshot_sha256')!=_context_hash(snapshot)):
            raise KioskError('Companion context identity or size differs')
        return answer
    if payload.get('action') == 'queue':
        return _queue_core().validate_reply('omega',payload['command'],answer)
    core = _science_core()
    if payload['action'] == 'protocol':
        expected = {'ok','caller','status','protocol','protocol_sha256','examples','examples_sha256',
                    'execution_authority','external_change_applied','automatic_external_submission'}
        if (set(answer) != expected or answer.get('ok') is not True or answer.get('caller') != 'omega'
                or answer.get('status') != 'science_protocol'
                or core.canonical(answer.get('protocol')) != core.canonical(core.shared_protocol())
                or answer.get('protocol_sha256') != core.digest(answer['protocol'])
                or type(answer.get('examples')) is not list or len(answer['examples']) != len(core.shared_core().examples())
                or answer.get('examples_sha256') != core.digest(answer['examples'])
                or any(answer.get(key) is not False for key in ('execution_authority','external_change_applied','automatic_external_submission'))):
            raise KioskError('Science protocol did not match the fixed read-only method')
        for example in answer['examples']:
            if core.validate_request(example)['operation'] != 'shared_verification':
                raise KioskError('Unexpected science protocol example')
        return answer
    fields = {'ok', 'caller', 'status', 'id', 'input_sha256', 'protocol_sha256',
              'result', 'result_sha256', 'execution_environment', 'automatic_replay_allowed'}
    if (set(answer) != fields or answer.get('ok') is not True or answer.get('caller') != 'omega'
            or answer.get('status') != 'scientific_report'
            or type(answer.get('id')) is not str or re.fullmatch('[a-f0-9]{32}', answer['id']) is None
            or type(answer.get('input_sha256')) is not str or re.fullmatch('[a-f0-9]{64}', answer['input_sha256']) is None
            or answer.get('execution_environment') != 'ubuntu-wsl2'
            or answer.get('automatic_replay_allowed') is not False):
        raise KioskError('Scientific reply does not match the paired Omega receipt and Ubuntu route')
    report = answer.get('result')
    if (type(report) is not dict or report.get('status') != 'scientific_report'
            or report.get('report_kind') not in {'molecule_count', 'predictive_check', 'adaptive_clock_study', 'shared_verification'}
            or core.digest(report) != answer.get('result_sha256')
            or report.get('input_sha256') != answer['input_sha256']
            or report.get('protocol_sha256') != answer.get('protocol_sha256')
            or answer.get('protocol_sha256') != core.digest(core.protocol_for({'operation': report.get('report_kind'), 'request': {'operation': report.get('results', {}).get('operation')}}))
            or type(report.get('results')) is not dict
            or any(report.get(key) is not False for key in ('physical_outcome_established',
                'external_change_applied', 'input_provenance_verified', 'general_scientific_discovery'))):
        raise KioskError('Scientific result integrity or supplied-data scope was not confirmed')
    if payload['action'] == 'result':
        if answer['id'] != payload['id']:
            raise KioskError('Scientific result belongs to another receipt')
    else:
        request = core.validate_request(payload['request'])
        protocol = core.protocol_for(request)
        origin = request['provenance']['origin'] if request['operation'] == 'molecule_count' else request['origin']
        if (answer['id'] != core.digest({'agent': 'omega', 'request': request, 'protocol': protocol})[:32]
                or answer['input_sha256'] != core.digest(request)
                or report.get('report_kind') != request['operation']
                or report.get('question') != request['question'] or report.get('data_origin') != origin):
            raise KioskError('Scientific result belongs to other submitted inputs')
    limits = report.get('limitations')
    if (type(limits) is not list or not 1 <= len(limits) <= 16
            or any(type(item) is not str or not item.strip() or len(item) > 1000 for item in limits)):
        raise KioskError('Scientific result has no bounded limitations')
    # Retain negative checks as actual data. A completed computation does not
    # mean its candidate method passed or that a physical wish was achieved.
    return answer


def _encode_request(kind, payload):
    if type(kind) is not str or kind not in KINDS:
        raise KioskError("Use a documented kiosk request kind, source, generation, science or training_helper")
    if type(payload) is not dict:
        raise KioskError("payload must be a JSON object")
    if kind == 'science':
        _science_payload(payload)
    try:
        encoded = json.dumps({"kind": kind, "payload": payload},
                             ensure_ascii=False, allow_nan=False,
                             separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
        raise KioskError("Request must contain finite, UTF-8 JSON data") from exc
    if len(encoded) > MAX_REQUEST_BYTES:
        raise KioskError("Request exceeds 65536 UTF-8 bytes")
    return encoded


def request(kind, payload):
    """Submit exactly once and return the bridge result, or raise KioskError.

    Uses fixed executable/script paths, no shell, and a 40-second deadline.
    A timeout can leave a previously submitted operation running. Do not repeat
    it automatically. Poll a known receipt with kind='result' instead.
    """
    encoded = _encode_request(kind, payload)
    # Additive helper access uses its own fixed adapter. All older requests keep
    # the exact existing bridge route, including an active training run's code.
    target = TRAINING_HELPER if kind == 'training_helper' else BRIDGE
    arguments = [PYTHON, target, "--agent", "omega"]
    options = {}
    if os.name == "nt":
        options["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        completed = subprocess.run(arguments, input=encoded, capture_output=True,
                                   timeout=TIMEOUT_SECONDS, shell=False,
                                   check=False, **options)
    except subprocess.TimeoutExpired as exc:
        raise KioskError(
            "Bridge timed out after 40 seconds. Do not repeat the action "
            "automatically; query its receipt if one is known."
        ) from exc
    except OSError as exc:
        raise KioskError("Could not start the fixed Execution Kiosk bridge") from exc
    if len(completed.stdout) > MAX_RESPONSE_BYTES:
        raise KioskError("Bridge response exceeds the 1 MiB limit")
    try:
        answer = _parse(completed.stdout)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise KioskError("Bridge did not return one valid JSON response") from exc
    if type(answer) is not dict or type(answer.get("ok")) is not bool:
        raise KioskError("Bridge returned an invalid response envelope")
    if not answer["ok"]:
        error = answer.get("error")
        if type(error) is not str or not error.strip():
            error = "Execution Kiosk bridge rejected the request"
        raise KioskError(error,
                         integration_receipt=answer.get("integration_receipt"),
                         request_id=answer.get("request_id"))
    if completed.returncode != 0:
        raise KioskError("Bridge exited unsuccessfully despite its response")
    if kind == 'science':
        return _science_reply(payload, answer)
    if "result" not in answer:
        raise KioskError("Bridge response has no result")
    return answer["result"]


def science(payload):
    """Run one closed finite study or inspect its actual saved receipt.

    analyze takes action/request; result takes action/id and never resubmits
    analysis. Existing Research, task permission and Master gates govern new
    work. Supplied data and synthetic reports are not physical observations,
    verified wish achievement or permission to execute generated text.
    The full hash-bound receipt is returned, including negative method checks.
    """
    return request('science', payload)


def calculation_queue(command):
    """Submit or inspect one bounded pure job; no unknown work is replayed."""
    return science({'action':'queue','command':_queue_core().validate_request(command)})


def companion_context(query=''):
    """Read bounded shared reference notes; cannot create notes or grant authority."""
    return science({'action':'companion_context','query':_companion_query(query)})


def source_index():
    """List reference sources; their contents do not grant execution rights."""
    return request("source", {"operation": "index"})


def read_source(source="drive-wishes", offset=0, limit=4000):
    """Read a bounded reference slice, with at most 4096 characters per call."""
    if type(source) is not str or not source:
        raise KioskError("source must be a nonblank registered source name")
    if type(offset) is not int or offset < 0:
        raise KioskError("offset must be a nonnegative integer")
    if type(limit) is not int or not 1 <= limit <= 4096:
        raise KioskError("limit must be between 1 and 4096 characters")
    return request("source", {"operation": "read", "source": source,
                               "offset": offset, "limit": limit})


def search_source(source, query, limit=5):
    """Search only an owner-registered data reference; this executes no text."""
    if type(source) is not str or not 1 <= len(source) <= 80:
        raise KioskError("Use an owner-registered source name of at most 80 characters")
    if type(query) is not str or not query.strip() or len(query) > 100:
        raise KioskError("Use a nonblank query of at most 100 characters")
    if type(limit) is not int or not 1 <= limit <= 10:
        raise KioskError("Search limit must be between 1 and 10")
    return request("source", {"operation": "search", "source": source,
                              "query": query, "limit": limit})


def generation(payload):
    """Start/control one finite persisted generation job via the paired bridge.

    start requires explicit goal, registered source slice, mode, trial bound and
    mode-specific cases or vectors. The engine validates all fields. A returned
    job id is not completion: poll status with that id. OFF/epoch/revocation
    gates remain authoritative. No code string, document wish or model draft is
    executed as arbitrary Python; measured results do not establish broader
    wishes, general self-improvement, consciousness or physical outcomes.
    """
    return request("generation", payload)


def training_helper(payload):
    """Inspect helper status/context or suggest ONE source-bound practice input.

    The caller is always omega at the paired fixed bridge. Only status, context
    and submit_practice actions are exposed. A practice submission supplies a
    closed mathematical input and stable idempotency key, never a teacher
    answer, code, permissions or owner controls. Acceptance queues practice for
    later checked training; this call does not start training or publish models.
    After an uncertain return keep the same key and inspect saved records;
    never automatically resend the submission.
    """
    return request("training_helper", payload)


def _read_request(stream):
    raw = stream.read(MAX_REQUEST_BYTES + 1)
    if len(raw) > MAX_REQUEST_BYTES:
        raise KioskError("Request exceeds 65536 UTF-8 bytes")
    try:
        envelope = _parse(raw)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise KioskError("Supply one UTF-8 JSON request object") from exc
    if type(envelope) is not dict or set(envelope) != {"kind", "payload"}:
        raise KioskError("Request must contain exactly kind and payload")
    _encode_request(envelope["kind"], envelope["payload"])
    return envelope


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Submit one explicit Omega request through Execution Kiosk."
    )
    parser.add_argument("--request", metavar="FILE", default="-",
                        help="UTF-8 request JSON file; default '-' reads stdin")
    arguments = parser.parse_args(argv)
    try:
        if arguments.request == "-":
            envelope = _read_request(sys.stdin.buffer)
        else:
            with Path(arguments.request).open("rb") as source:
                envelope = _read_request(source)
        result = request(envelope["kind"], envelope["payload"])
        output = {"ok": True, "result": result}
        code = 0
    except (KioskError, OSError) as exc:
        output = {"ok": False, "error": str(exc),
                  "integration_receipt": getattr(exc, "integration_receipt", None),
                  "request_id": getattr(exc, "request_id", None)}
        code = 1
    sys.stdout.write(json.dumps(output, ensure_ascii=True, allow_nan=False) + "\n")
    return code



def coordinate(command):
    """Submit/inspect bounded local delegation with the fixed omega identity.

    The installed shared connector retains stable keys and existing controls.
    A receipt is not proof of completion. Never resend an uncertain call.
    """
    path = (Path(r'F:\logic-theorist\execution-kiosk-agents\coordination-connectors-20261210\coordination_client.py')
            if os.name == 'nt' else Path('/mnt/f/logic-theorist/execution-kiosk-agents/coordination-connectors-20261210/coordination_client.py'))
    if path.is_symlink(): raise KioskError('Fixed coordination client must not be redirected')
    spec = importlib.util.spec_from_file_location('_omega_coordination_client', path)
    if spec is None or spec.loader is None: raise KioskError('Coordination client unavailable')
    client = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(client)
    return client.call('omega', command)

if __name__ == "__main__":
    raise SystemExit(main())
