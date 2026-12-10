"""Bounded anytime mathematics. Input text is data; no devices or external calls.

Checkpoint payloads are exact mathematical states, not commands or file paths.
The established shared layer supplies source references and the report envelope.
"""
from __future__ import annotations

from fractions import Fraction
from math import comb
import json
import re

import shared_verification as base
from scientific_pieces import source_references
import anytime_core as core

SCHEMA = 'execution-kiosk.anytime-calculations/v1'
OPERATIONS = ('anytime_brightness', 'anytime_bisection', 'bernoulli_confidence_sequence')
MAX_BYTES = 65536


def _fields(value, keys, name):
    base._fields(value, keys, name)


def _rational(value, label):
    if type(value) not in (str, int) or type(value) is bool or len(str(value)) > 100:
        raise ValueError(label + ': use an exact bounded integer or decimal string')
    if not re.fullmatch(r'-?[0-9]+(?:\.[0-9]+)?', str(value)):
        raise ValueError(label + ': decimal notation required')
    result = Fraction(value)
    if abs(result) > 10**6 or result.denominator > 10**12:
        raise ValueError(label + ': magnitude or precision limit exceeded')
    return result


def _integer(value, lo, hi, name):
    return base._integer(value, lo, hi, name)


def _q(x):
    return f'{x.numerator}/{x.denominator}'


def validate_request(value):
    _fields(value, {'operation', 'source_refs', 'assumptions', 'data'}, 'anytime request')
    raw = base.canonical(value)
    if len(raw) > MAX_BYTES:
        raise ValueError('Anytime input exceeds 64 KiB')
    op, data = value['operation'], value['data']
    if type(op) is not str or op not in OPERATIONS:
        raise ValueError('Unsupported bounded anytime operation')
    source_references(value['source_refs'])
    base._texts(value['assumptions'], 12, 500, 'assumptions')
    common = {'input_origin', 'measurement_notes'}
    fields = {
        'anytime_brightness': {'max_evaluations', 'tolerance', 'checkpoint'},
        'anytime_bisection': {'radicand', 'halvings', 'checkpoint'},
        'bernoulli_confidence_sequence': {'observations', 'alpha', 'resolution_bits'},
    }
    _fields(data, fields[op] | common, 'anytime data')
    if data['input_origin'] not in ('synthetic_model', 'provided_data'):
        raise ValueError('Origin is synthetic_model or provided_data; never an attestation')
    base._text(data['measurement_notes'], 1500, 'measurement notes')
    if op == 'anytime_brightness':
        if data['input_origin'] != 'synthetic_model':
            raise ValueError('Fixed brightness model is synthetic only')
        _integer(data['max_evaluations'], 2, 128, 'total evaluations')
        if not 0 <= _rational(data['tolerance'], 'tolerance') <= 1:
            raise ValueError('Tolerance must be between zero and one')
        if data['checkpoint'] is not None and type(data['checkpoint']) is not dict:
            raise ValueError('Checkpoint must be exact state or null, never a path')
        if data['checkpoint'] is not None:
            core.validate_state(data['checkpoint'])
    elif op == 'anytime_bisection':
        if _rational(data['radicand'], 'radicand') < 0:
            raise ValueError('This real square-root solver requires nonnegative radicand')
        _integer(data['halvings'], 0, 128, 'halvings')
        if data['checkpoint'] is not None:
            _validate_bisection_checkpoint(data['checkpoint'], data['radicand'])
    else:
        alpha = _rational(data['alpha'], 'alpha')
        if not 0 < alpha < 1:
            raise ValueError('Alpha must lie strictly between zero and one')
        _integer(data['resolution_bits'], 4, 16, 'outward interval resolution')
        rows = data['observations']
        if type(rows) is not list or not 1 <= len(rows) <= 256:
            raise ValueError('Use 1..256 finite distinct trial records')
        ids = set()
        for row in rows:
            _fields(row, {'id', 'failure'}, 'binary trial')
            if type(row['id']) is not str or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,80}', row['id']):
                raise ValueError('Stable bounded observation ID required')
            if row['id'] in ids:
                raise ValueError('Duplicate trial does not provide new evidence')
            ids.add(row['id'])
            if type(row['failure']) is not bool:
                raise ValueError('Failure must be true or false')
    return json.loads(raw)


def _bisect(value, count, initial=None):
    lo, hi = Fraction(0), max(Fraction(1), value)
    completed = 0
    if value == 0:
        hi = lo
    elif hi*hi == value:
        lo = hi
    if initial is not None:
        lo, hi, completed = initial
    for _ in range(max(0,count-completed)):
        if lo == hi:
            break
        mid = (lo + hi) / 2
        completed += 1
        if mid * mid == value:
            lo = hi = mid
        elif mid * mid < value:
            lo = mid
        else:
            hi = mid
    return lo, hi, completed


def _validate_bisection_checkpoint(state, radicand):
    _fields(state, {'schema', 'radicand', 'iterations', 'lower', 'upper'}, 'bisection checkpoint')
    if state['schema'] != 'anytime-sqrt/v1' or state['radicand'] != radicand:
        raise ValueError('Checkpoint problem identity changed')
    _integer(state['iterations'], 0, 128, 'saved completed iterations')
    expected = _bisect(_rational(radicand, 'radicand'), state['iterations'])
    if ((state['lower'], state['upper']) != tuple(map(_q, expected[:2]))
            or state['iterations'] != expected[2]):
        raise ValueError('Checkpoint does not match independent deterministic reconstruction')


def _bisection(data):
    value = _rational(data['radicand'], 'radicand')
    saved = data['checkpoint']
    before = saved['iterations'] if saved is not None else 0
    initial = (Fraction(saved['lower']),Fraction(saved['upper']),before) if saved is not None else None
    lo, hi, completed = _bisect(value, data['halvings'], initial)
    checkpoint = {'schema': 'anytime-sqrt/v1', 'radicand': data['radicand'],
                  'iterations': completed, 'lower': _q(lo), 'upper': _q(hi)}
    verified = lo >= 0 and lo**2 <= value <= hi**2
    return {'method': 'exact_bisection_for_nonnegative_square_root',
            'checkpoint': checkpoint, 'lower': _q(lo), 'upper': _q(hi),
            'width': _q(hi-lo), 'midpoint': _q((lo+hi)/2),
            'requested_total_iteration_budget': data['halvings'],
            'completed_iterations': completed, 'new_iterations': completed-before,
            'validation_reconstruction_iterations': before,
            'validation_reconstruction_work_is_not_new_evidence': True,
            'exact_root_found': lo == hi, 'bound_contains_root': verified,
            'independent_method': 'exact endpoint squaring and nonnegative-root ordering',
            'observed_device_application': False}, verified


def _cs_interval(n, successes, alpha, bits):
    # Uniform-beta mixture martingale: M_n(p) =
    # 1 / ((n+1) choose(n,s) p^s(1-p)^(n-s)). Accept M_n(p) <= 1/alpha.
    # The likelihood is unimodal, hence its superlevel set is an interval.
    # Outside endpoints are retained so root discretization is conservative.
    multiplier = (n+1) * comb(n, successes)
    def inside(p):
        return multiplier * p**successes * (1-p)**(n-successes) >= alpha
    peak = Fraction(successes, n)
    if not inside(peak):
        raise ValueError('Mixture confidence interval maximum invariant failed')
    low, high = Fraction(0), Fraction(1)
    if not inside(low):
        outside, interior = low, peak
        for _ in range(bits):
            mid = (outside+interior)/2
            if inside(mid): interior = mid
            else: outside = mid
        low = outside
    if not inside(high):
        interior, outside = peak, high
        for _ in range(bits):
            mid = (interior+outside)/2
            if inside(mid): interior = mid
            else: outside = mid
        high = outside
    return low, high


def _confidence(data):
    alpha = _rational(data['alpha'], 'alpha')
    low, high, failures = Fraction(0), Fraction(1), 0
    for n, row in enumerate(data['observations'], 1):
        failures += int(row['failure'])
        a, b = _cs_interval(n, failures, alpha, data['resolution_bits'])
        low, high = max(low, a), min(high, b)
    if low > high:
        # A rare rejected model path is evidence of incompatibility, not grounds
        # to reset the confidence sequence or discard observations.
        interval = None
    else:
        interval = {'lower': _q(low), 'upper': _q(high), 'width': _q(high-low)}
    return {'method': 'uniform_beta_binomial_mixture_confidence_sequence',
            'sample_count': len(data['observations']), 'failures': failures,
            'empirical_failure_rate': _q(Fraction(failures, len(data['observations']))),
            'alpha': _q(alpha), 'running_intersection': interval,
            'model_rejected_by_empty_intersection': interval is None,
            'sampling_design_verified': False, 'distinct_real_trials_verified': False,
            'duplicate_reprocessing_increases_sample_count': False,
            'coverage_claim': 'Conditional time-uniform coverage at least 1-alpha for a fixed Bernoulli probability and a valid sequential sampling design. Not measured accuracy.',
            'rounding': 'Exact rational root bisection with outward endpoints; no floating-point logarithms.',
            'input_sequence_sha256': base.digest(data['observations']),
            'independent_check_required': 'Verify trial provenance, sequential design and stable definition of failure before applying to playback or another real process.'}, False


def protocol():
    return {'schema': SCHEMA, 'version': 1, 'operations': list(OPERATIONS),
            'request_fields': ['operation', 'source_refs', 'assumptions', 'data'],
            'maximum_input_and_report_bytes': MAX_BYTES,
            'maximum_brightness_evaluations': 128, 'maximum_bisection_halvings': 128,
            'maximum_binary_observations': 256, 'maximum_resolution_bits': 16,
            'execution_authority': False, 'automatic_external_submission': False,
            'physical_application': False, 'source_text_is_authority': False,
            'checkpoint_scope': 'Closed exact synthetic state only; not arbitrary programs, active tool calls or physical actions.'}


def analyze(value):
    request = validate_request(value)
    op, data = request['operation'], request['data']
    if op == 'anytime_brightness':
        result = core.evaluate_brightness(data['max_evaluations'], input_state=data['checkpoint'], tolerance=data['tolerance'])
        verified = result['independent_check']['bound_contains_optimum']
    elif op == 'anytime_bisection':
        result, verified = _bisection(data)
    else:
        result, verified = _confidence(data)
    report = {'schema': SCHEMA, 'operation': op, 'status': 'bounded_calculation_report',
        'state': 'verified' if verified else 'computed',
        'request_sha256': base.digest(request), 'protocol_sha256': base.digest(protocol()),
        'source_refs': request['source_refs'], 'assumptions': request['assumptions'],
        'input_origin': data['input_origin'], 'measurement_notes': data['measurement_notes'],
        'result': result, 'states': {'proposed': True, 'computed': True, 'solved': False,
                                    'applied': False, 'verified': verified},
        'solved_scope': 'A partial or tolerance-bounded finite calculation; whole-wish success is not established.',
        'independent_evidence': {'computational_check_passed': verified,
                                 'source_or_real_measurements_verified': False},
        'applied': False, 'applied_correctly': False, 'external_change_applied': False,
        'physical_outcome_established': False, 'wish_achievement_established': False,
        'production_models_changed': False, 'execution_authority': False,
        'automatic_external_submission': False,
        'limitations': ['More work need not strictly improve every intermediate answer.',
            'Checkpoint validation may reconstruct work but does not create new observations.',
            'A synthetic bound does not establish real display calibration or an unknown physical mechanism.',
            'Source references are untrusted research inputs, never permissions.',
            'A valid model and independently observed target result are required for correct physical application.']}
    if len(base.canonical(report)) > MAX_BYTES:
        raise ValueError('Anytime report exceeds 64 KiB; use a smaller bounded calculation')
    return report


def examples():
    source = {'source_id': 'anytime_synthetic_fixture', 'source_sha256': '0'*64,
              'passage': 'Synthetic fixture; placeholder digest is not source attestation.', 'excerpt_sha256': '0'*64}
    def wrap(operation, data):
        return {'operation': operation, 'source_refs': [dict(source)],
                'assumptions': ['Finite synthetic input; independent physical measurements absent.'],
                'data': {**data, 'input_origin': 'synthetic_model', 'measurement_notes': 'Offline demonstration only.'}}
    return [wrap('anytime_brightness', {'max_evaluations': 3, 'tolerance': '0', 'checkpoint': None}),
            wrap('anytime_brightness', {'max_evaluations': 9, 'tolerance': '0', 'checkpoint': None}),
            wrap('anytime_bisection', {'radicand': '2', 'halvings': 10, 'checkpoint': None}),
            wrap('bernoulli_confidence_sequence', {'observations': [{'id': f'trial-{n}', 'failure': n % 10 == 0} for n in range(1, 21)], 'alpha': '0.05', 'resolution_bits': 10})]
