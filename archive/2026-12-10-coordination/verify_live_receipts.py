"""Inspect four existing synthetic jobs; never submit, tick, restart or replay.

Only an original, already-recorded WebUI completion intent permits a GET of that
saved chat. Private histories/context are neither emitted nor included in evidence.
Exit 0: all pass; 1: failed check; 2: still unverified. Source snapshots stay intact.
"""
from __future__ import annotations

from datetime import datetime, timezone
from fractions import Fraction
from contextlib import closing
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

ROOT = Path(r'F:\logic-theorist\execution-kiosk-agents')
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'muse-coordination-20261210'),
                str(ROOT / 'project-alpha-omega'), str(ROOT)]
import adapters
import coordination_packets as packets
import science_workflow as science
from science_workbench import ScienceWorkbench

ROUTES = ('viewer-openclaw', 'viewer-omega', 'webui-qwen', 'webui-helper')
DEST = HERE / 'bridge/archive/2026-12-10-coordination/Live-calculator-evidence.json'


class CheckFailed(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise CheckFailed(code)


def read(path, maximum=2 * 1024 * 1024):
    with path.open('rb') as stream:
        raw = stream.read(maximum + 1)
    return adapters.strict(raw, maximum=maximum)


def event(row, phase):
    rows = [x for x in row['adapter_events'] if x.get('phase') == phase]
    require(len(rows) == 1, 'unique_' + phase + '_required')
    return rows[0]


def rational(value, expected):
    require(type(value) is dict and type(value.get('numerator')) is int
            and type(value.get('denominator')) is int and value['denominator'] > 0,
            'exact_rational_required')
    require(Fraction(value['numerator'], value['denominator']) == expected,
            'independent_rational_mismatch')


def verify_report(report, request):
    require(type(report) is dict and report.get('status') == 'scientific_report', 'science_report_required')
    require(report.get('data_origin') == 'synthetic' and report.get('report_kind') == 'shared_verification',
            'synthetic_report_scope_required')
    require(report.get('input_sha256') == science.digest(request), 'science_input_digest_mismatch')
    protocol = science.digest(science.protocol_for(request))
    require(report.get('protocol_sha256') == protocol, 'science_protocol_digest_mismatch')
    require(all(report.get(k) is False for k in ('external_change_applied', 'physical_outcome_established',
            'general_scientific_discovery', 'input_provenance_verified')), 'unsupported_outer_claim')
    result = report.get('results', {})
    require(result.get('request_sha256') == science.digest(request['request']), 'nested_input_digest_mismatch')
    require(result.get('protocol_sha256') == protocol and result.get('operation') == 'precision_evidence',
            'nested_protocol_or_operation_mismatch')
    require(result.get('source_refs') == request['request']['source_refs']
            and result.get('assumptions') == request['request']['assumptions'], 'sources_or_assumptions_changed')
    require(all(result.get(k) is False for k in ('applied', 'applied_correctly', 'external_change_applied',
            'physical_outcome_established', 'production_models_changed', 'execution_authority',
            'automatic_external_submission', 'wish_achievement_established')), 'unsupported_application_claim')
    require(result.get('states') == {'proposed': True, 'computed': True, 'solved': False,
                                    'applied': False, 'verified': True}, 'calculation_states_mismatch')
    independent = result.get('independent_evidence', {})
    require(independent.get('computational_check_passed') is True
            and independent.get('input_provenance_independently_verified') is False, 'independent_scope_mismatch')
    value = result.get('result', {})
    candidates = value.get('candidates', [])
    require(len(candidates) == 3 and {x.get('id') for x in candidates} == {'motion', 'low', 'borderline'},
            'candidate_set_changed')
    by_id = {x['id']: x for x in candidates}
    inputs = {x['id']: x for x in request['request']['data']['candidates']}
    expected_motion = Fraction(str(inputs['motion']['pixels_per_frame'])) * Fraction(str(inputs['motion']['frames_per_second']))
    expected_borderline = Fraction(str(inputs['borderline']['pixels_per_frame'])) * Fraction(str(inputs['borderline']['frames_per_second']))
    motion = by_id['motion']
    rational(motion.get('exact_pixels_per_second'), expected_motion)
    require(all(motion.get(k) is True for k in ('independent_decimal_agrees', 'finalist',
            'threshold_met_exactly', 'tighter_check_performed')), 'motion_precision_check_failed')
    borderline = by_id['borderline']
    rational(borderline.get('exact_pixels_per_second'), expected_borderline)
    require(borderline.get('threshold_met_exactly') is False and borderline.get('finalist') is False
            and borderline.get('tighter_check_performed') is True
            and borderline.get('independent_decimal_agrees') is True, 'borderline_precision_check_failed')
    require(by_id['low'].get('screen_only_rejection') is True
            and by_id['low'].get('tighter_check_performed') is False, 'cheap_screen_check_failed')
    control = value.get('control', {})
    positions = request['request']['data']['control']['positions_pixels']
    require(len(set(positions)) == 1, 'fixture_control_must_be_stationary')
    rational(control.get('net_displacement_pixels'), Fraction(str(positions[-1])) - Fraction(str(positions[0])))
    require(all(control.get(k) is True for k in ('brightness_change_is_not_motion_evidence',
            'brightness_changed', 'stationary_brightness_control_passes', 'stationary_position')),
            'stationary_control_failed')
    require(value.get('physical_video_motion_verified') is False
            and value.get('samples_are_supplied_not_captured') is True, 'physical_video_claim_not_allowed')
    return {'input_sha256': science.digest(request), 'report_sha256': science.digest(report),
            'protocol_sha256': protocol, 'motion_pixels_per_second': {
                'numerator': expected_motion.numerator, 'denominator': expected_motion.denominator},
            'borderline_below_threshold': True, 'cheap_rejection_checked': True,
            'stationary_displacement_pixels': {'numerator': 0, 'denominator': 1},
            'brightness_change_is_not_motion_evidence': True, 'physical_outcome_verified': False,
            'solution_applied': False, 'verified_scope': 'Bounded synthetic arithmetic and receipt binding only.'}


def bind(route, item, *, distinct_helper=False):
    packet_path = HERE / ('webui-helper-distinct-packet.json' if distinct_helper else route + '-live-packet.json')
    packet = packets.verify(read(packet_path, packets.MAX_BYTES))
    result, selected = item['result'], packet['recipient']
    require(selected['id'] == route and packet['task']['action'] == 'calculator', 'packet_route_mismatch')
    require(result.get('packet_sha256') == packet['packet_sha256'], 'packet_digest_mismatch')
    row = adapters.validate_job(result.get('receipt'))
    require(row['id'] == result.get('project_id') and row['route'] == route, 'project_receipt_mismatch')
    key = 'muse-coordination:' + packet['packet_sha256']
    require(row.get('key') == key == result.get('stable_key'), 'submission_key_mismatch')
    request = science.validate_request(packet['task']['calculation'])
    text = packets.canonical(packet['task']['calculation']).decode('utf8')
    expected = [text, route, selected['engine'] or 'local_ai', selected['profile'] or 'default', 'science']
    require([row[k] for k in ('text', 'route', 'engine', 'profile', 'kind')] == expected,
            'retained_job_changed')
    require(row.get('sha256') == hashlib.sha256(json.dumps(expected, ensure_ascii=False, sort_keys=True,
            allow_nan=False).encode('utf8')).hexdigest(), 'project_input_hash_mismatch')
    retained = Path(r'F:\ExecutionKiosk\Integrations\ProjectAlphaOmega\coordination-packets') / (packet['packet_sha256'] + '.json')
    require(read(retained, packets.MAX_BYTES) == packet, 'retained_packet_changed')
    fixture_path = HERE / ('Helper-distinct-video-fixture.json' if distinct_helper else 'Synthetic-video-fixture.json')
    fixture = read(fixture_path)
    expected_fixture = {k: request['request'][k] for k in ('data', 'assumptions')}
    if distinct_helper:
        expected_fixture['description'] = request['question']
    require(fixture == expected_fixture, 'fixture_data_changed')
    fixture_sha = hashlib.sha256(fixture_path.read_bytes()).hexdigest()
    require(request['request']['source_refs'][0]['source_sha256'] == fixture_sha, 'fixture_source_hash_changed')
    require(all(x.get('job_id') == row['id'] and x.get('route') == route
            and x.get('automatic_replay_allowed') is False for x in row['adapter_events']), 'adapter_event_binding_mismatch')
    if row['adapter_events']:
        admission = event(row, 'admission')
        require(admission.get('input_sha256') == science.digest(request), 'admitted_input_mismatch')
    require(row['detail'].get('original_text_sha256') == hashlib.sha256(text.encode('utf8')).hexdigest(),
            'original_text_digest_mismatch')
    return packet, row, request


def verify_viewer(row, request):
    if not any(x.get('phase') == 'viewer_send_intent' for x in row['adapter_events']):
        return {'status': 'unverified', 'reason': 'no_existing_viewer_send_intent', 'inspection_only': True}
    intent = event(row, 'viewer_send_intent')
    answer = row['detail']['route_result']['result']
    mode = row['route'].removeprefix('viewer-')
    require(intent.get('mode') == mode and intent.get('prompt_sha256') == hashlib.sha256(
            ('/science ' + row['text']).encode('utf8')).hexdigest(), 'viewer_prompt_binding_mismatch')
    require(answer == event(row, 'viewer_response_observed').get('answer'), 'viewer_observation_changed')
    require(answer.get('mode') == mode and answer.get('requested_engine') == row['engine']
            and answer.get('learning_profile') == row['profile'], 'viewer_selection_changed')
    require(answer.get('engine') == 'scientific_workflow' and answer.get('status') == 'scientific_report'
            and answer.get('executed') is True and answer.get('uncertain') is False
            and answer.get('language_model_used') is False, 'viewer_result_not_completed')
    require(answer.get('created', 0) >= intent['at'], 'viewer_answer_predates_intent')
    ident = answer.get('science_receipt', '')
    require(re.fullmatch('[0-9a-f]{32}', ident) is not None, 'invalid_science_receipt_id')
    # Existing result action reads/validates only; no runner, gate or write branch.
    saved = ScienceWorkbench().handle(mode, {'action': 'result', 'id': ident})
    require(saved.get('ok') is True and saved.get('execution_environment') == 'ubuntu-wsl2', 'saved_science_result_invalid')
    require(saved.get('input_sha256') == science.digest(request), 'saved_science_input_mismatch')
    require(len(answer.get('receipts', [])) == 1, 'single_viewer_receipt_required')
    metadata = answer['receipts'][0]
    require(metadata.get('id') == ident and metadata.get('input_sha256') == saved['input_sha256']
            and metadata.get('result_sha256') == saved['result_sha256'], 'viewer_science_metadata_mismatch')
    verified = verify_report(saved['result'], request)
    require(saved['result_sha256'] == verified['report_sha256'], 'saved_report_digest_mismatch')
    return dict(verified, status='pass', science_receipt=ident, request_id=answer['request_id'],
                session_id=answer['session_id'], local_model_inference_used=False,
                method='Existing Viewer /science entry and retained Ubuntu report; no LLM generation required.')


def verify_webui(row, request):
    if not any(x.get('phase') == 'webui_completion_intent' for x in row['adapter_events']):
        return {'status': 'unverified', 'reason': 'no_existing_completion_intent', 'inspection_only': True}
    intent = event(row, 'webui_completion_intent')
    require(intent.get('model') == adapters.MODELS[row['route']], 'webui_model_changed')
    # A read-only GET of the known saved chat; never creates a new completion.
    observed = adapters.AdapterSet().inspect(row)
    answer = observed.get('result', {})
    base = {'chat_id': intent['chat_id'], 'assistant_message_id': intent['assistant_message_id'],
            'model': intent['model'], 'local_model_inference_used': True,
            'inspection': 'Read original saved chat by existing completion identity; no replay.'}
    if observed.get('state') != 'response_received':
        return dict(base, status='unverified', reason='original_reply_not_completed')
    require(answer.get('id') == intent['assistant_message_id'] and answer.get('model') == intent['model']
            and answer.get('done') is True and answer.get('error') is None, 'webui_reply_identity_or_error')
    require(observed.get('response_sha256') == adapters.digest(answer), 'webui_observation_digest_mismatch')
    output = answer.get('output')
    require(type(output) is list, 'actual_function_output_required_not_prose')
    calls = [x for x in output if x.get('type') == 'function_call']
    replies = [x for x in output if x.get('type') == 'function_call_output']
    base.update(function_call_count=len(calls), function_output_count=len(replies),
                observed_response_sha256=observed['response_sha256'])
    require(len(calls) == len(replies) == 1, 'exactly_one_actual_tool_call_required')
    call, reply = calls[0], replies[0]
    require(call.get('name') == 'shared_calculation' and call.get('tool_id') == adapters.TOOL
            and call.get('call_id') == reply.get('call_id'), 'tool_identity_mismatch')
    base.update(tool_call_id=call['call_id'], tool_status=call.get('status'), tool_output_status=reply.get('status'))
    arguments = adapters.strict(call['arguments'].encode('utf8'), maximum=65536)
    require(set(arguments) == {'request_json'} and type(arguments['request_json']) is str, 'tool_arguments_schema_changed')
    try:
        actual_request = adapters.strict(arguments['request_json'].encode('utf8'), maximum=65536)
    except (ValueError, UnicodeError):
        return dict(base, status='failed', reason='model_supplied_malformed_request_json',
                    actual_argument_sha256=hashlib.sha256(arguments['request_json'].encode('utf8')).hexdigest(),
                    verified_calculator_output=False, automatic_retry_performed=False)
    require(actual_request == request, 'tool_arguments_do_not_match_original_request')
    base['actual_input_sha256'] = science.digest(actual_request)
    if call.get('status') != 'completed' or reply.get('status') != 'completed':
        return dict(base, status='failed', reason='recorded_calculator_call_failed',
                    verified_calculator_output=False, automatic_retry_performed=False)
    chunks = reply.get('output', [])
    require(len(chunks) == 1 and chunks[0].get('type') == 'input_text', 'single_tool_json_output_required')
    tool = adapters.strict(chunks[0]['text'].encode('utf8'), maximum=65536)
    require(tool.get('ok') is True and tool.get('caller') == 'local_ai'
            and tool.get('execution_environment') == 'ubuntu-wsl2', 'tool_did_not_report_success')
    require(tool.get('input_sha256') == science.digest(request), 'tool_input_digest_mismatch')
    require(all(tool.get(k) is False for k in ('model_inference_used', 'external_change_applied',
            'physical_outcome_established', 'automatic_external_submission')), 'tool_scope_mismatch')
    verified = verify_report(tool.get('result'), request)
    require(tool.get('result_sha256') == verified['report_sha256'], 'tool_report_digest_mismatch')
    return dict(base, **verified, status='pass', verified_calculator_output=True,
                calculator_used_model_inference=False,
                method='Local model selected a real bounded tool; exact arguments and returned report checked. Prose is not verification.')


def duplicate_diagnostic(items):
    """Read-only correlation; the discarded child stderr cannot be reconstructed."""
    calls, replies = {}, {}
    for item in items:
        route = item['route']
        if route not in ('webui-qwen', 'webui-helper'):
            continue
        output = item['result']['receipt']['detail']['route_result']['result']['output']
        call = next(x for x in output if x['type'] == 'function_call')
        calls[route] = adapters.strict(adapters.strict(call['arguments'].encode())['request_json'].encode())
        reply = next(x for x in output if x['type'] == 'function_call_output')
        replies[route] = adapters.strict(reply['output'][0]['text'].encode())
    require(calls['webui-qwen'] == calls['webui-helper'], 'duplicate_diagnostic_requests_differ')
    import local_first_boundary
    local_first_boundary._sources()  # Hash verification only, no child invocation.
    path = local_first_boundary.RELEASE / 'runtime.py'
    spec = importlib.util.spec_from_file_location('_coordination_readonly_runtime', path)
    runtime = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runtime)
    route = runtime.SCIENCE_AGENTS['webui-helper']
    ident = runtime.invocation_id(route, calls['webui-qwen'])
    with closing(sqlite3.connect((runtime.STATE / 'control.sqlite3').as_uri() + '?mode=ro', uri=True, timeout=2)) as db:
        found = db.execute('SELECT route,status,result_hash FROM invocations WHERE id=?', (ident,)).fetchone()
    require(found is not None and found[0] == route, 'control_invocation_not_found')
    qwen_hash = runtime.digest(replies['webui-qwen']['result']['results'])
    return {'same_exact_tool_arguments': True, 'shared_control_route': route, 'invocation_id': ident,
            'control_status': found[1], 'control_result_sha256': found[2],
            'qwen_inner_report_sha256': qwen_hash,
            'completed_control_result_matches_qwen': found[1] == 'completed' and found[2] == qwen_hash,
            'runtime_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'diagnosis': 'The installed guard rejects an already-recorded invocation, and both WebUI calls use this identical completed identity. This is consistent with the Helper rejection. The child exception itself was not retained, so its exact error cause is not proven.',
            'guard_changed': False, 'replayed': False}


def main():
    require(sys.argv[1:] in ([], ['--helper-distinct']), 'only_known_readonly_snapshot_modes_supported')
    distinct_helper = sys.argv[1:] == ['--helper-distinct']
    routes = ('webui-helper',) if distinct_helper else ROUTES
    snapshots = sorted(HERE.glob('Helper-distinct-receipt-*.json' if distinct_helper else 'Live-receipts-*.json'))
    require(bool(snapshots), 'no_existing_snapshot')
    snapshot = snapshots[-1]
    data = read(snapshot)
    items = [{'route': 'webui-helper', 'result': data}] if distinct_helper else data
    require(type(items) is list and len(items) == len(routes) and {x.get('route') for x in items} == set(routes),
            'expected_route_snapshot')
    outcomes = []
    for route in routes:
        item = next(x for x in items if x['route'] == route)
        result = {'route': route, 'status': 'unverified'}
        try:
            packet, row, request = bind(route, item, distinct_helper=distinct_helper)
            result.update(project_id=row['id'], packet_sha256=packet['packet_sha256'],
                          expected_input_sha256=science.digest(request), recorded_project_state=row['state'])
            result.update(verify_viewer(row, request) if route.startswith('viewer-') else verify_webui(row, request))
        except CheckFailed as error:
            result.update(status='failed', reason=str(error))
        except Exception as error:
            # Exception text may contain private data: retain only its class.
            result.update(status='unverified', reason='inspection_exception', error_type=type(error).__name__)
        outcomes.append(result)
    counts = {s: sum(x['status'] == s for x in outcomes) for s in ('pass', 'failed', 'unverified')}
    evidence = {'schema': 'muse-coordination.live-calculator-evidence/v1',
                'observed_utc': datetime.now(timezone.utc).isoformat(),
                'snapshot': snapshot.name, 'snapshot_sha256': hashlib.sha256(snapshot.read_bytes()).hexdigest(),
                'verifier_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                'summary': counts, 'outcomes': outcomes,
                'scope': 'Synthetic calculator path tests, not training, biological brain equivalence, physical effects, fulfilled wishes or Maren review.',
                'verifier_mutations': 'Only this sanitized local evidence artifact; production jobs and sources unchanged.',
                'new_inference_requests': 0, 'external_requests': 0, 'uncertain_calls_replayed': 0,
                'training_tested': False, 'reviewed_by_maren': False}
    if not distinct_helper:
        try:
            evidence['original_helper_duplicate_diagnostic'] = duplicate_diagnostic(items)
        except Exception as error:
            evidence['original_helper_duplicate_diagnostic'] = {'status': 'unverified', 'error_type': type(error).__name__}
    else:
        evidence['separate_new_input'] = True
        evidence['original_failed_helper_run_preserved'] = True
    destination = DEST.with_name('Helper-distinct-evidence.json') if distinct_helper else DEST
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix('.json.tmp')
    with temporary.open('wb') as stream:
        stream.write(json.dumps(evidence, ensure_ascii=False, indent=2, allow_nan=False).encode('utf8') + b'\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, destination)
    print(json.dumps({'evidence': str(destination), 'summary': counts,
                      'outcomes': [{k: x[k] for k in ('route', 'status', 'reason', 'error_type', 'function_call_count') if k in x}
                                   for x in outcomes]}))
    return 1 if counts['failed'] else 2 if counts['unverified'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
