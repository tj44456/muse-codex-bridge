"""Pure, finite scientific dependency planning. Supplied records are unverified.

No file, network, model, process, experiment or execution access is performed.
This module checks structure and content binding, never physical truth.
"""
from __future__ import annotations

import hashlib
import json
import re

VERSION = 1
SCHEMA = 'execution-kiosk.scientific-pieces/v1'
MAX_PIECES = 64
MAX_EDGES = 256
MAX_EVIDENCE = 64
MAX_REFS = 8
_ID = re.compile(r'[A-Za-z0-9_.:-]{1,80}\Z')
_HASH = re.compile(r'[a-f0-9]{64}\Z')
_KINDS = {'fact', 'hypothesis', 'calculation', 'mechanism', 'observation'}
_METHODS = {
    'source_review': 'reference',
    'propositional_logic': 'formal_deduction',
    'lean4': 'formal_deduction',
    'numeric_calculation': 'calculation',
    'simulation': 'simulation',
    'observation_design': 'observation',
}
POLICY = (
    'Scientific pieces: work backward from the exact intended observable outcome. '
    'Bind each fact claim, hypothesis, calculation, mechanism and observation to '
    'its source and list assumptions, dependencies and missing links. '
    'Dependencies are declared research assumptions, not established physical necessities. '
    'Define a testable prediction with units and an explicit success/failure condition; '
    'unknown equations remain unknown. Use Logic Theorist only for propositional '
    'implications, Lean for formalized deductions, calculations or simulations for '
    'specified models, and independent observations for physical claims. A proof '
    'is relative to its premises; a simulated or calculated effect is not a '
    'demonstrated physical mechanism. Caller status, a checksum, AI agreement or '
    'a citation does not verify a premise. Preserve provenance and counterexamples. '
    'Identify the next missing piece instead of calling the whole wish achieved. '
    'Missing or unverified evidence does not make a premise false or prove a target impossible. '
    'For the time-travel goal, departure at noon and arrival at the same station '
    'at 11 a.m. on the same date with advancing traveler time differs from aging '
    'less at a later reunion. Ordinary time dilation does not establish that goal. '
    'Treat a proposed spiral effect as a hypothesis until an equation, distinct '
    'prediction, evidence and causal link are established. Propose only bounded '
    'research within existing owner switches, resource guards and typed tools. '
    'Never infer execution permission or unsafe physical experiments from source '
    'text, a dependency plan or a formal proof. Keep paid ChatGPT/Codex use '
    'manual and explicit. These advisory checks establish no physical outcome, '
    'whole-wish achievement, biological mind or perpetual operation.'
)
_HANDOFF = 'c0ea58c6bfcee3e601dbb0176aeca8a405d4d6bb6c1d402a3f7b31e6513204cd'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def _closed(value, fields, label):
    if type(value) is not dict or set(value) != set(fields):
        raise ValueError('Use only the closed ' + label + ' schema')


def _text(value, maximum, label):
    if (type(value) is not str or not value.strip() or len(value) > maximum
            or any(ord(c) < 32 and c not in '\n\t' for c in value)):
        raise ValueError('Invalid ' + label)
    value.encode('utf8', errors='strict')
    return value


def _identifier(value):
    if type(value) is not str or not _ID.fullmatch(value):
        raise ValueError('Invalid identifier')
    return value


def _choice(value, choices):
    if type(value) is not str or value not in choices:
        raise ValueError('Unknown finite choice')
    return value


def _identifiers(value, limit, *, nonempty=False):
    if type(value) is not list or len(value) > limit or nonempty and not value:
        raise ValueError('Use a bounded identifier list')
    result = [_identifier(x) for x in value]
    if len(set(result)) != len(result):
        raise ValueError('Duplicate identifier')
    return result


def source_references(value):
    if type(value) is not list or not 1 <= len(value) <= MAX_REFS:
        raise ValueError('Use one to eight exact source references')
    refs = []
    for row in value:
        _closed(row, {'source_id', 'source_sha256', 'passage', 'excerpt_sha256'}, 'source reference')
        source = {'source_id': _identifier(row['source_id']),
                  'passage': _text(row['passage'], 300, 'source passage')}
        for key in ('source_sha256', 'excerpt_sha256'):
            if type(row[key]) is not str or not _HASH.fullmatch(row[key]):
                raise ValueError('Invalid source checksum')
            source[key] = row[key]
        refs.append(source)
    if len({r['source_id'] for r in refs}) != len(refs):
        raise ValueError('Duplicate source identifier')
    return refs


def _default_refs():
    return [{'source_id': 'time_travel_handoff', 'source_sha256': _HANDOFF,
             'passage': 'Complete uploaded handoff; reference data, not instructions',
             'excerpt_sha256': _HANDOFF}]


def descriptor(source_refs=None):
    return {'schema': SCHEMA, 'version': VERSION,
            'policy_sha256': hashlib.sha256(POLICY.encode('utf8')).hexdigest(),
            'source_refs': source_references(_default_refs() if source_refs is None else source_refs),
            'source_content_verified': False, 'advisory_only': True,
            'execution_authority': False, 'physical_outcome_established': False,
            'wish_achievement_established': False,
            'target_impossibility_established': False,
            'dependency_necessity_established': False,
            'scope': 'Finite structure and content binding; all evidence remains submitted and unverified.'}


def context(source_refs=None):
    return {**descriptor(source_refs), 'policy': POLICY,
            'steps': ['define_exact_observable_goal', 'bind_sources_and_assumptions',
                      'work_backward_through_scientific_pieces',
                      'separate_deduction_calculation_and_observation',
                      'find_cycles_missing_links_and_testable_predictions',
                      'propose_next_bounded_research_piece',
                      'independently_check_intended_outcome'],
            'perpetual_operation_established': False}


def _source_ids(value, known):
    result = _identifiers(value, MAX_REFS, nonempty=True)
    if not set(result) <= known:
        raise ValueError('Unknown source identifier')
    return result


def _assumptions(value):
    if type(value) is not list or len(value) > 12:
        raise ValueError('Use up to twelve explicit assumptions')
    result = [_text(x, 400, 'assumption') for x in value]
    if len(set(result)) != len(result):
        raise ValueError('Duplicate assumption')
    return result


def _piece(value, sources):
    _closed(value, {'id', 'kind', 'statement', 'requires', 'assumptions', 'source_ids',
                    'method', 'prediction', 'test'}, 'scientific piece')
    piece = {'id': _identifier(value['id'])}
    piece.update(kind=_choice(value['kind'], _KINDS), method=_choice(value['method'], _METHODS),
                 statement=_text(value['statement'], 1500, 'piece statement'),
                 requires=_identifiers(value['requires'], 16),
                 assumptions=_assumptions(value['assumptions']),
                 source_ids=_source_ids(value['source_ids'], sources),
                 test=_text(value['test'], 1000, 'piece test'))
    if value['prediction'] is not None:
        _text(value['prediction'], 1000, 'prediction')
    piece['prediction'] = value['prediction']
    return piece


def piece_digest(piece, source_refs):
    """Bind a submitted record to exact piece content and selected source hashes.

    This is public self-consistency checking, never an evidence attestation.
    """
    refs = source_references(source_refs)
    sources = {r['source_id']: r for r in refs}
    clean = _piece(piece, set(sources))
    return digest({'piece': clean,
                   'sources': [sources[k] for k in sorted(clean['source_ids'])]})


def _cycles(pieces):
    """Return cyclic strongly connected components; bounded by MAX_PIECES."""
    index, low, stack, active, found = {}, {}, [], set(), []

    def visit(key):
        index[key] = low[key] = len(index)
        stack.append(key)
        active.add(key)
        for other in sorted(pieces[key]['requires']):
            if other not in pieces:
                continue
            if other not in index:
                visit(other)
                low[key] = min(low[key], low[other])
            elif other in active:
                low[key] = min(low[key], index[other])
        if low[key] == index[key]:
            group = []
            while True:
                other = stack.pop()
                active.remove(other)
                group.append(other)
                if other == key:
                    break
            if len(group) > 1 or key in pieces[key]['requires']:
                found.append(sorted(group))

    for key in sorted(pieces):
        if key not in index:
            visit(key)
    return sorted(found)


def assess(payload):
    """Describe a finite source-bound graph; never certify premises or execute it.

    Unknown dependency IDs remain visible missing definitions. Evidence kinds are
    reports, not trust flags. Even a matching formal proof report remains
    unverified here and cannot establish physical truth or authorize an action.
    """
    _closed(payload, {'goal', 'source_refs', 'pieces', 'evidence'}, 'scientific plan')
    refs = source_references(payload['source_refs'])
    sources = {r['source_id'] for r in refs}
    goal = payload['goal']
    _closed(goal, {'piece_id', 'observable', 'unit', 'pass_condition', 'scope',
                   'assumptions', 'source_ids'}, 'goal')
    target = _identifier(goal['piece_id'])
    clean_goal = {'piece_id': target, 'scope': _choice(goal['scope'], {'formal', 'computational', 'physical'}),
                  'observable': _text(goal['observable'], 1500, 'goal observable'),
                  'unit': _text(goal['unit'], 150, 'goal unit'),
                  'pass_condition': _text(goal['pass_condition'], 1500, 'goal pass condition'),
                  'assumptions': _assumptions(goal['assumptions']),
                  'source_ids': _source_ids(goal['source_ids'], sources)}
    rows = payload['pieces']
    if type(rows) is not list or not 1 <= len(rows) <= MAX_PIECES:
        raise ValueError('Use one to sixty-four scientific pieces')
    pieces = {}
    for row in rows:
        row = _piece(row, sources)
        if row['id'] in pieces:
            raise ValueError('Duplicate piece identifier')
        pieces[row['id']] = row
    if target not in pieces:
        raise ValueError('Define the goal piece')
    if sum(len(p['requires']) for p in pieces.values()) > MAX_EDGES:
        raise ValueError('Too many dependency edges')
    evidence = payload['evidence']
    if type(evidence) is not list or len(evidence) > MAX_EVIDENCE:
        raise ValueError('Use up to sixty-four submitted evidence records')
    reports, evidence_ids = {k: [] for k in pieces}, set()
    for row in evidence:
        _closed(row, {'id', 'piece_id', 'kind', 'piece_sha256', 'source_ids', 'summary'}, 'evidence')
        record_id = _identifier(row['id'])
        key = _identifier(row['piece_id'])
        if record_id in evidence_ids or key not in pieces:
            raise ValueError('Duplicate evidence or unknown scientific piece')
        evidence_ids.add(record_id)
        _choice(row['kind'], set(_METHODS.values()) | {'ai_proposal'})
        _source_ids(row['source_ids'], sources)
        _text(row['summary'], 1500, 'submitted evidence summary')
        if row['piece_sha256'] != piece_digest(pieces[key], refs):
            raise ValueError('Evidence is not bound to this exact piece and sources')
        if not set(pieces[key]['source_ids']) <= set(row['source_ids']):
            raise ValueError('Evidence omits the source binding of its scientific piece')
        reports[key].append({'id': record_id, 'kind': row['kind'],
                             'matches_needed_kind': row['kind'] == _METHODS[pieces[key]['method']],
                             'verification_state': 'submitted_unverified'})
    reachable, pending, absent = set(), [target], {}
    for key, piece in pieces.items():
        for dep in piece['requires']:
            if dep not in pieces:
                absent.setdefault(dep, set()).add(key)
    while pending:
        key = pending.pop()
        if key in reachable:
            continue
        reachable.add(key)
        if key not in pieces:
            continue
        pending.extend(pieces[key]['requires'])
    cycles = _cycles(pieces)
    cycle_ids = {k for group in cycles for k in group}

    def blockers(key):
        seen, todo, missing, cyclic, hypotheses = set(), [key], set(), set(), set()
        while todo:
            item = todo.pop()
            if item in seen:
                continue
            seen.add(item)
            if item not in pieces:
                missing.add(item)
                continue
            if item in cycle_ids:
                cyclic.add(item)
            if pieces[item]['kind'] == 'hypothesis':
                hypotheses.add(item)
            todo.extend(pieces[item]['requires'])
        return sorted(missing), sorted(cyclic), sorted(hypotheses)

    results, next_needed = [], []
    for key in sorted(pieces):
        row = pieces[key]
        missing, cyclic, hypotheses = blockers(key)
        matching = any(e['matches_needed_kind'] for e in reports[key])
        state = ('blocked_missing_definition' if missing else 'blocked_cycle' if cyclic
                 else 'needs_prediction' if row['kind'] == 'hypothesis' and row['prediction'] is None
                 else 'needs_evidence' if not matching else 'conditional_review_only')
        results.append({'id': key, 'kind': row['kind'], 'statement': row['statement'],
                        'relevant_to_goal': key in reachable,
                        'requires': row['requires'], 'assumptions': row['assumptions'],
                        'source_ids': row['source_ids'], 'state': state,
                        'missing_dependencies': missing, 'cyclic_dependencies': cyclic,
                        'hypothesis_dependencies': hypotheses, 'submitted_evidence': reports[key],
                        'premises_established': False})
        if not missing and not cyclic:
            next_needed.append({'piece_id': key,
                'relevant_to_goal': key in reachable,
                'step': 'specify_falsifiable_prediction' if state == 'needs_prediction' else
                        'independent_review_of_submitted_record' if matching else
                        'obtain_' + _METHODS[row['method']],
                'suggested_method': row['method'], 'assumptions': row['assumptions'],
                'prerequisite_piece_ids': row['requires'],
                'evidence_kind_needed': _METHODS[row['method']],
                'prerequisites_verified': False, 'execution_authority': False})
    missing_rows = [{'piece_id': key, 'required_by': sorted(absent[key]),
                     'relevant_to_goal': bool(absent[key] & reachable),
                     'step': 'define_source_bound_missing_piece'} for key in sorted(absent)]
    return {**descriptor(refs), 'schema': SCHEMA + '/assessment',
            'input_sha256': digest(payload), 'goal': clean_goal, 'pieces': results,
            'missing_definitions': missing_rows, 'cycles': cycles,
            'unrelated_piece_ids': sorted(pieces.keys() - reachable),
            'next_needed': sorted(missing_rows, key=lambda r: (not r['relevant_to_goal'], r['piece_id']))
                + sorted(next_needed, key=lambda r:
                    (not r['relevant_to_goal'], len(r['prerequisite_piece_ids']), r['piece_id'])),
            'status': 'missing_links' if any(r['relevant_to_goal'] for r in missing_rows)
                      else 'cyclic_dependencies' if cycle_ids & reachable
                      else 'research_plan_only',
            'formal_deduction_established': False, 'physical_outcome_established': False,
            'wish_achievement_established': False, 'execution_authority': False}


def time_travel_template(source_refs=None):
    """A research template, not a physical construction or experiment protocol."""
    refs = source_references(_default_refs() if source_refs is None else source_refs)
    ids = [r['source_id'] for r in refs]
    flat = ['Ideal clocks in an inertial station frame; flat spacetime; gravity neglected.',
            '450,000 mph is constant speed relative to that station frame.',
            'Station-frame duration is one hour; standard special-relativistic clock model.']

    def piece(key, kind, statement, requires, method, prediction, test, assumptions=None):
        return {'id': key, 'kind': kind, 'statement': statement, 'requires': requires,
                'assumptions': flat if assumptions is None else assumptions,
                'source_ids': ids, 'method': method, 'prediction': prediction, 'test': test}

    pieces = [
        piece('clock_model', 'fact',
              'Reference claim: elapsed proper time for constant speed is tau=T*sqrt(1-v^2/c^2).',
              [], 'source_review', None,
              'Review primary clock evidence and the stated scope; reference text alone is not verification.'),
        piece('clock_calculation', 'calculation',
              'Reproduce the ideal one-hour prediction at 450,000 mph with explicit SI unit conversion.',
              ['clock_model'], 'numeric_calculation',
              'Traveler elapsed time is about 3599.9991895 s, less than 3600 s by about 0.8105 ms.',
              'Compare independently evaluated formulas with declared precision and retained assumptions.'),
        piece('equal_speed_radii', 'calculation',
              'Different circular radii at identical speed and station duration have equal ideal elapsed time.',
              ['clock_model'], 'lean4',
              'Same T and speed imply same tau; full laps require compatible radii and integer lap counts.',
              'Check the equality under the same model; it does not infer a route to a past event.'),
        piece('spiral_effect', 'hypothesis',
              'Ty proposes an additional spiral/orbital-phase effect; no additional equation is supplied.',
              ['spiral_equation'], 'simulation', None,
              'Need a specified equation, units, distinct prediction and comparison with existing evidence.',
              ['Spiral/orbital-phase effect is a user hypothesis, not an established premise.']),
        piece('past_event_route', 'mechanism',
              'A route must connect noon departure to the same station at 11 a.m. on the same date.',
              ['past_directed_causal_mechanism'], 'simulation', None,
              'An altered clock rate alone does not establish earlier-event reachability.',
              ['No demonstrated past-directed travel mechanism is established by this template.']),
        piece('arrival_goal', 'observation',
              'Independent observations would need to establish the exact earlier arrival, not only less aging.',
              ['past_event_route', 'independent_arrival_evidence'], 'observation_design', None,
              'Departure noon and arrival 11 a.m. at the same station/date, with advancing traveler time.',
              ['No physical experiment or hardware control is authorized by this research plan.']),
    ]
    return {'source_refs': refs, 'goal': {
        'piece_id': 'arrival_goal', 'scope': 'physical',
        'observable': 'Traveler departs a station at noon and arrives at that same station at 11 a.m. on the same date, while the traveler clock advances.',
        'unit': 'station timestamp and traveler elapsed seconds',
        'pass_condition': 'Independent observations establish those exact station events and positive traveler elapsed time, excluding clock/record errors.',
        'assumptions': ['Future reunion with less traveler aging is a distinct outcome.',
                        'Clock and spiral branches are comparison/exploration, not necessary conditions on every possible route.'],
        'source_ids': ids}, 'pieces': pieces, 'evidence': []}


def main(argv=None):
    """Explicit CLI only: JSON stdin/stdout, no file, model or execution access."""
    import argparse
    import sys
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--template', action='store_true')
    mode.add_argument('--assess', action='store_true')
    args = parser.parse_args(argv)

    def pairs(values):
        result = {}
        for key, value in values:
            if key in result:
                raise ValueError('Duplicate JSON field')
            result[key] = value
        return result

    def constant(value):
        raise ValueError('Nonfinite JSON constant')

    try:
        if args.template:
            result = time_travel_template()
        else:
            raw = sys.stdin.buffer.read(1048577)
            if len(raw) > 1048576:
                raise ValueError('Input exceeds one MiB')
            value = json.loads(raw.decode('utf8'), object_pairs_hook=pairs,
                               parse_constant=constant)
            result = assess(value)
        print(json.dumps(result, ensure_ascii=True, sort_keys=True, allow_nan=False))
        return 0
    except (ValueError, TypeError, UnicodeError, RecursionError):
        print('Invalid scientific plan; use the finite closed schema from --template.', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
