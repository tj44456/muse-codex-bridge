"""Three pure, bounded regression calculators; submitted data is not attested.

No file, network, process, model, dispatch, device or production-state access.
Reuse the unchanged prior layer's numeric bounds, JSON and provenance helpers.
"""
from __future__ import annotations

from fractions import Fraction
import json

import shared_verification as base
from scientific_pieces import source_references

MAX_BYTES = base.MAX_BYTES
SCHEMA = 'execution-kiosk.shared-verification-supplement/v1'
OPERATIONS = ('solver_conditioning', 'vr_frame_pacing', 'batch_offload')
MAX_FRAMES = 2048
MAX_BATCH = 100000
POLICY = ('Use exact finite calculations with independent arithmetic checks. '
          'Small residual alone does not establish a correct solution. Average '
          'frame time alone does not establish deadline compliance. Offload costs '
          'include setup and transfer; synthetic or supplied costs are not measured '
          'hardware performance. Preserve uncertain cases and source assumptions. '
          'Reports do not install, dispatch, apply, attest physical effects, change '
          'controls or permissions, or authorize execution or external requests.')


def operations():
    return OPERATIONS


def _n(value, label, **kwargs):
    return base._number(value, label, **kwargs)


def _r(value):
    return base._rational(value)


def _origin(data):
    if data['input_origin'] not in ('synthetic_model', 'provided_data'):
        raise ValueError('Use synthetic_model or provided_data; origin is not attested')
    base._text(data['measurement_notes'], 1500, 'measurement notes')


def _vector(value, label):
    if type(value) is not list or len(value) != 2:
        raise ValueError(label + ' must contain exactly two values')
    return [_n(x, label) for x in value]


def _validate_solver(data):
    base._fields(data, {'matrix', 'rhs', 'candidate', 'residual_limit',
                      'solution_error_limit', 'condition_limit', 'input_origin',
                      'measurement_notes'}, 'solver conditioning')
    _origin(data)
    if type(data['matrix']) is not list or len(data['matrix']) != 2:
        raise ValueError('Use exactly a two by two matrix')
    for row in data['matrix']:
        _vector(row, 'matrix row')
    _vector(data['rhs'], 'right hand side')
    _vector(data['candidate'], 'candidate')
    for key in ('residual_limit', 'solution_error_limit'):
        _n(data[key], key, nonnegative=True)
    _n(data['condition_limit'], 'condition limit', positive=True)


def _validate_vr(data):
    base._fields(data, {'target_hz', 'frame_times_ms', 'timing_uncertainty_ms',
                      'input_origin', 'measurement_notes'}, 'VR frame pacing')
    _origin(data)
    rate = _n(data['target_hz'], 'target frequency', positive=True)
    if rate > 10000:
        raise ValueError('Target frequency must not exceed 10000 Hz')
    frames = data['frame_times_ms']
    if type(frames) is not list or not 1 <= len(frames) <= MAX_FRAMES:
        raise ValueError('Use one to 2048 frame times')
    for value in frames:
        if _n(value, 'frame time', nonnegative=True) > 1000000:
            raise ValueError('Frame time exceeds finite millisecond bound')
    if data['timing_uncertainty_ms'] is not None:
        _n(data['timing_uncertainty_ms'], 'timing uncertainty', nonnegative=True)


def _validate_offload(data):
    base._fields(data, {'setup_ms', 'local_ms_per_item', 'remote_compute_ms_per_item',
                      'transfer_ms_per_item', 'setup_uncertainty_ms',
                      'slope_uncertainty_ms_per_item', 'max_batch', 'input_origin',
                      'measurement_notes'}, 'batch offload')
    _origin(data)
    for key in ('setup_ms', 'local_ms_per_item', 'remote_compute_ms_per_item',
                'transfer_ms_per_item'):
        _n(data[key], key, nonnegative=True)
    for key in ('setup_uncertainty_ms', 'slope_uncertainty_ms_per_item'):
        if data[key] is not None:
            _n(data[key], key, nonnegative=True)
    base._integer(data['max_batch'], 1, MAX_BATCH, 'maximum batch')


def validate_request(payload):
    base._fields(payload, {'operation', 'source_refs', 'assumptions', 'data'},
                 'supplement request')
    if type(payload['operation']) is not str or payload['operation'] not in OPERATIONS:
        raise ValueError('Choose a fixed supplement operation')
    try:
        raw = base.canonical(payload)
    except (ValueError, TypeError, RecursionError, UnicodeError) as error:
        raise ValueError('Use finite serializable JSON') from error
    if len(raw) > MAX_BYTES:
        raise ValueError('Supplement request exceeds 64 KiB')
    refs = source_references(payload['source_refs'])
    assumptions = base._texts(payload['assumptions'], 12, 500, 'assumptions')
    {'solver_conditioning': _validate_solver, 'vr_frame_pacing': _validate_vr,
     'batch_offload': _validate_offload}[payload['operation']](payload['data'])
    return {**json.loads(raw), 'source_refs': refs, 'assumptions': assumptions}


def _product(matrix, vector):
    return [sum((a*x for a, x in zip(row, vector)), Fraction(0)) for row in matrix]


def _norm(vector):
    return max(map(abs, vector))


def _gaussian(matrix, rhs):
    """Exact, pivoted two-row elimination, independent of determinant formulas."""
    rows = [list(row) + [b] for row, b in zip(matrix, rhs)]
    if abs(rows[1][0]) > abs(rows[0][0]):
        rows.reverse()
    if rows[0][0] == 0:
        return None
    factor = rows[1][0] / rows[0][0]
    rows[1] = [y - factor*x for x, y in zip(rows[0], rows[1])]
    if rows[1][1] == 0:
        return None
    second = rows[1][2] / rows[1][1]
    first = (rows[0][2] - rows[0][1]*second) / rows[0][0]
    return [first, second]


def _solver(data):
    matrix = [_vector(row, 'matrix') for row in data['matrix']]
    rhs, candidate = _vector(data['rhs'], 'rhs'), _vector(data['candidate'], 'candidate')
    a, b = matrix[0]
    c, d = matrix[1]
    determinant = a*d - b*c
    residual_vector = [v-y for v, y in zip(_product(matrix, candidate), rhs)]
    residual = _norm(residual_vector)
    residual_pass = residual <= _n(data['residual_limit'], 'residual limit')
    result = {'determinant': _r(determinant), 'residual_infinity_norm': _r(residual),
              'residual_criterion_passed': residual_pass,
              'exact_decimal_inputs_assumed': True, 'input_perturbations_measured': False,
              'unique_solution': determinant != 0, 'candidate_accepted': False,
              'condition_number_norm': 'infinity', 'unit': 'dimensionless',
              'independent_method': 'pivoted rational Gaussian elimination versus Cramer determinants and substitution'}
    if determinant == 0:
        # Rank consistency in a two-row augmented matrix, including all-zero A.
        augmented_minors = [a*rhs[1]-c*rhs[0], b*rhs[1]-d*rhs[0]]
        inconsistent = any(augmented_minors) or not any((a,b,c,d)) and any(rhs)
        result.update({'decision': 'uncertain_singular_system',
                       'system_classification': 'inconsistent' if inconsistent else 'nonunique',
                       'condition_number_infinity': None, 'solution': None,
                       'independent_solution': None, 'solution_error_infinity_norm': None,
                       'solution_error_criterion_passed': None, 'condition_criterion_passed': False,
                       'independent_check_passed': False,
                       'missing_measurements': ['A unique nonsingular system or an explicit nonunique-solution policy is required.']})
        return result, False, False
    solution = _gaussian(matrix, rhs)
    independent = [(rhs[0]*d-b*rhs[1])/determinant,
                   (a*rhs[1]-rhs[0]*c)/determinant]
    inverse = [[d/determinant, -b/determinant], [-c/determinant, a/determinant]]
    matrix_norm = max(sum(map(abs, row)) for row in matrix)
    inverse_norm = max(sum(map(abs, row)) for row in inverse)
    condition = matrix_norm*inverse_norm
    inverse_columns = [_gaussian(matrix, [Fraction(1), Fraction(0)]),
                       _gaussian(matrix, [Fraction(0), Fraction(1)])]
    independently_derived_inverse = [list(row) for row in zip(*inverse_columns)]
    error = _norm([x-y for x, y in zip(candidate, independent)])
    # Independently derive candidate error by solving A*e = A*candidate - rhs.
    error_vector = _gaussian(matrix, residual_vector)
    independent_error = _norm(error_vector)
    checks = (solution == independent and inverse == independently_derived_inverse
              and _product(matrix, solution) == rhs
              and error == independent_error and error <= inverse_norm*residual)
    condition_pass = condition <= _n(data['condition_limit'], 'condition limit')
    error_pass = error <= _n(data['solution_error_limit'], 'solution error limit')
    accepted = bool(checks and residual_pass and error_pass and condition_pass)
    decision = ('accepted_for_exact_supplied_system' if accepted else
                'rejected_solution_error' if not error_pass else
                'rejected_residual' if not residual_pass else
                'uncertain_condition_limit' if not condition_pass else 'independent_check_failed')
    result.update({'decision': decision, 'system_classification': 'unique',
                   'solution': [_r(x) for x in solution],
                   'independent_solution': [_r(x) for x in independent],
                   'condition_number_infinity': _r(condition),
                   'condition_criterion_passed': condition_pass,
                   'solution_error_infinity_norm': _r(error),
                   'solution_error_criterion_passed': error_pass,
                   'independent_error_infinity_norm': _r(independent_error),
                   'residual_error_upper_bound': _r(inverse_norm*residual),
                   'residual_only_false_pass': residual_pass and not error_pass,
                   'candidate_accepted': accepted, 'independent_check_passed': checks,
                   'missing_measurements': ['Input uncertainty and physical relevance remain unverified.']})
    return result, bool(checks), bool(checks)


def _vr(data):
    times = [_n(x, 'frame time') for x in data['frame_times_ms']]
    rate = _n(data['target_hz'], 'target Hz')
    budget = Fraction(1000) / rate
    n = len(times)
    mean = sum(times, Fraction(0)) / n
    rank = (99*n+99)//100
    p99 = sorted(times)[rank-1]
    # Cross multiplication avoids sharing the division-based deadline criterion.
    missed = sum(t > budget for t in times)
    independently_missed = sum(t*rate > 1000 for t in times)
    p99_cdf_verified = sum(t < p99 for t in times) < rank <= sum(t <= p99 for t in times)
    mean_verified = mean*rate == sum((t*rate for t in times), Fraction(0))/n
    uncertainty = data['timing_uncertainty_ms']
    if uncertainty is None:
        definitely_missed, possibly_missed = None, None
        decision = 'uncertain_timing_error_unknown'
    else:
        uncertainty = _n(uncertainty, 'timing uncertainty')
        definitely_missed = sum(max(Fraction(0), t-uncertainty) > budget for t in times)
        possibly_missed = sum(t+uncertainty > budget for t in times)
        decision = ('failed_deadline_criterion' if definitely_missed else
                    'uncertain_boundary_overlap' if possibly_missed else
                    'within_deadline_for_supplied_trace')
    checks = missed == independently_missed and p99_cdf_verified and mean_verified
    result = {'decision': decision, 'target_hz': _r(rate), 'sample_count': n,
              'frame_budget_ms': _r(budget), 'mean_ms': _r(mean),
              'p99_nearest_rank_ms': _r(p99), 'p99_rank_one_based': rank,
              'missed_deadlines': missed, 'deadline_rule': 'strictly_greater_than_budget',
              'exactly_on_deadline_count': sum(t == budget for t in times),
              'definitely_missed_deadlines': definitely_missed,
              'possibly_missed_deadlines': possibly_missed,
              'mean_only_false_pass': mean <= budget and missed > 0,
              'independent_check_passed': checks,
              'independent_method': 'deadline cross multiplication and empirical-CDF order statistic check',
              'independent_missed_deadlines': independently_missed,
              'p99_cdf_criterion_passed': p99_cdf_verified,
              'headset_measurement_attested': False, 'future_deadlines_guaranteed': False,
              'missing_measurements': ['Hardware timing, clock accuracy, presentation scheduling and future trace behavior are not attested.']}
    return result, checks, checks


def _strict_first(setup, saving):
    if saving <= 0:
        return None
    crossing = setup/saving
    return max(1, crossing.numerator//crossing.denominator+1)


def _offload(data):
    setup = _n(data['setup_ms'], 'setup')
    local = _n(data['local_ms_per_item'], 'local cost')
    compute = _n(data['remote_compute_ms_per_item'], 'remote compute')
    transfer = _n(data['transfer_ms_per_item'], 'transfer')
    remote = compute+transfer
    saving = local-remote
    maximum = data['max_batch']
    first = _strict_first(setup, saving)
    # Independent finite enumeration evaluates uncombined per-route totals.
    enumerated = None
    examined = 0
    for n in range(1, maximum+1):
        examined += 1
        if setup+compute*n+transfer*n < local*n:
            enumerated = n
            break
    within = first is not None and first <= maximum
    agreement = enumerated == (first if within else None)
    verified_first = bool(within and agreement)
    setup_error, slope_error = data['setup_uncertainty_ms'], data['slope_uncertainty_ms_per_item']
    robust_first = None
    if setup_error is None or slope_error is None:
        decision = 'uncertain_cost_error_unknown'
    else:
        worst_setup = setup+_n(setup_error, 'setup uncertainty')
        worst_saving = saving-_n(slope_error, 'inclusive slope uncertainty')
        robust_first = _strict_first(worst_setup, worst_saving)
        decision = ('no_nominal_offload_win' if first is None else
                    'uncertain_outside_bounded_search' if not within else
                    'uncertain_cost_intervals_overlap' if robust_first is None else
                    'uncertain_robust_threshold_outside_bound' if robust_first > maximum else
                    'strict_model_win_with_declared_uncertainty')
    at_first = None
    if first is not None:
        at_first = {'batch': first, 'local_ms': _r(local*first),
                    'offload_ms': _r(setup+remote*first),
                    'strict_win': setup+remote*first < local*first,
                    'previous_positive_batch_wins': first > 1 and setup+remote*(first-1) < local*(first-1)}
    result = {'decision': decision, 'setup_ms': _r(setup),
              'local_ms_per_item': _r(local), 'remote_compute_ms_per_item': _r(compute),
              'transfer_ms_per_item': _r(transfer), 'remote_including_transfer_ms_per_item': _r(remote),
              'nominal_saving_ms_per_item': _r(saving),
              'nominal_first_strict_win': first,
              'independently_enumerated_first_strict_win': enumerated,
              'verified_bounded_first_strict_win': first if verified_first else None,
              'robust_first_strict_win_under_declared_bounds': robust_first,
              'robust_threshold_evidence_status': 'computed_only' if robust_first is not None else 'unresolved',
              'at_nominal_first': at_first, 'enumeration_limit': maximum,
              'batches_examined': examined, 'independent_check_passed': agreement,
              'independent_method': 'strict rational inequality versus uncombined-cost finite enumeration',
              'slope_uncertainty_meaning': 'Inclusive absolute bound on local cost minus remote compute and transfer per item.',
              'actual_route_selected': None, 'work_dispatched': False,
              'hardware_performance_measured': False,
              'missing_measurements': ['No hardware timing provenance, contention or transfer-volume scaling is attested.']}
    # A finite search agrees even when a global crossing lies outside its bound;
    # never label that unvisited crossing verified.
    return result, bool(agreement and (within or first is None)), verified_first


def protocol(operation=None):
    if operation is not None and operation not in OPERATIONS:
        raise ValueError('Unknown supplement operation')
    return {'schema': SCHEMA, 'version': 1, 'operations': list(OPERATIONS),
            'request_fields': ['operation', 'source_refs', 'assumptions', 'data'],
            'source_reference_schema': 'scientific_pieces.source_references',
            'max_request_and_report_bytes': MAX_BYTES, 'matrix_dimension': 2,
            'max_frame_samples': MAX_FRAMES, 'max_enumerated_batches': MAX_BATCH,
            'numeric_bounds': {'absolute_input_maximum': 10**12,
                               'input_denominator_maximum': 10**18,
                               'decimal_source_characters': 64,
                               'absolute_decimal_exponent_maximum': 18},
            'policy': POLICY, 'pure': True, 'execution_authority': False,
            'physical_outcome_established': False, 'paid_services_used': False}


def analyze(payload):
    request = validate_request(payload)
    operation = request['operation']
    result, verified, solved = {'solver_conditioning': _solver, 'vr_frame_pacing': _vr,
                                'batch_offload': _offload}[operation](request['data'])
    scope = {
        'solver_conditioning': 'Exact reference solution and candidate error for the supplied matrix only; candidate acceptance is a separate criterion.',
        'vr_frame_pacing': 'Exact supplied-trace aggregates and nominal deadline counts only; uncertain timing is not established deadline compliance.',
        'batch_offload': 'Nominal break-even inside the finite search only; any robust uncertainty threshold is computed and not independently enumerated.'
    }[operation]
    report = {'schema': SCHEMA, 'status': 'bounded_calculation_report', 'operation': operation,
              'state': 'verified' if verified else 'computed', 'applied': False,
              'request_sha256': base.digest(request), 'protocol_sha256': base.digest(protocol()),
              'source_refs': request['source_refs'], 'assumptions': request['assumptions'],
              'input_origin': request['data']['input_origin'],
              'measurement_notes': request['data']['measurement_notes'], 'result': result,
              'independent_evidence': {'scope': 'Independent arithmetic checks of the supplied finite model only.',
                                       'computational_check_passed': verified,
                                       'input_provenance_independently_verified': False},
              'states': {'proposed': True, 'computed': True, 'solved': solved,
                         'applied': False, 'verified': verified},
              'solved_scope': scope if solved else 'No solution established within the stated criterion and bounded search.',
              'verification_scope': scope if verified else 'No independently verified solution is claimed.',
              'verified_scope': 'Explicit computational subclaims only' if verified else 'Not verified',
              'applied_correctly': False, 'external_change_applied': False,
              'physical_outcome_established': False, 'wish_achievement_established': False,
              'execution_authority': False, 'automatic_external_submission': False,
              'production_models_changed': False,
              'limitations': ['Source references and checksums do not establish truth or permissions.',
                              'Exact decimal inputs are treated as rational numbers; real input error is not measured.',
                              'Candidate acceptance is only for the stated finite model and criteria.',
                              'Applied-correctly requires observing the intended result in its target environment.']}
    if len(base.canonical(report)) > MAX_BYTES:
        raise ValueError('Supplement report exceeds 64 KiB')
    return report


def examples():
    source = {'source_id': 'export_supplement_fixture', 'source_sha256': '0'*64,
              'passage': 'Synthetic supplement fixture; replace placeholder hashes with local registered provenance.',
              'excerpt_sha256': '0'*64}
    def wrap(operation, data):
        return {'operation': operation, 'source_refs': [dict(source)],
                'assumptions': ['Synthetic exact inputs, not hardware measurements or current historical instructions.'],
                'data': {**data, 'input_origin': 'synthetic_model',
                         'measurement_notes': 'Known-answer synthetic fixture from Export-Supplement-Checks-20261203.py.'}}
    return [wrap('solver_conditioning', {'matrix': [[1, 1], [1, '1.00000001']],
                'rhs': [2, '2.00000001'], 'candidate': [2, 0],
                'residual_limit': '0.0000001', 'solution_error_limit': '0.1',
                'condition_limit': 1000000000}),
            wrap('vr_frame_pacing', {'target_hz': 90, 'frame_times_ms': [10]*89+[100],
                'timing_uncertainty_ms': 0}),
            wrap('batch_offload', {'setup_ms': 400, 'local_ms_per_item': 1,
                'remote_compute_ms_per_item': '0.25', 'transfer_ms_per_item': '0.15',
                'setup_uncertainty_ms': 0, 'slope_uncertainty_ms_per_item': 0,
                'max_batch': 2000})]
