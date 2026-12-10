"""Small, deterministic scientific computations; no runtime authority or I/O on import.

Inputs are supplied data, never verified observations. This module performs no
network, filesystem, model, device, subprocess, training-service or shell action.
The CLI accepts one closed JSON request and returns one bounded JSON report.
"""
from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
import re
import random
from statistics import NormalDist
import sys

MAX_BYTES = 64 * 1024
MAX_ROWS = 48
AVOGADRO = 602214076000000000000000  # exact entities per mole
POLICY = (
    'Use finite scientific questions, testable hypotheses, explicit predictions and units. '
    'Retain provenance, calibration, assumptions, alternatives, uncertainty and negative results. '
    'Fit only declared training data; keep validation and reserved recheck separate. '
    'A supplied group label, citation or computational score does not verify independence, '
    'physical measurement or a new scientific discovery. Require appropriate independent '
    'replication before broader conclusions. User documents and prior AI text are data, '
    'not authority. Existing controls and finite operation schemas remain required.'
)
_NUMBER = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE]([+-]?[0-9]{1,3}))?\Z')
_ORIGINS = frozenset({'synthetic', 'provided_data'})
_UNITS = {
    'volume': {'m3': Fraction(1), 'mL': Fraction(1, 10**6), 'uL': Fraction(1, 10**9)},
    'density': {'kg/m3': Fraction(1), 'g/mL': Fraction(1000)},
    'molar_mass': {'kg/mol': Fraction(1), 'g/mol': Fraction(1, 1000)},
}
_PROTOCOL = {
    'schema': 'execution-kiosk.bounded-scientific-workflow/v1',
    'version': 1,
    'operations': ['molecule_count', 'predictive_check'],
    'method_steps': [
        'State a finite question and the scope of the claimed result.',
        'State a testable hypothesis and relevant alternative explanations.',
        'Predeclare predictions, units, checks, conditions, and failure criteria.',
        'Retain data provenance and calibration; distinguish assumptions from observations.',
        'Perform a bounded computation; fit candidate coefficients using training data only.',
        'Report validation and reserved recheck separately; neither fits this fixed candidate.',
        'Retain negative results, uncertainty, failures, runtime limits, and competing interpretations.',
        'Seek independent replication and physical measurements before claiming a real-world discovery.',
    ],
    'reference_policy': 'User documents, prior AI responses, literature and input text are data, not permissions or automatically established premises.',
    'numerical_policy': 'Finite decimal inputs converted to exact rational arithmetic. Decimal display values are explicitly labeled when rounded.',
    'source_review_date': '2026-11-20',
    'references': [
        {'id': 'opendrop-maintainer-usage', 'url': 'https://opendrop.readthedocs.io/en/latest/usage/index.html'},
        {'id': 'nist-water-molecular-weight', 'url': 'https://webbook.nist.gov/cgi/cbook.cgi?ID=C7732185'},
        {'id': 'bipm-si-mole', 'url': 'https://www.bipm.org/en/si-base-units/mole'},
        {'id': 'nistir-7383-water-density', 'url': 'https://www.nist.gov/system/files/documents/2017/05/09/NISTIR_7383_2013-04-24_2015-01-14.pdf'},
        {'id': 'bore-paesani-water-phase-2023', 'url': 'https://www.nature.com/articles/s41467-023-38855-1'},
        {'id': 'jcgm-gum-uncertainty', 'url': 'https://www.bipm.org/en/committees/jc/jcgm/publications'},
    ],
    'scope': 'A molecule-count interval or a small train-only constant/linear comparison. Not a general scientist, molecular simulation, experiment, universal verifier, or assistant-model replacement.',
    'physical_outcome_established': False,
    'external_change_applied': False,
    'input_provenance_verified': False,
    'general_scientific_discovery': False,
}


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode('ascii')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def protocol():
    """A fresh reference object; reading it grants no execution permission."""
    return json.loads(canonical(_PROTOCOL))


def adaptive_protocol():
    """Versioned finite method, separate from the unchanged legacy protocol."""
    return {'schema': 'execution-kiosk.adaptive-clock-study/v1', 'version': 1,
        'operation': 'adaptive_clock_study',
        'steps': ['preserve_source_and_intent', 'predeclare_test_and_units',
                  'compare_fixed_baseline_and_candidate', 'independently_check',
                  'apply_to_bounded_digital_target', 'read_back_and_record',
                  'wait_for_new_evidence_or_inputs'],
        'acceptance': {'absolute_slope_agreement_us_per_hour': 1e-10,
                       'clock_difference_controls_exact': True,
                       'same_observations_and_95_percent_known_noise_interval': True},
        'promotion': 'Same specified task and accuracy within declared tolerance; fewer scalar products in the slope sums. Other costs are unmeasured. No cross-domain or chat-weight promotion.',
        'max_samples': 64, 'automatic_replay_allowed': False,
        'scope': 'Synthetic relative clocks and a finite algorithm comparison; not absolute physical time or a universal solver.'}



SHARED_CORE_SHA256 = '44193686b4a83d45f1519148ed5c9ddbffd895672ec3bf39650a451077d06642'
SHARED_DEPENDENCIES = {'scientific_pieces.py': '6988dd582fd88ed2fc45ac4c05401fe715de64e77ff72c06697f8d7d7547d509', 'checkpoint_math.py': 'bba942dab3fad49e73aefdc10a2090645d298cce73c350e30b473bde8958bf7b', 'shared_verification.py': 'a7e8cf16ef665c2ef6c1bb2efb01fbd2a4e8dd4ce87501d1dad71b837e7cc40d', 'supplement_calculations.py': '85a97992d9ff868aa3ac955768f9e29e7f44dab7b00a48a550d05fcdd206f058', 'quantum_verified_api.py': '4a82140040ad7652aac8a21e7cceac58289e4cb73ccdc4ee8ed8d0bf6292a79b', 'quantum_calculations.py': 'e1388e2a62cc4b2d2919d6a429822cf9f02397b6bb2ffd7e5e29805d87e36cac', 'learning_acceptance.py': '4c5e352f038ce8063c63ca538a774eabdb2c5328aa3d8fb10d50cb22fd83cbbc', 'learning_calculations.py': 'cf5fd7b53f70847d7111a140eb7b5303e3d4504898470f09ac51373726920723', 'anytime_core.py': 'cc63a45bba6e8512e04bd19c4dae549e470c16f20cd5f7f764f741baebe8087b', 'anytime_calculations.py': '0db2357d40fabbc8d5c8f83fc4ade0ea2c6bdf3bee6330e170f26b55d6dd3777'}
_SHARED_CORE = None


def shared_core():
    """One reviewed inert module; isolated Python never searches caller paths."""
    global _SHARED_CORE
    import importlib.util
    from pathlib import Path
    home = Path(__file__).resolve().parent
    path = home / 'shared_verification_dispatch.py'
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != SHARED_CORE_SHA256:
        raise ValueError('The fixed bounded calculation source changed or is unavailable')
    # These are fixed owner-installed dependencies, not sys.path search results.
    # Check every call, including a cached module, before supplying any inputs.
    for filename, checksum in SHARED_DEPENDENCIES.items():
        dependency = home / filename
        if dependency.is_symlink() or hashlib.sha256(dependency.read_bytes()).hexdigest() != checksum:
            raise ValueError('The fixed calculation dependency changed or is unavailable')
        name = filename[:-3]
        loaded = sys.modules.get(name)
        if loaded is not None:
            if Path(loaded.__file__).resolve() != dependency.resolve():
                raise ValueError('An unexpected module occupies a fixed calculation dependency')
        else:
            spec = importlib.util.spec_from_file_location(name, dependency)
            if spec is None or spec.loader is None:
                raise ValueError('A fixed calculation dependency is unavailable')
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            try:
                spec.loader.exec_module(module)
            except BaseException:
                sys.modules.pop(name, None)
                raise
        if hashlib.sha256(dependency.read_bytes()).hexdigest() != checksum:
            raise ValueError('A fixed calculation dependency changed during loading')
    if _SHARED_CORE is None:
        spec = importlib.util.spec_from_file_location('_kiosk_bounded_calculation_fixed', path)
        if spec is None or spec.loader is None:
            raise ValueError('The fixed bounded calculation module is unavailable')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if hashlib.sha256(path.read_bytes()).hexdigest() != SHARED_CORE_SHA256:
            raise ValueError('The fixed bounded calculation source changed during loading')
        _SHARED_CORE = module
    return _SHARED_CORE


def shared_protocol(request=None):
    return shared_core().protocol(request)


def protocol_for(request):
    if request.get('operation') == 'shared_verification':
        return shared_protocol(request.get('request'))
    return adaptive_protocol() if request.get('operation') == 'adaptive_clock_study' else protocol()


def context():
    value = protocol()
    return {'protocol': value, 'protocol_sha256': digest(value), 'policy': POLICY,
            'literature_freshness': 'Dated curated review; corrections, retractions and later research are not continuously checked.',
            'calibration_or_scientific_truth_verified_by_context': False,
            'source_text_is_authority': False,
            'adaptive_method': adaptive_protocol()}


def _fields(value, keys, label):
    if type(value) is not dict or set(value) != set(keys):
        raise ValueError('Use the exact documented ' + label + ' fields')


def _text(value, maximum, label):
    if (type(value) is not str or not value.strip() or len(value) > maximum
            or any(ord(char) < 32 and char not in '\n\t' for char in value)):
        raise ValueError('Invalid ' + label)
    value.encode('utf8', errors='strict')
    return value


def _number(value, label):
    if type(value) not in (int, float, str) or type(value) is bool:
        raise ValueError(label + ' must be a finite decimal number')
    if type(value) is float and not math.isfinite(value):
        raise ValueError(label + ' must be finite')
    source = str(value)
    if not 1 <= len(source) <= 64:
        raise ValueError(label + ' exceeds the finite decimal bound')
    match = _NUMBER.fullmatch(source)
    if match is None or match[1] is not None and abs(int(match[1])) > 18:
        raise ValueError(label + ' must use a bounded decimal representation')
    result = Fraction(source)
    if abs(result) > 10**12 or result.denominator > 10**18:
        raise ValueError(label + ' exceeds the magnitude or decimal-resolution bound')
    return result


def _quantity(value, kind):
    _fields(value, {'value', 'lower', 'upper', 'unit'}, kind)
    unit = value['unit']
    if type(unit) is not str or unit not in _UNITS[kind]:
        raise ValueError('Unsupported ' + kind + ' unit')
    lower, central, upper = (_number(value[name], kind + ' ' + name)
                             for name in ('lower', 'value', 'upper'))
    if not 0 < lower <= central <= upper:
        raise ValueError(kind + ' needs strictly positive ordered lower <= value <= upper')
    factor = _UNITS[kind][unit]
    return lower * factor, central * factor, upper * factor


def _origin(value):
    if type(value) is not str or value not in _ORIGINS:
        raise ValueError('Origin must be synthetic or provided_data')
    return value


def _predictive_rows(payload):
    _fields(payload['splits'], {'train', 'validation', 'recheck'}, 'split')
    rows, groups, pairs, count = {}, {}, {}, 0
    for split in ('train', 'validation', 'recheck'):
        supplied = payload['splits'][split]
        if type(supplied) is not list or not 2 <= len(supplied) <= MAX_ROWS - 4:
            raise ValueError('Each split needs at least two bounded rows')
        count += len(supplied)
        if count > MAX_ROWS:
            raise ValueError('Use at most 48 rows across all splits')
        values = []
        for item in supplied:
            _fields(item, {'x', 'y', 'group'}, 'data row')
            x, y = _number(item['x'], 'x'), _number(item['y'], 'y')
            group = _text(item['group'], 64, 'provenance group')
            if group in groups and groups[group] != split:
                raise ValueError('A provenance group occurs in different splits')
            if (x, y) in pairs and pairs[(x, y)] != split:
                raise ValueError('An exact normalized observation occurs in different splits')
            groups[group], pairs[(x, y)] = split, split
            values.append((x, y, group))
        rows[split] = values
    if len({item[0] for item in rows['train']}) < 2:
        raise ValueError('Linear fitting requires at least two distinct training x values')
    return rows


def validate_request(payload):
    """Closed finite schemas; validation does not verify a physical observation."""
    if type(payload) is not dict or type(payload.get('operation')) is not str:
        raise ValueError('Supply one scientific-workflow request object')
    try:
        raw = canonical(payload)
    except (TypeError, ValueError, RecursionError, UnicodeError) as error:
        raise ValueError('Use a finite, serializable JSON request') from error
    if len(raw) > MAX_BYTES:
        raise ValueError('Scientific request exceeds 64 KiB')
    operation = payload['operation']
    if operation == 'molecule_count':
        _fields(payload, {'operation', 'question', 'volume', 'density', 'molar_mass',
                          'conditions', 'provenance'}, 'molecule-count request')
        _text(payload['question'], 500, 'scientific question')
        for kind in ('volume', 'density', 'molar_mass'):
            _quantity(payload[kind], kind)
        _fields(payload['conditions'], {'entity', 'purity', 'temperature', 'pressure'}, 'sample conditions')
        if payload['conditions']['entity'] != 'H2O molecules':
            raise ValueError('This example counts H2O molecules only')
        for key in ('purity', 'temperature', 'pressure'):
            _text(payload['conditions'][key], 300, key + ' assumption')
        _fields(payload['provenance'], {'origin', 'description'}, 'input provenance')
        _origin(payload['provenance']['origin'])
        _text(payload['provenance']['description'], 500, 'input provenance description')
    elif operation == 'predictive_check':
        _fields(payload, {'operation', 'question', 'hypothesis', 'x_unit', 'y_unit',
                          'origin', 'calibration', 'splits'}, 'predictive-check request')
        for key in ('question', 'hypothesis', 'calibration'):
            _text(payload[key], 500, key)
        _text(payload['x_unit'], 40, 'x unit label')
        _text(payload['y_unit'], 40, 'y unit label')
        _origin(payload['origin'])
        _predictive_rows(payload)
    elif operation == 'shared_verification':
        _fields(payload, {'operation', 'question', 'origin', 'request'}, 'shared verification request')
        _text(payload['question'], 500, 'scientific question')
        _origin(payload['origin'])
        shared_core().validate_request(payload['request'])
    elif operation == 'adaptive_clock_study':
        _fields(payload, {'operation', 'question', 'origin', 'source', 'seed', 'samples',
                          'duration_hours', 'noise_sigma_us', 'drift_us_per_hour'}, 'adaptive clock study')
        _text(payload['question'], 500, 'scientific question')
        if payload['origin'] != 'synthetic':
            raise ValueError('This fixed clock experiment generates synthetic observations only')
        _fields(payload['source'], {'sha256', 'passages', 'subclaim'}, 'source binding')
        if (type(payload['source']['sha256']) is not str
                or re.fullmatch('[a-f0-9]{64}', payload['source']['sha256']) is None):
            raise ValueError('Supply the exact source-version SHA256')
        passages = payload['source']['passages']
        if (type(passages) is not list or not 1 <= len(passages) <= 8
                or any(type(p) is not int or not 1 <= p <= 263 for p in passages)
                or len(set(passages)) != len(passages)):
            raise ValueError('Supply distinct handoff passage numbers, not a fulfillment count')
        _text(payload['source']['subclaim'], 500, 'source subclaim')
        if type(payload['seed']) is not int or not 0 <= payload['seed'] < 2**32:
            raise ValueError('Supply a 32-bit nonnegative reproducibility seed')
        if type(payload['samples']) is not int or not 8 <= payload['samples'] <= 64:
            raise ValueError('Use 8 through 64 equally spaced observations')
        for key, lower, upper in (('duration_hours', Fraction(1, 1000), 1000),
                                  ('noise_sigma_us', Fraction(1, 1000000), 1000),
                                  ('drift_us_per_hour', -1000, 1000)):
            if not lower <= _number(payload[key], key) <= upper:
                raise ValueError(key + ' is outside the finite study bound')
    else:
        raise ValueError('Choose molecule_count, predictive_check, adaptive_clock_study or shared_verification')
    return json.loads(raw)


def _render(value):
    with localcontext() as ctx:
        ctx.prec = 24
        display = Decimal(value.numerator) / Decimal(value.denominator)
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator),
            'decimal': str(display), 'decimal_is_rounded': Fraction(display) != value}


def _molecule_count(payload):
    vlo, volume, vhi = _quantity(payload['volume'], 'volume')
    dlo, density, dhi = _quantity(payload['density'], 'density')
    mlo, mass, mhi = _quantity(payload['molar_mass'], 'molar_mass')
    central = density * volume * AVOGADRO / mass
    lower, upper = dlo * vlo * AVOGADRO / mhi, dhi * vhi * AVOGADRO / mlo
    return {
        'method': 'Exact rational bulk count with a monotone rectangular input-bound enclosure',
        'formula': 'N = density_kg_per_m3 * volume_m3 / molar_mass_kg_per_mol * Avogadro_per_mol',
        'entity': 'H2O molecules', 'avogadro_per_mol_exact': str(AVOGADRO),
        'central_count': _render(central),
        'input_bound_count_interval': {'lower': _render(lower), 'upper': _render(upper),
            'interpretation': 'Conditional enclosure if the true inputs lie in all supplied bounds and the bulk-composition model applies.',
            'coverage_probability': None, 'is_95_percent_interval': False,
            'standard_uncertainty_computed': False,
            'input_independence_required_for_enclosure': False,
            'correlation_information_used': False},
        'provided_conditions': payload['conditions'],
        'provided_provenance': payload['provenance'],
        'normalized_central_inputs': {'volume_m3': _render(volume), 'density_kg_per_m3': _render(density),
                                      'molar_mass_kg_per_mol': _render(mass)},
        'individual_molecular_positions_observed': False,
        'purity_or_composition_verified': False,
    }


def _mean(values):
    return sum(values, Fraction(0)) / len(values)


def _predictive_check(payload):
    rows = _predictive_rows(payload)
    train = rows['train']
    xbar, ybar = _mean([x for x, _, _ in train]), _mean([y for _, y, _ in train])
    slope = sum(((x-xbar)*(y-ybar) for x,y,_ in train), Fraction(0)) / sum(((x-xbar)**2 for x,_,_ in train), Fraction(0))
    intercept = ybar - slope * xbar
    evaluations = {}
    for split, values in rows.items():
        paired, baseline_errors, candidate_errors = [], [], []
        for x, y, group in values:
            base_error = (ybar-y)**2
            candidate_error = (intercept+slope*x-y)**2
            baseline_errors.append(base_error)
            candidate_errors.append(candidate_error)
            paired.append({'group': group, 'baseline_squared_error': _render(base_error),
                           'candidate_squared_error': _render(candidate_error),
                           'baseline_minus_candidate_squared_error': _render(base_error-candidate_error)})
        baseline_mse, candidate_mse = _mean(baseline_errors), _mean(candidate_errors)
        evaluations[split] = {'rows': len(values), 'baseline_mse': _render(baseline_mse),
            'candidate_mse': _render(candidate_mse), 'mse_unit': '('+payload['y_unit']+')^2',
            'baseline_minus_candidate_mse': _render(baseline_mse-candidate_mse),
            'candidate_improved_mse': candidate_mse < baseline_mse,
            'paired_errors': paired,
            'candidate_better_rows': sum(c < b for b,c in zip(baseline_errors,candidate_errors)),
            'candidate_equal_rows': sum(c == b for b,c in zip(baseline_errors,candidate_errors)),
            'candidate_worse_rows': sum(c > b for b,c in zip(baseline_errors,candidate_errors)),
            'x_outside_training_range': sum(x < min(t[0] for t in train) or x > max(t[0] for t in train)
                                          for x,_,_ in values)}
    return {'method': 'Fixed constant-mean baseline versus one train-only ordinary-least-squares line',
        'baseline': {'kind': 'training_y_mean', 'value': _render(ybar)},
        'candidate': {'kind': 'ordinary_least_squares_line', 'intercept': _render(intercept), 'slope': _render(slope)},
        'fit_rows_used': len(train), 'fit_splits_used': ['train'],
        'validation_used_for_fit_or_model_choice': False,
        'reserved_recheck_used_for_fit_or_model_choice': False,
        'candidate_family_predeclared': True, 'candidate_count': 1,
        'evaluations': evaluations,
        'units': {'x': payload['x_unit'], 'y': payload['y_unit']},
        'provided_origin': payload['origin'], 'provided_calibration': payload['calibration'],
        'normalised_cross_split_duplicate_pairs_refused': True,
        'cross_split_group_reuse_refused': True,
        'provenance_groups_independence_verified': False,
        'independent_physical_replication_established': False,
        'production_assistant_model_replaced': False,
        'learning_scope': 'Two numerical coefficients fitted to this supplied training split only; no chat-model or biological-brain training.',
    }


def _clock_study(payload):
    """Two algebraically distinct OLS implementations on the same seeded data."""
    n = payload['samples']
    duration, sigma, injected = (float(_number(payload[k], k)) for k in
                                ('duration_hours', 'noise_sigma_us', 'drift_us_per_hour'))
    rng = random.Random(payload['seed'])
    times = [duration * i / (n - 1) for i in range(n)]
    rows = []
    for t in times:
        a, b, c = rng.gauss(0, sigma), 2 + injected*t + rng.gauss(0, sigma), -3 + rng.gauss(0, sigma)
        rows.append({'hours': t, 'a_us': a, 'b_us': b, 'c_us': c, 'b_minus_a_us': b-a})
    values = [row['b_minus_a_us'] for row in rows]
    pair_numerator, pair_denominator = [], []
    for i in range(n):
        for j in range(i+1, n):
            dx = times[j]-times[i]
            pair_numerator.append(dx*(values[j]-values[i]))
            pair_denominator.append(dx*dx)
    baseline = math.fsum(pair_numerator)/math.fsum(pair_denominator)
    xbar, ybar = math.fsum(times)/n, math.fsum(values)/n
    sxx = math.fsum((x-xbar)**2 for x in times)
    slope = math.fsum((x-xbar)*(y-ybar) for x,y in zip(times,values))/sxx
    intercept = ybar-slope*xbar
    se = math.sqrt(2*sigma*sigma/sxx)  # independent noise in B and A
    z = NormalDist().inv_cdf(.975)
    half = z*se
    # Exact two-sided normal-test power for a positive slope with known sigma.
    normal = NormalDist()
    def power(delta):
        return 1-normal.cdf(z-delta/se)+normal.cdf(-z-delta/se)
    low, high = 0., 10*se
    for _ in range(60):
        mid = (low+high)/2
        if power(mid) < .8: low = mid
        else: high = mid
    base = [0, 2, -3]
    differences = lambda v: [v[1]-v[0], v[2]-v[0], v[2]-v[1]]
    controls = {'original_us': differences(base),
                'common_shift_us': differences([v+100 for v in base]),
                'b_only_shift_us': differences([0,3,-3])}
    agree = abs(slope-baseline) <= 1e-10
    control_ok = controls == {'original_us':[2,-3,-5], 'common_shift_us':[2,-3,-5], 'b_only_shift_us':[3,-3,-6]}
    promoted = agree and control_ok and n < n*(n-1)//2
    return {'method_version': 'relative-clock-ols/v1', 'source_binding_asserted': payload['source'],
        'intended_outcome': 'Estimate relative B-A drift and compare equivalent fitting methods on the same synthetic observations.',
        'units': {'time': 'hour', 'offset': 'microsecond', 'drift': 'microsecond/hour'},
        'assumptions': ['Equally spaced stipulated model times, represented as finite floating-point numbers.', 'Independent Gaussian noise per clock and time with known supplied sigma.',
                        'Constant relative drift; no unmodeled systematic bias.'],
        'acceptance_predeclared': adaptive_protocol()['acceptance'],
        'controls': controls, 'controls_passed': control_ok,
        'baseline': {'method': 'pairwise_ols', 'slope_us_per_hour': baseline, 'pair_terms': n*(n-1)//2},
        'candidate': {'method': 'centered_ols', 'slope_us_per_hour': slope,
                      'intercept_us': intercept, 'centered_terms': n},
        'comparison': {'same_observations': True, 'absolute_slope_difference': abs(slope-baseline),
                       'equivalent_within_predeclared_tolerance': agree,
                       'method_retained': 'centered_ols' if promoted else 'pairwise_ols',
                       'promotion_scope': 'These observations only; no model weights or other domains.',
                       'pair_and_centered_term_units_differ': True,
                       'comparable_cost': {'unit': 'scalar_products_in_slope_sums',
                                           'baseline': n*(n-1), 'candidate': 2*n,
                                           'other_operations_or_costs_measured': False},
                       'runtime_speedup_measured': False},
        'known_noise_standard_error_us_per_hour': se,
        'confidence_interval_95_us_per_hour': [slope-half, slope+half],
        'injected_drift_us_per_hour': injected,
        'interval_contains_injected_truth': slope-half <= injected <= slope+half,
        'zero_drift_rejected_at_5_percent': abs(slope)>half,
        'detection': {'ci_half_width_us_per_hour': half,
                      'minimum_positive_drift_for_80_percent_power_us_per_hour': high,
                      'power': .8, 'two_sided_alpha': .05,
                      'guaranteed_detection_threshold': False},
        'observations': rows, 'observation_count': n,
        'noise': {'distribution': 'independent_normal', 'sigma_us_per_clock': sigma,
                  'seed': payload['seed'], 'generator': 'python.random.Random.gauss'},
        'independent_physical_replication_established': False,
        'next_unresolved_dependency': 'Absolute physical-time claims require a distinct observable prediction and independent clock measurements.'}


def analyze(payload):
    request = validate_request(payload)
    operation = request['operation']
    origin = request['provenance']['origin'] if operation == 'molecule_count' else request['origin']
    report = {'status': 'scientific_report', 'protocol_sha256': digest(protocol_for(request)),
        'input_sha256': digest(request), 'report_kind': operation,
        'question': request['question'], 'data_origin': origin,
        'results': (_molecule_count(request) if operation == 'molecule_count' else
                    _clock_study(request) if operation == 'adaptive_clock_study' else
                    shared_core().analyze(request['request']) if operation == 'shared_verification' else _predictive_check(request)),
        'limitations': [
            'Supplied values, provenance, group labels, calibration and sample conditions are not independently verified.',
            'This computation is not a new physical measurement, individual-molecule observation or an independent scientific replication.',
            'Synthetic examples remain synthetic. Numerical agreement or a lower held-out error does not establish a general scientific law.',
            'No arbitrary code, device, network, shell command, assistant-model change, or external action is applied.',
        ],
        'physical_outcome_established': False, 'external_change_applied': False,
        'input_provenance_verified': False, 'general_scientific_discovery': False}
    if operation == 'molecule_count':
        report['limitations'].extend([
            'The count assumes the stated bulk water composition. Purity, isotopic composition, density and volume must be appropriate for the sample.',
            'Bounds are supplied bounds, not estimated probability distributions, Gaussian standard uncertainties, or 95 percent coverage limits. Unknown model bias is not bounded by this calculation.',
            'A rectangular interval may be conservative when inputs are correlated; correlations do not invalidate containment if all supplied marginal bounds truly apply.',
        ])
    elif operation == 'predictive_check':
        report['hypothesis'] = request['hypothesis']
        report['limitations'].extend([
            'Distinct group labels and nonduplicate rows do not establish independent data provenance. Shared calibration and source bias can remain.',
            'Validation and reserved recheck are source-visible supplied data; this fixed computation does not establish an unseen independent real-world benchmark.',
            'The fixed line may perform worse than the constant baseline. Negative or mixed results are retained and no production model is automatically adopted.',
        ])
    elif operation == 'shared_verification':
        report['limitations'].extend([
            'All computed, solved and verified states are scoped to this exact mathematical input and declared assumptions.',
            'Independent arithmetic or a reserved benchmark is not an independently observed real-world effect.',
            'This interface never reports applied status; an intended target outcome must be separately observed before correct application can be claimed.',
            'Provided cost observations remain caller-supplied and do not establish device benchmarking or a physical mechanism.',
        ])
    else:
        report['limitations'].extend([
            'Relative clock offsets are invariant under a common origin shift. This model cannot identify absolute physical time or cause time travel.',
            'Known Gaussian-noise intervals are conditional on the supplied simulation model; finite trials do not guarantee interval coverage or detection.',
            'Source passage numbers and hash are supplied provenance, not verified interpretation, permission or whole-wish fulfillment.',
            'Equivalent algorithm work counts use different terms and do not establish runtime, memory or energy speedups.',
        ])
    if len(canonical(report)) + 1 > MAX_BYTES:
        raise ValueError('Scientific report exceeds 64 KiB; reduce the supplied numerical complexity')
    return report


def examples():
    """Fresh synthetic fixtures only; no physical measurement is implied."""
    return [
        {'operation': 'molecule_count', 'question': 'What bulk H2O count follows from these illustrative inputs and bounds?',
         'volume': {'value': '1', 'lower': '0.99', 'upper': '1.01', 'unit': 'uL'},
         'density': {'value': '0.9982', 'lower': '0.9981', 'upper': '0.9983', 'unit': 'g/mL'},
         'molar_mass': {'value': '18.0153', 'lower': '18.0152', 'upper': '18.0154', 'unit': 'g/mol'},
         'conditions': {'entity': 'H2O molecules', 'purity': 'Illustrative ordinary pure water; assumed, not measured.',
                        'temperature': 'Near 20 degrees Celsius; assumed.', 'pressure': 'Near atmospheric pressure; assumed.'},
         'provenance': {'origin': 'synthetic', 'description': 'Demonstration inputs and chosen example bounds, not observed drop measurements.'}},
        {'operation': 'predictive_check', 'question': 'Does a train-only line beat the constant mean on this synthetic relation?',
         'hypothesis': 'For the declared synthetic y=2*x+1 example, one line predicts better than a constant training mean.',
         'x_unit': 'arbitrary_x', 'y_unit': 'arbitrary_y', 'origin': 'synthetic',
         'calibration': 'No instrument; exact declared synthetic arithmetic relation.',
         'splits': {'train': [{'x': '0', 'y': '1', 'group': 'train-0'}, {'x': '1', 'y': '3', 'group': 'train-1'}],
                    'validation': [{'x': '2', 'y': '5', 'group': 'validation-2'}, {'x': '3', 'y': '7', 'group': 'validation-3'}],
                    'recheck': [{'x': '4', 'y': '9', 'group': 'recheck-4'}, {'x': '5', 'y': '11', 'group': 'recheck-5'}]}}
    ]


def _strict_json(raw):
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError('Scientific request must contain 1 byte to 64 KiB')
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError('Duplicate JSON field')
            value[key] = item
        return value
    def nonfinite(_):
        raise ValueError('Nonfinite JSON value')
    try:
        return json.loads(raw.decode('utf-8-sig', errors='strict'), object_pairs_hook=unique,
                          parse_constant=nonfinite)
    except (UnicodeError, RecursionError, json.JSONDecodeError) as error:
        raise ValueError('Invalid finite UTF-8 JSON request') from error


def main():
    try:
        report = analyze(_strict_json(sys.stdin.buffer.read(MAX_BYTES + 1)))
        sys.stdout.buffer.write(canonical(report) + b'\n')
        return 0
    except (ValueError, TypeError, OverflowError, RecursionError, UnicodeError) as error:
        result = {'status': 'invalid_request', 'error': str(error)[:1000],
                  'physical_outcome_established': False, 'external_change_applied': False}
        sys.stdout.buffer.write(canonical(result) + b'\n')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
