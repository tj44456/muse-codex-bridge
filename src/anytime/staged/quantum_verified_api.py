"""Bounded local calculations, no IO, provider calls, device control, or user code."""
import base64
import binascii
from fractions import Fraction
from hashlib import sha256
import math
import time

MAX_WIDTH = 10
MAX_DATA_BYTES = 1048576
MAX_CANDIDATES = 1 << 40
COST_FIELDS = frozenset({
    'quantum_setup', 'quantum_input_transfer', 'quantum_oracle_per_iteration',
    'quantum_other_per_iteration', 'quantum_measurement_per_attempt',
    'quantum_verification_per_attempt', 'quantum_apply',
    'classical_setup', 'classical_query', 'classical_verification', 'classical_apply',
})

def _keys(value, allowed, required):
    if type(value) is not dict or set(value) - allowed or not required <= set(value):
        raise ValueError('Wrong fields; unknown fields and incomplete requests are rejected')

def _integer(value, lo, hi, field):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(field + ' must be an integer in the supported finite range')
    return value

def _number(value, lo, hi, field):
    if type(value) not in (int, float) or not lo <= value <= hi or not math.isfinite(value):
        raise ValueError(field + ' must be a finite number in the supported range')
    return float(value)

def _independent_parity(mask, value, width=8):
    total = 0
    for bit in range(width):
        if (mask // (2 ** bit)) % 2:
            total += (value // (2 ** bit)) % 2
    return total % 2

def _walsh_hadamard(state):
    size = len(state)
    stride = 1
    scale = math.sqrt(0.5)
    while stride < size:
        for start in range(0, size, 2 * stride):
            for left in range(start, start + stride):
                right = left + stride
                a, b = state[left], state[right]
                state[left], state[right] = (a + b) * scale, (a - b) * scale
        stride *= 2

def _base(operation):
    return {
        'schema': 'quantum.verified-calculation/v1',
        'operation': operation,
        'status': 'computed',
        'states': {'proposed': True, 'computed': True, 'solved': False, 'applied': False, 'verified': False},
        'backend': 'local_classical_simulator',
        'result': {}, 'evidence': {}, 'assumptions': [], 'limitations': [],
    }

def _bv(request):
    _keys(request, {'operation', 'width', 'mask', 'truth_table'}, {'operation', 'width'})
    width = _integer(request['width'], 1, MAX_WIDTH, 'width')
    size = 1 << width
    if ('mask' in request) == ('truth_table' in request):
        raise ValueError('Supply exactly one of mask and truth_table')
    if 'mask' in request:
        mask = _integer(request['mask'], 0, size - 1, 'mask')
        table = [_independent_parity(mask, value, width) for value in range(size)]
        supplied = 'known-mask fixture; oracle is constructed classically from the supplied mask'
    else:
        table = request['truth_table']
        if type(table) is not list or len(table) != size or any(type(bit) is not int or bit not in (0, 1) for bit in table):
            raise ValueError('truth_table must contain exactly 2**width integer zero/one values')
        table = list(table)
        supplied = 'explicit classical truth table; not a hardware quantum-access oracle'
    state = [1.0] + [0.0] * (size - 1)
    _walsh_hadamard(state)
    # One modeled coherent phase oracle. The simulator actually reads every table entry.
    for value in range(size):
        if table[value]:
            state[value] = -state[value]
    _walsh_hadamard(state)
    probabilities = [amp * amp for amp in state]
    candidate = max(range(size), key=probabilities.__getitem__)
    classical_mask = sum(table[1 << bit] << bit for bit in range(width))
    mismatches = [value for value in range(size) if (classical_mask & value).bit_count() % 2 != table[value]]
    norm_error = abs(math.fsum(probabilities) - 1)
    exact_integer_spectrum = [sum((-1 if table[value] else 1) *
                                (-1 if (k & value).bit_count() % 2 else 1)
                                for value in range(size)) for k in (candidate,)]
    exact_probability = Fraction(exact_integer_spectrum[0] ** 2, size ** 2)
    verified = (not mismatches and candidate == classical_mask and norm_error <= 1e-10 and
                abs(probabilities[candidate] - 1.0) <= 1e-10 and exact_probability == 1)
    result = _base('bernstein_vazirani')
    result['status'] = 'verified' if verified else 'uncertain'
    result['states'].update(solved=verified, verified=verified)
    result['result'] = {
        'width': width,
        'recovered_mask': candidate if verified else None,
        'candidate_mask': candidate,
        'candidate_binary': format(candidate, f'0{width}b'),
        'simulated_candidate_probability': probabilities[candidate],
        'exact_candidate_probability': f'{exact_probability.numerator}/{exact_probability.denominator}',
        'model_quantum_oracle_queries': 1,
        'classical_identification_queries': width,
    }
    result['evidence'] = {
        'oracle_table_sha256': sha256(bytes(table)).hexdigest(),
        'oracle_input_kind': supplied,
        'classical_mask': classical_mask,
        'parity_promise_verified': not mismatches,
        'mismatch_count': len(mismatches),
        'first_mismatches': mismatches[:16],
        'independent_table_values_checked': size,
        'exact_integer_spectrum_check': exact_integer_spectrum[0],
        'state_norm_error': norm_error,
        'simulator_phase_table_reads': size,
        'actual_hardware_queries': 0,
    }
    result['assumptions'] = [
        'The ideal BV query claim assumes a promised linear parity function with no constant offset.',
        'The one-query algorithm requires coherent phase-oracle access; ordinary classical interfaces do not provide it.',
        'Simulation constructs or reads the whole finite oracle table and performs verification separately.',
    ]
    result['limitations'] = [
        'This is a classical simulation with a known mask or supplied truth table, not a demonstrated end-to-end speedup.',
        'No external program, physical device, model weights, or broader wish was changed.',
    ]
    if not verified:
        result['limitations'].append('The parity promise or independent certainty check failed; no recovered rule is accepted.')
    return result

def _transform(request):
    _keys(request, {'operation', 'mask', 'data_base64'}, {'operation', 'mask', 'data_base64'})
    mask = _integer(request['mask'], 0, 255, 'mask')
    encoded = request['data_base64']
    if type(encoded) is not str or len(encoded) > ((MAX_DATA_BYTES + 2) // 3) * 4:
        raise ValueError('data_base64 exceeds the one-MiB decoded limit')
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError('Invalid base64') from exc
    if len(raw) > MAX_DATA_BYTES or base64.b64encode(raw).decode('ascii') != encoded:
        raise ValueError('Base64 must be canonical and contain at most one MiB')
    recovered = _bv({'operation': 'bernstein_vazirani', 'width': 8, 'mask': mask})
    if recovered['status'] != 'verified':
        raise ValueError('Rule recovery not verified')
    actual_mask = recovered['result']['recovered_mask']
    table = bytes((actual_mask & value).bit_count() % 2 for value in range(256))
    independent = bytes(_independent_parity(mask, value) for value in range(256))
    if table != independent:
        raise ValueError('Independent rule verification failed')
    output = raw.translate(table)
    expected = bytes(independent[value] for value in raw)
    if output != expected:
        raise ValueError('Independent output verification failed')
    result = _base('parity_transform')
    result['status'] = 'verified'
    result['states'].update(solved=True, verified=True)
    result['result'] = {'mask': actual_mask, 'bytes': len(output), 'ones': sum(output),
                        'output_base64': base64.b64encode(output).decode('ascii')}
    result['evidence'] = {'input_sha256': sha256(raw).hexdigest(), 'output_sha256': sha256(output).hexdigest(),
                          'independent_bytes_checked': len(raw), 'independent_rule_cases': 256,
                          'application_observed': False, 'no_files_written': True,
                          'bv_oracle_sha256': recovered['evidence']['oracle_table_sha256']}
    result['assumptions'] = recovered['assumptions']
    result['limitations'] = ['The returned bytes are verified in memory only. Applied status requires a separate target write and observed readback.',
                             'The source is processed only as bytes; its instructions, if any, are never executed.',
                             'No physical quantum speedup or broader wish outcome is established.']
    return result

def _grover(request):
    _keys(request, {'operation', 'candidate_count', 'marked_count', 'target_success', 'costs_seconds'},
          {'operation', 'candidate_count', 'marked_count'})
    n = _integer(request['candidate_count'], 1, MAX_CANDIDATES, 'candidate_count')
    marked = _integer(request['marked_count'], 1, n, 'marked_count')
    if n & (n - 1):
        raise ValueError('candidate_count must be a power of two for this model')
    target = _number(request.get('target_success', 0.99), 0.5, 0.999999, 'target_success')
    theta = math.asin(math.sqrt(marked / n))
    estimate = math.pi / (4 * theta) - 0.5
    choices = sorted({max(0, math.floor(estimate)), max(0, math.ceil(estimate))})
    scored = [(math.sin((2 * r + 1) * theta) ** 2, r) for r in choices]
    probability, iterations = max(scored, key=lambda x: (x[0], -x[1]))
    probability = min(1.0, max(0.0, probability))
    attempts = 1 if probability >= target else math.ceil(math.log1p(-target) / math.log1p(-probability))
    achieved = 1.0 if probability == 1 else -math.expm1(attempts * math.log1p(-probability))
    expected_classical = Fraction(n + 1, marked + 1)
    random_probability = marked / n
    classical_target_queries = 1 if marked == n else math.ceil(math.log1p(-target) / math.log1p(-random_probability))
    classical_target_success = 1.0 if marked == n else -math.expm1(classical_target_queries * math.log1p(-random_probability))
    result = _base('grover_cost_model')
    result['backend'] = 'classical_evaluation_of_theoretical_model'
    result['result'] = {
        'candidate_count': n, 'marked_count': marked, 'iterations_per_attempt': iterations,
        'success_probability_per_attempt': probability, 'independent_attempts': attempts,
        'combined_success_probability': achieved, 'target_success_probability': target,
        'model_oracle_queries': iterations * attempts,
        'verification_queries': attempts,
        'classical_expected_queries_without_replacement': float(expected_classical),
        'classical_expected_queries_exact': f'{expected_classical.numerator}/{expected_classical.denominator}',
        'classical_worst_case_queries': n - marked + 1,
        'classical_target_queries_with_replacement': classical_target_queries,
        'classical_target_probability_with_replacement': classical_target_success,
        'cost_comparison': None,
    }
    result['evidence'] = {
        'iteration_candidates': choices, 'actual_hardware_queries': 0,
        'query_model': 'Known number of marked states; ideal uniform search; first success peak.',
        'full_costs_provided': 'costs_seconds' in request, 'measured_hardware_speedup': False,
    }
    if 'costs_seconds' in request:
        costs = request['costs_seconds']
        _keys(costs, COST_FIELDS, COST_FIELDS)
        costs = {key: _number(costs[key], 0, 1e12, key) for key in COST_FIELDS}
        quantum = (costs['quantum_setup'] + costs['quantum_input_transfer'] +
                   attempts * (iterations * (costs['quantum_oracle_per_iteration'] + costs['quantum_other_per_iteration']) +
                               costs['quantum_measurement_per_attempt'] + costs['quantum_verification_per_attempt']) + costs['quantum_apply'])
        classical = (costs['classical_setup'] + float(expected_classical) * costs['classical_query'] +
                     costs['classical_verification'] + costs['classical_apply'])
        classical_fixed_confidence = (costs['classical_setup'] + classical_target_queries * costs['classical_query'] +
                                     costs['classical_verification'] + costs['classical_apply'])
        result['result']['cost_comparison'] = {
            'quantum_model_seconds': quantum, 'classical_model_expected_seconds': classical,
            'modeled_faster_route': 'quantum' if quantum < classical else 'classical' if classical < quantum else 'tie',
            'quantum_over_classical_ratio': quantum / classical if classical else None,
            'expected_comparison_basis': 'Quantum fixed target-confidence budget versus classical expected stopping cost. Different cost statistics; not a matched performance benchmark.',
            'classical_model_target_confidence_with_replacement_seconds': classical_fixed_confidence,
            'modeled_faster_route_vs_fixed_confidence_with_replacement': ('quantum' if quantum < classical_fixed_confidence else
                                                                       'classical' if classical_fixed_confidence < quantum else 'tie'),
            'fixed_confidence_comparison_basis': 'Same requested ideal success threshold; classical independent sampling with replacement is a conservative baseline, not an optimal or structured classical solver.',
            'costs_kind': 'supplied assumptions, not measurements verified by this API',
            'eligible_for_automatic_route_selection': False,
        }
        result['evidence']['cost_inputs_seconds'] = costs
    result['assumptions'] = [
        'A known positive marked-state count and an efficient coherent reversible checker are required.',
        'The classical baseline samples without replacement; structured classical algorithms may be much faster.',
        'Attempts are independent ideal trials; real noise, queue delays, error correction and oracle construction need separate measurements.',
        'All costs must include applicable queue/oracle construction, output transfer, reset and error-correction overhead within the provided aggregate components. Input preparation is reused across attempts in this model.',
    ]
    result['limitations'] = ['Theoretical query/cost calculation, not a device scheduler, tested physical result, speed guarantee or applied solution.',
                             'Missing or assumed costs cannot establish an end-to-end quantum advantage.',
                             'Expected classical stopping cost and fixed-confidence quantum budgets have different success/cost statistics; inspect comparison_basis before comparing them.']
    return result

def run_calculation(request):
    started = time.perf_counter()
    if type(request) is not dict:
        raise ValueError('Request must be an object')
    operation = request.get('operation')
    if operation == 'bernstein_vazirani':
        result = _bv(request)
    elif operation == 'parity_transform':
        result = _transform(request)
    elif operation == 'grover_cost_model':
        result = _grover(request)
    else:
        raise ValueError('Unsupported fixed operation')
    result['evidence']['local_api_elapsed_seconds'] = time.perf_counter() - started
    result['evidence']['timing_scope'] = 'This local API call before JSON serialization; not physical quantum hardware or full client/device timing.'
    return result
