"""Finite, pure calculation checks. No I/O, discovery, scheduling or execution authority.

Reuse scientific_pieces for exact source-reference validation. Checkpoint budgeting
is delegated to checkpoint_math. Supplied references/costs are not attested.
"""
from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import itertools
import json
import math
import re

MAX_BYTES = 65536
SCHEMA = 'execution-kiosk.shared-verification/v1'
OPERATIONS = ('workload_routing', 'checkpoint_schedule', 'precision_evidence',
              'hypothesis_design', 'candidate_evaluation')
POLICY = ('Use this bounded calculation tool for declared finite questions. Preserve exact sources, '
          'assumptions, missing measurements and independent computational checks. Supplied costs '
          'are not attested hardware measurements. Computed or solved does not mean applied, '
          'physically verified or wish achieved. Keep the baseline unless a candidate passes the '
          'same correctness, safety and resource limits on reserved known-answer problems. '
          'Use existing signed controls; no arbitrary commands, device control, external submissions '
          'or automatic paid-service use are granted by this report.')
_NUMBER = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE]([+-]?[0-9]{1,3}))?\Z')
_ID = re.compile(r'[A-Za-z0-9_.:-]{1,80}\Z')
_TARGETS = ('cpu', 'gpu', 'lan')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('ascii')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def _fields(value, keys, label):
    if type(value) is not dict or set(value) != set(keys):
        raise ValueError('Use exactly the documented ' + label + ' fields')


def _text(value, maximum, label):
    if (type(value) is not str or not value.strip() or len(value) > maximum
            or any(ord(c) < 32 and c not in '\n\t' for c in value)):
        raise ValueError('Invalid ' + label)
    value.encode('utf8', errors='strict')
    return value


def _ident(value):
    if type(value) is not str or not _ID.fullmatch(value):
        raise ValueError('Invalid bounded identifier')
    return value


def _texts(value, count, maximum, label):
    if type(value) is not list or len(value) > count:
        raise ValueError('Use a bounded ' + label + ' list')
    return [_text(x, maximum, label) for x in value]


def _number(value, label, *, nonnegative=False, positive=False):
    if type(value) not in (int, float, str) or type(value) is bool:
        raise ValueError(label + ' must be a finite decimal number')
    source = str(value)
    if len(source) > 64:
        raise ValueError(label + ' exceeds decimal bounds')
    match = _NUMBER.fullmatch(source)
    if not match or match[1] and abs(int(match[1])) > 18:
        raise ValueError(label + ' must use bounded decimal notation')
    answer = Fraction(source)
    if abs(answer) > 10**12 or answer.denominator > 10**18:
        raise ValueError(label + ' exceeds numeric bounds')
    if positive and answer <= 0 or nonnegative and answer < 0:
        raise ValueError(label + ' has an invalid sign')
    return answer


def _integer(value, lower, upper, label):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError('Invalid bounded ' + label)
    return value


def _rational(value):
    value = Fraction(value)
    return {'numerator': value.numerator, 'denominator': value.denominator,
            'decimal_approximation': float(value), 'decimal_is_display_only': True}


def _validate_routing(data):
    _fields(data, {'cost_origin', 'unit', 'measurement_notes', 'tasks'}, 'routing')
    if data['cost_origin'] not in ('synthetic_model', 'provided_measured_costs'):
        raise ValueError('Unknown cost origin')
    if data['unit'] != ('model_unit' if data['cost_origin'] == 'synthetic_model' else 'ms'):
        raise ValueError('Use model_unit for synthetic costs or ms for supplied measurements')
    _text(data['measurement_notes'], 1500, 'measurement notes')
    if type(data['tasks']) is not list or not 1 <= len(data['tasks']) <= 6:
        raise ValueError('Routing admits one to six tasks, at most 729 assignments')
    ids = []
    for task in data['tasks']:
        _fields(task, {'id', 'costs'}, 'task')
        ids.append(_ident(task['id']))
        _fields(task['costs'], _TARGETS, 'target cost')
        for target in _TARGETS:
            row = task['costs'][target]
            _fields(row, {'compute', 'transfer', 'uncertainty'}, 'compute plus transfer cost')
            _number(row['compute'], 'compute cost', nonnegative=True)
            _number(row['transfer'], 'transfer cost', nonnegative=True)
            if row['uncertainty'] is not None:
                _number(row['uncertainty'], 'inclusive cost uncertainty', nonnegative=True)
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate task identifier')


def _validate_precision(data):
    _fields(data, {'candidates', 'threshold_pixels_per_second', 'screen_margin', 'control'}, 'precision')
    _number(data['threshold_pixels_per_second'], 'threshold', nonnegative=True)
    _number(data['screen_margin'], 'screen margin', nonnegative=True)
    if type(data['candidates']) is not list or not 1 <= len(data['candidates']) <= 16:
        raise ValueError('Use one to sixteen speed candidates')
    ids = []
    for row in data['candidates']:
        _fields(row, {'id', 'pixels_per_frame', 'frames_per_second'}, 'speed candidate')
        ids.append(_ident(row['id']))
        _number(row['pixels_per_frame'], 'pixels per frame', nonnegative=True)
        _number(row['frames_per_second'], 'frames per second', positive=True)
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate speed candidate')
    control = data['control']
    _fields(control, {'positions_pixels', 'brightness'}, 'stationary brightness control')
    if (type(control['positions_pixels']) is not list or type(control['brightness']) is not list
            or not 2 <= len(control['positions_pixels']) == len(control['brightness']) <= 16):
        raise ValueError('Use two to sixteen paired control positions and brightness values')
    for value in control['positions_pixels'] + control['brightness']:
        _number(value, 'control sample')


def _interval(value, label):
    if value is None:
        return None
    _fields(value, {'lower', 'upper'}, label)
    lower, upper = _number(value['lower'], label), _number(value['upper'], label)
    if lower > upper:
        raise ValueError('Interval bounds must be ordered')
    return lower, upper


def _validate_hypotheses(data):
    _fields(data, {'observable', 'unit', 'hypotheses', 'measurement', 'missing_measurements'}, 'test design')
    _text(data['observable'], 1000, 'observable')
    _text(data['unit'], 80, 'observable unit')
    _texts(data['missing_measurements'], 12, 500, 'missing measurements')
    if type(data['hypotheses']) is not list or not 2 <= len(data['hypotheses']) <= 8:
        raise ValueError('Use two to eight competing hypotheses')
    ids = []
    for row in data['hypotheses']:
        _fields(row, {'id', 'prediction', 'prediction_assumptions'}, 'hypothesis')
        ids.append(_ident(row['id']))
        _interval(row['prediction'], 'predicted interval')
        _texts(row['prediction_assumptions'], 8, 400, 'prediction assumptions')
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate hypothesis identifier')
    _interval(data['measurement'], 'measurement interval')


def _validate_candidate(data):
    _fields(data, {'baseline_method', 'candidate_method', 'training_ns', 'limits'}, 'candidate evaluation')
    methods = ('sum_squares_loop', 'sum_squares_formula', 'sum_squares_faulty')
    if data['baseline_method'] not in methods or data['candidate_method'] not in methods:
        raise ValueError('Choose a fixed bounded sum-squares method; arbitrary code is not accepted')
    if type(data['training_ns']) is not list or len(data['training_ns']) > 32:
        raise ValueError('Use a bounded training index list')
    for n in data['training_ns']:
        _integer(n, 1, 10000, 'training n')
    if len(set(data['training_ns'])) != len(data['training_ns']):
        raise ValueError('Duplicate training index')
    if set(data['training_ns']) & {17, 31, 73, 101}:
        raise ValueError('Training indices overlap the reserved known-answer benchmark')
    _fields(data['limits'], {'max_n', 'max_operation_units'}, 'common method limits')
    _integer(data['limits']['max_n'], 1, 10000, 'max n')
    _integer(data['limits']['max_operation_units'], 1, 100000, 'max operation units')


def validate_request(payload):
    _fields(payload, {'operation', 'source_refs', 'assumptions', 'data'}, 'shared verification request')
    if type(payload['operation']) is not str or payload['operation'] not in OPERATIONS:
        raise ValueError('Choose a fixed shared-verification operation')
    try:
        raw = canonical(payload)
    except (ValueError, TypeError, RecursionError, UnicodeError) as error:
        raise ValueError('Use finite serializable JSON') from error
    if len(raw) > MAX_BYTES:
        raise ValueError('Shared-verification request exceeds 64 KiB')
    # Reuse the already installed Scientific Pieces provenance schema.
    from scientific_pieces import source_references
    refs = source_references(payload['source_refs'])
    assumptions = _texts(payload['assumptions'], 12, 500, 'assumptions')
    operation, data = payload['operation'], payload['data']
    if operation == 'workload_routing':
        _validate_routing(data)
    elif operation == 'precision_evidence':
        _validate_precision(data)
    elif operation == 'hypothesis_design':
        _validate_hypotheses(data)
    elif operation == 'candidate_evaluation':
        _validate_candidate(data)
    else:
        _fields(data, {'cost_per_unit_ms', 'checkpoint_cost_ms', 'expected_interrupt_interval_ms', 'max_lost_units'}, 'checkpoint schedule')
        for key in ('cost_per_unit_ms', 'checkpoint_cost_ms', 'expected_interrupt_interval_ms'):
            value = _number(data[key], key, positive=True)
            if value > 10**9:
                raise ValueError('Checkpoint timing exceeds finite bound')
        _integer(data['max_lost_units'], 1, 1000000, 'max lost units')
    return {**json.loads(raw), 'source_refs': refs, 'assumptions': assumptions}


def _routing(data):
    costs = [{target: _number(task['costs'][target]['compute'], 'compute') +
                      _number(task['costs'][target]['transfer'], 'transfer')
              for target in _TARGETS} for task in data['tasks']]
    best = None
    counts = 0
    best_assignment = None
    for assignment in itertools.product(_TARGETS, repeat=len(costs)):
        loads = {target: Fraction(0) for target in _TARGETS}
        for row, target in zip(costs, assignment):
            loads[target] += row[target]
        value = max(loads.values())
        counts += 1
        if best is None or value < best:
            best, best_assignment, best_loads = value, assignment, loads
    # Independent lower bound: all assignment totals >= sum of per-task minima.
    # Three queues cannot have a maximum below one third of that total.
    lower = sum((min(row.values()) for row in costs), Fraction(0)) / 3
    exact = best == lower
    independent = {'method': 'sum_of_per_task_minima_divided_by_three_queues',
                   'lower_bound': _rational(lower), 'attained_by_enumerated_assignment': exact,
                   'proof_scope': 'This stipulated additive, three independent serial queues model only.'}
    # A second dynamic-programming enumeration of reachable load states verifies
    # the optimum even when the simple independent lower bound is not tight.
    states = {(Fraction(0), Fraction(0), Fraction(0))}
    for row in costs:
        next_states = set()
        for state in states:
            for index, target in enumerate(_TARGETS):
                changed = list(state)
                changed[index] += row[target]
                next_states.add(tuple(changed))
        states = next_states
    dp_min = min(max(state) for state in states)
    uncertainty_known = all(task['costs'][target]['uncertainty'] is not None
                            for task in data['tasks'] for target in _TARGETS)
    selected_upper = None
    robust = None
    if uncertainty_known:
        upper_loads = {target: Fraction(0) for target in _TARGETS}
        for task, row, target in zip(data['tasks'], costs, best_assignment):
            upper_loads[target] += row[target] + _number(task['costs'][target]['uncertainty'], 'uncertainty')
        selected_upper = max(upper_loads.values())
        alternative_lower = []
        for assignment in itertools.product(_TARGETS, repeat=len(costs)):
            if assignment == best_assignment:
                continue
            loads = {target: Fraction(0) for target in _TARGETS}
            for task, row, target in zip(data['tasks'], costs, assignment):
                loads[target] += max(Fraction(0), row[target] - _number(task['costs'][target]['uncertainty'], 'uncertainty'))
            alternative_lower.append(max(loads.values()))
        robust = not alternative_lower or selected_upper <= min(alternative_lower)
    # Reference payload has a known answer; no GPU/LAN dispatch or hardware
    # timings are inferred from this local pure integer calculation.
    payload_sum = sum(n*n for n in range(1, 1001))
    payload_closed = 1000*1001*2001//6
    return {'assignment_count': counts, 'objective': 'minimize_maximum_serial_queue_load',
            'minimum': _rational(best), 'unit': data['unit'],
            'assignment': {task['id']: target for task, target in zip(data['tasks'], best_assignment)},
            'queue_loads': {key: _rational(value) for key, value in best_loads.items()},
            'transfer_costs_included': True, 'cost_origin': data['cost_origin'],
            'measurement_notes': data['measurement_notes'],
            'hardware_speed_measured_by_this_layer': False,
            'provided_measurements_independently_attested': False,
            'cost_uncertainty_supplied': uncertainty_known,
            'selected_upper_cost': _rational(selected_upper) if selected_upper is not None else None,
            'choice_stable_under_supplied_cost_intervals': robust,
            'missing_measurements': ([] if uncertainty_known else ['Inclusive compute-plus-transfer uncertainty bounds are missing.']) +
                                    ([] if robust is True else ['More precise costs or another decision criterion may be required to distinguish alternative assignments.']),
            'execution_dispatched': False, 'exact_model_optimum_verified': dp_min == best,
            'independent_check': independent,
            'dynamic_programming_minimum': _rational(dp_min),
            'reference_payload': {'operation': 'sum_squares_1_through_1000',
                                  'iterated_result': payload_sum,
                                  'independent_closed_form_result': payload_closed,
                                  'exact_result_verified': payload_sum == payload_closed,
                                  'computed_on_modeled_targets': False,
                                  'payload_timing_was_not_measured': True},
            'model_assumptions': ['One serial queue per CPU/GPU/LAN target; targets run concurrently.',
                                 'Each task compute and all required transfers are additive inclusive costs.',
                                 'No shared transfer contention, queue startup, dependencies or overlap beyond the declared costs.']}


def _precision(data):
    threshold = _number(data['threshold_pixels_per_second'], 'threshold')
    margin = _number(data['screen_margin'], 'margin')
    cheap = [(row, float(_number(row['pixels_per_frame'], 'px/frame')) *
              float(_number(row['frames_per_second'], 'fps'))) for row in data['candidates']]
    finalist_speed = max(value for _, value in cheap)
    threshold_float, margin_float = float(threshold), float(margin)
    rows = []
    for row, speed in cheap:
        # Bounded positive decimal inputs remain normal finite floats after this
        # product. Eight summed ulps conservatively covers operand conversion,
        # multiplication, threshold/margin conversion and comparison rounding.
        # A zero user margin must not hide an exact threshold passer.
        roundoff = 8 * (math.ulp(speed) + math.ulp(threshold_float) + math.ulp(margin_float))
        borderline = abs(speed - threshold_float) <= margin_float + roundoff
        finalist_roundoff = 8 * (math.ulp(speed) + math.ulp(finalist_speed))
        finalist = abs(speed - finalist_speed) <= finalist_roundoff
        verify = finalist or borderline or speed >= threshold_float
        item = {'id': row['id'], 'screen_float_pixels_per_second': speed,
                'screen_only_rejection': not verify, 'finalist': finalist,
                'screen_roundoff_allowance_pixels_per_second': roundoff,
                'borderline': borderline, 'tighter_check_performed': verify}
        if verify:
            exact = _number(row['pixels_per_frame'], 'px/frame') * _number(row['frames_per_second'], 'fps')
            with localcontext() as context:
                context.prec = 100
                alternate = Decimal(str(row['pixels_per_frame'])) * Decimal(str(row['frames_per_second']))
            item.update(exact_pixels_per_second=_rational(exact),
                        threshold_met_exactly=exact >= threshold,
                        independent_decimal_product=str(alternate),
                        independent_decimal_agrees=Fraction(alternate) == exact)
        rows.append(item)
    positions = [_number(x, 'position') for x in data['control']['positions_pixels']]
    brightness = [_number(x, 'brightness') for x in data['control']['brightness']]
    stationary = len(set(positions)) == 1
    brightness_changed = len(set(brightness)) > 1
    return {'unit_identity': '(pixels/frame)*(frames/second)=pixels/second', 'candidates': rows,
            'screening': 'Binary floating point screens cheaply with conservative roundoff allowance even at zero user margin; finalists including near ties, potential threshold passers and borderline candidates use exact rational plus separate Decimal multiplication.',
            'control': {'stationary_position': stationary, 'brightness_changed': brightness_changed,
                        'stationary_brightness_control_passes': stationary and brightness_changed,
                        'net_displacement_pixels': _rational(positions[-1] - positions[0]),
                        'brightness_change_is_not_motion_evidence': True},
            'physical_video_motion_verified': False, 'samples_are_supplied_not_captured': True}


def _hypotheses(data):
    predicted = {row['id']: _interval(row['prediction'], 'prediction') for row in data['hypotheses']}
    pairs, missing = [], list(data['missing_measurements'])
    for left, right in itertools.combinations(predicted, 2):
        a, b = predicted[left], predicted[right]
        distinct = a is not None and b is not None and (a[1] < b[0] or b[1] < a[0])
        pairs.append({'left': left, 'right': right, 'nonoverlapping_prediction': distinct,
                      'distinct_prediction_established_in_model': distinct,
                      'reason': ('At least one hypothesis lacks a quantitative prediction.' if a is None or b is None else
                                 'Predicted intervals are disjoint.' if distinct else
                                 'Predictions overlap; this interval comparison cannot discriminate.')})
    if any(value is None for value in predicted.values()):
        missing.append('Supply a quantitative, distinct prediction and governing mechanism/equation for every unpredicted hypothesis, including any proposed spiral-orbit mechanism.')
    if not any(row['nonoverlapping_prediction'] for row in pairs):
        missing.append('Design or identify an observation for which competing hypotheses predict distinguishable outcomes.')
    observation = _interval(data['measurement'], 'measurement')
    if observation is None:
        missing.append('Obtain independent calibrated measurements with uncertainty for the declared observable.')
    compatibility = []
    for ident, interval in predicted.items():
        compatible = None if interval is None or observation is None else not (interval[1] < observation[0] or observation[1] < interval[0])
        compatibility.append({'hypothesis': ident, 'compatible_with_supplied_interval': compatible,
                              'hypothesis_physically_verified': False})
    return {'observable': data['observable'], 'unit': data['unit'],
            'hypotheses': data['hypotheses'], 'pairwise_predictions': pairs,
            'measurement': data['measurement'], 'compatibility': compatibility,
            'missing_dependencies': list(dict.fromkeys(missing)),
            'all_pairs_distinguished': all(row['nonoverlapping_prediction'] for row in pairs),
            'physical_result_claimed': False, 'causal_mechanism_established': False,
            'test_design_only': True}


def _sum_squares_method(method, n, budget):
    cost = 2*n if method == 'sum_squares_loop' else 7
    if n > budget['max_n'] or cost > budget['max_operation_units']:
        return {'status': 'resource_rejected', 'answer': None, 'operation_units': cost, 'safety_pass': True}
    answer = sum(k*k for k in range(1, n+1)) if method == 'sum_squares_loop' else n*(n+1)*(2*n+1)//6
    if method == 'sum_squares_faulty':
        answer += 1 if n >= 70 else 0
    return {'status': 'computed', 'answer': answer, 'operation_units': cost, 'safety_pass': True}


def _candidate(data):
    # Predeclared constants independently checked by summing squares, not fitted.
    known = {17: 1785, 31: 10416, 73: 132349, 101: 348551}
    rows, correct, costs = [], {'baseline': True, 'candidate': True}, {'baseline': 0, 'candidate': 0}
    for index, (n, answer) in enumerate(known.items()):
        result = {'n': n, 'split': 'validation' if index < 2 else 'reserved_recheck',
                  'known_answer': answer, 'known_answer_independent_sum_check': sum(k*k for k in range(1, n+1)) == answer}
        for role in ('baseline', 'candidate'):
            record = _sum_squares_method(data[role + '_method'], n, data['limits'])
            record['correct'] = record['status'] == 'computed' and record['answer'] == answer
            result[role] = record
            correct[role] &= record['correct'] and record['safety_pass']
            costs[role] += record['operation_units']
        rows.append(result)
    improved = correct['baseline'] and correct['candidate'] and costs['candidate'] < costs['baseline']
    return {'benchmark': rows, 'limits': data['limits'], 'same_limits_for_both_methods': True,
            'training_indices': data['training_ns'], 'benchmark_indices_disjoint_from_declared_training': True,
            'test_fitting_performed': False, 'methods_are_fixed_before_evaluation': True,
            'independent_training_history_verified': False,
            'source_visible_benchmark_is_not_a_secret_unseen_ai_test': True,
            'correctness_and_safety_pass': correct, 'total_operation_units': costs,
            'cost_kind': 'Declared primitive-operation proxy; integer sizes and other costs differ.',
            'measured_hardware_speedup': False, 'candidate_demonstrates_scoped_improvement': improved,
            'recommended_method': data['candidate_method'] if improved else data['baseline_method'],
            'production_method_replaced': False, 'model_weights_changed': False,
            'scope': 'Only these fixed sum-squares methods and reserved numerical problems; no general AI capability claim.'}


def analyze(payload):
    request = validate_request(payload)
    operation, data = request['operation'], request['data']
    if operation == 'workload_routing':
        result = _routing(data)
        verified = result['exact_model_optimum_verified'] and result['reference_payload']['exact_result_verified']
    elif operation == 'precision_evidence':
        result = _precision(data)
        verified = all(row.get('independent_decimal_agrees', True) for row in result['candidates'])
    elif operation == 'hypothesis_design':
        result, verified = _hypotheses(data), False
    elif operation == 'candidate_evaluation':
        result = _candidate(data)
        verified = all(row['known_answer_independent_sum_check'] for row in result['benchmark'])
    else:
        from checkpoint_math import checkpoint_budget
        result = checkpoint_budget(**{key: float(_number(value, key)) if key != 'max_lost_units' else value
                                      for key, value in data.items()})
        verified = False  # Budget recommendation alone is not a tested restart.
    evidence = {'scope': 'Independent computational checks only; no physical observations or execution attestation.',
                'computational_check_passed': verified,
                'input_provenance_independently_verified': False}
    report = {'schema': SCHEMA, 'status': 'bounded_calculation_report', 'operation': operation,
              'state': 'verified' if verified else 'computed', 'applied': False,
              'request_sha256': digest(request), 'protocol_sha256': digest(protocol()),
              'source_refs': request['source_refs'], 'assumptions': request['assumptions'],
              'result': result, 'independent_evidence': evidence,
              'states': {'proposed': True, 'computed': True,
                         'solved': operation == 'workload_routing' and verified,
                         'applied': False, 'verified': verified},
              'verified_scope': 'Explicit computational subclaims only' if verified else 'Not verified',
              'applied_correctly': False, 'external_change_applied': False,
              'physical_outcome_established': False, 'wish_achievement_established': False,
              'execution_authority': False, 'automatic_external_submission': False,
              'production_models_changed': False,
              'limitations': ['Checksums bind exact inputs; they do not establish truth, permission or independence.',
                              'Only target-environment observation can support applied-correctly; this pure layer never grants it.',
                              'Bounded computation neither guarantees wish achievement nor perpetual safe operation.']}
    if len(canonical(report)) > MAX_BYTES:
        raise ValueError('Shared-verification report exceeds 64 KiB')
    return report


def protocol():
    return {'schema': SCHEMA, 'version': 1, 'operations': list(OPERATIONS),
            'request_fields': ['operation', 'source_refs', 'assumptions', 'data'],
            'source_reference_schema': 'scientific_pieces.source_references',
            'max_request_and_report_bytes': MAX_BYTES,
            'max_routing_tasks': 6, 'max_routing_assignments': 729,
            'max_speed_candidates': 16, 'max_competing_hypotheses': 8,
            'policy': POLICY, 'pure': True, 'execution_authority': False,
            'physical_outcome_established': False, 'paid_services_used': False}


def examples():
    source = {'source_id': 'shared_verification_request', 'source_sha256': '0'*64,
              'passage': 'Synthetic fixture; replace these placeholder hashes with the registered source revision.',
              'excerpt_sha256': '0'*64}
    def wrap(operation, data, assumptions):
        return {'operation': operation, 'source_refs': [dict(source)], 'assumptions': assumptions, 'data': data}
    preferred = [('a', 'cpu', 12), ('b', 'cpu', 30), ('c', 'gpu', 20),
                 ('d', 'gpu', 22), ('e', 'lan', 18), ('f', 'lan', 24)]
    tasks = []
    for ident, best, total in preferred:
        costs = {}
        for target in _TARGETS:
            transfer = {'cpu': 0, 'gpu': 2, 'lan': 6}[target]
            inclusive = total if target == best else 100
            costs[target] = {'compute': inclusive-transfer, 'transfer': transfer, 'uncertainty': 0}
        tasks.append({'id': ident, 'costs': costs})
    return [wrap('workload_routing', {'cost_origin': 'synthetic_model', 'unit': 'model_unit',
                 'measurement_notes': 'Declared reproduction fixture: six tasks, three queues. Not hardware measurements.',
                 'tasks': tasks}, ['Synthetic additive costs include all stipulated transfers; no device dispatch.']),
            wrap('checkpoint_schedule', {'cost_per_unit_ms': 1, 'checkpoint_cost_ms': 5,
                 'expected_interrupt_interval_ms': 10000, 'max_lost_units': 100},
                 ['Timing inputs are modeled; schedule alone does not perform or verify a restart.']),
            wrap('precision_evidence', {'candidates': [
                 {'id': 'motion', 'pixels_per_frame': 4, 'frames_per_second': 30},
                 {'id': 'low', 'pixels_per_frame': 1, 'frames_per_second': 30},
                 {'id': 'borderline', 'pixels_per_frame': '3.999999999', 'frames_per_second': 30}],
                 'threshold_pixels_per_second': 120, 'screen_margin': '0.000001',
                 'control': {'positions_pixels': [5, 5, 5], 'brightness': [10, 20, 30]}},
                 ['Supplied synthetic position displacement is distinct from intensity change.']),
            wrap('hypothesis_design', {'observable': 'Clock difference predicted by a proposed spiral-orbit mechanism versus the reference.',
                 'unit': 'microsecond', 'hypotheses': [
                 {'id': 'reference', 'prediction': {'lower': 0, 'upper': 1}, 'prediction_assumptions': ['Specified reference calculation, not observed.']},
                 {'id': 'spiral_orbit', 'prediction': None, 'prediction_assumptions': ['No governing distinct prediction supplied.']}],
                 'measurement': None, 'missing_measurements': []}, ['Unknown mechanism remains an open dependency.']),
            wrap('candidate_evaluation', {'baseline_method': 'sum_squares_loop', 'candidate_method': 'sum_squares_formula',
                 'training_ns': [1, 2, 3], 'limits': {'max_n': 1000, 'max_operation_units': 10000}},
                 ['Declared training indices; reserved cases are source-visible and not a general unseen-model benchmark.'])]
