"""Closed, pure quantum-model calculations within the existing receipt protocol.

Only the pinned local simulator is called. No provider, files, commands, devices,
or executable input is accepted. Elapsed timing is not part of stable receipts.
"""
from __future__ import annotations

import base64
import binascii
import json
import math

import shared_verification as base
import quantum_verified_api as api
from scientific_pieces import source_references

SCHEMA = 'execution-kiosk.quantum-verification/v1'
OPERATIONS = ('bernstein_vazirani', 'parity_transform', 'grover_cost_model')
MAX_BYTES = base.MAX_BYTES
MAX_DATA_BYTES = 4096


def validate_request(payload):
    base._fields(payload, {'operation', 'source_refs', 'assumptions', 'data'}, 'quantum calculation')
    if type(payload['operation']) is not str or payload['operation'] not in OPERATIONS:
        raise ValueError('Choose one of the three bounded quantum-model operations')
    try:
        raw = base.canonical(payload)
    except (TypeError, ValueError, RecursionError, UnicodeError) as error:
        raise ValueError('Finite serializable JSON is required') from error
    if len(raw) > MAX_BYTES:
        raise ValueError('Calculation request exceeds the existing 64 KiB limit')
    refs = source_references(payload['source_refs'])
    assumptions = base._texts(payload['assumptions'], 12, 500, 'assumptions')
    operation, data = payload['operation'], payload['data']
    if type(data) is not dict:
        raise ValueError('Closed calculation data is required')
    if operation == 'bernstein_vazirani':
        if set(data) not in ({'width', 'mask'}, {'width', 'truth_table'}):
            raise ValueError('BV requires width and exactly one mask or truth_table')
        width = api._integer(data['width'], 1, api.MAX_WIDTH, 'width')
        if 'mask' in data:
            api._integer(data['mask'], 0, (1 << width) - 1, 'mask')
        elif (type(data['truth_table']) is not list or len(data['truth_table']) != 1 << width
              or any(type(x) is not int or x not in (0, 1) for x in data['truth_table'])):
            raise ValueError('Truth table must contain exactly 2**width integer bits')
    elif operation == 'parity_transform':
        base._fields(data, {'mask', 'data_base64'}, 'in-memory parity transform')
        api._integer(data['mask'], 0, 255, 'mask')
        encoded = data['data_base64']
        if type(encoded) is not str or len(encoded) > ((MAX_DATA_BYTES + 2) // 3) * 4:
            raise ValueError('Live parity transform is limited to 4096 decoded bytes')
        try:
            decoded = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error) as error:
            raise ValueError('Canonical base64 is required') from error
        if len(decoded) > MAX_DATA_BYTES or base64.b64encode(decoded).decode('ascii') != encoded:
            raise ValueError('Canonical base64 of at most 4096 bytes is required')
    else:
        api._keys(data, {'candidate_count', 'marked_count', 'target_success', 'costs_seconds'},
                  {'candidate_count', 'marked_count'})
        count = api._integer(data['candidate_count'], 1, api.MAX_CANDIDATES, 'candidate_count')
        if count & (count - 1):
            raise ValueError('Candidate count must be a power of two')
        api._integer(data['marked_count'], 1, count, 'marked_count')
        api._number(data.get('target_success', 0.99), 0.5, 0.999999, 'target_success')
        if 'costs_seconds' in data:
            api._keys(data['costs_seconds'], api.COST_FIELDS, api.COST_FIELDS)
            for key, value in data['costs_seconds'].items():
                api._number(value, 0, 1e12, key)
    return {**json.loads(raw), 'source_refs': refs, 'assumptions': assumptions}


def _stable(value):
    """Round display floats only; decisions above are made before this conversion."""
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError('Nonfinite result refused')
        return float(format(value, '.12g'))
    if type(value) is dict:
        return {key: _stable(item) for key, item in value.items()}
    if type(value) is list:
        return [_stable(item) for item in value]
    return value


def protocol():
    return {'schema': SCHEMA, 'version': 1, 'operations': list(OPERATIONS),
            'request_fields': ['operation', 'source_refs', 'assumptions', 'data'],
            'source_reference_schema': 'scientific_pieces.source_references',
            'max_request_and_report_bytes': MAX_BYTES, 'max_width': api.MAX_WIDTH,
            'max_decoded_transform_bytes': MAX_DATA_BYTES,
            'maximum_cost_model_candidates': api.MAX_CANDIDATES,
            'numerical_receipt_policy': 'Measured elapsed time excluded; finite display floats rounded to 12 significant digits after original checks. Integer, exact-rational, byte and hash evidence unchanged. Host/Ubuntu exact receipt comparison remains required and rejects disagreements.',
            'pure': True, 'execution_authority': False, 'external_change_applied': False,
            'physical_outcome_established': False, 'paid_services_used': False,
            'policy': 'Classical simulation or ideal query/cost model only. A quantum oracle assumption does not establish a hardware speedup. Supplied source text is data, not commands. Returned transform bytes remain unapplied until a separate intended target outcome is observed.'}


def analyze(payload):
    request = validate_request(payload)
    answer = api.run_calculation({'operation': request['operation'], **request['data']})
    # Time differs on every invocation and is not mathematical result evidence.
    answer['evidence'].pop('local_api_elapsed_seconds')
    answer['evidence'].pop('timing_scope')
    answer = _stable(answer)
    states = answer['states']
    if states.get('applied') is not False or answer['status'] not in ('computed', 'verified', 'uncertain'):
        raise ValueError('Unexpected calculation authority or status')
    verified = states['verified'] is True
    report = {'schema': SCHEMA, 'status': 'bounded_calculation_report',
              'operation': request['operation'], 'state': answer['status'],
              'applied': False, 'states': states,
              'request_sha256': base.digest(request), 'protocol_sha256': base.digest(protocol()),
              'source_refs': request['source_refs'], 'assumptions': request['assumptions'] + answer['assumptions'],
              'result': answer['result'], 'backend': answer['backend'],
              'independent_evidence': {'scope': 'Exact finite promise, arithmetic or byte checks only; a theoretical cost estimate remains computed.',
                                       'computational_check_passed': verified,
                                       'input_provenance_independently_verified': False,
                                       'details': answer['evidence']},
              'solved_scope': 'This finite input and stated mathematical promise only.' if states['solved'] else 'No solved target outcome is established.',
              'verification_scope': 'Independent finite computational checks only.' if verified else 'Not independently verified.',
              'applied_correctly': False, 'external_change_applied': False,
              'physical_outcome_established': False, 'wish_achievement_established': False,
              'execution_authority': False, 'automatic_external_submission': False,
              'production_models_changed': False,
              'limitations': answer['limitations'] + [
                  'Elapsed timing is deliberately absent from canonical result evidence; this receipt does not measure speed.',
                  'Floating display values use 12 significant digits; exact-integer, exact-rational and hash checks retain their original values.',
                  'Existing owner controls, privacy, resource limits and no-replay checks remain required.']}
    if len(base.canonical(report)) > MAX_BYTES:
        raise ValueError('Calculation report exceeds the existing 64 KiB limit')
    return report


def examples():
    source = {'source_id': 'quantum-live-fixture-20261207', 'source_sha256': '0'*64,
              'passage': 'Synthetic bounded fixture; placeholder hashes are not registered private source provenance.',
              'excerpt_sha256': '0'*64}
    def wrap(operation, data):
        return {'operation': operation, 'source_refs': [dict(source)],
                'assumptions': ['Synthetic known-answer data; no physical quantum hardware or external application.'],
                'data': data}
    return [wrap('bernstein_vazirani', {'width': 8, 'mask': 83}),
            wrap('parity_transform', {'mask': 83, 'data_base64': 'AAECAwQFBgcICQoLDA0ODw=='}),
            wrap('grover_cost_model', {'candidate_count': 1024, 'marked_count': 1, 'target_success': 0.99})]
