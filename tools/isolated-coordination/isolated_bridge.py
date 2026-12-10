"""Guest-calculator coordination using the existing durable queue and controls.

No provider calls, host input, shell commands, worker starts or permission changes.
Import is inert except for reading the fixed, reviewed dependency source.
"""
from __future__ import annotations

import argparse
import builtins
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import types

import isolated_packets as packets

LEGACY = Path(r'F:\logic-theorist\execution-kiosk-agents\muse-coordination-20261210')
BRIDGE_SHA256 = '632bf1e0dc869f476341aa0ba7cd338aada9d29b675db21afa75b5f943ae9ab4'


def _load_bridge():
    path = LEGACY / 'coordination_bridge.py'
    raw = path.read_bytes()
    if path.is_symlink() or hashlib.sha256(raw).hexdigest() != BRIDGE_SHA256:
        raise ValueError('Existing coordination bridge changed; review required')
    def fixed_import(name, globals=None, locals=None, fromlist=(), level=0):
        if not level and name == 'coordination_packets':
            return packets.existing_packets()
        return builtins.__import__(name, globals, locals, fromlist, level)
    module = types.ModuleType('_isolated_existing_bridge')
    module.__file__ = str(path)
    module.__dict__['__builtins__'] = dict(vars(builtins), __import__=fixed_import)
    exec(compile(raw, str(path), 'exec'), module.__dict__)
    return module


legacy = _load_bridge()
read_json_file = legacy.read_json_file
write_new_json = legacy.write_new_json


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _saved_result(mode, ident):
    # Existing result-only action: does not call analyze, enqueue or execute.
    root = legacy.ROOT
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    module = legacy._load_fixed('science_workbench', root / 'science_workbench.py')
    return module.ScienceWorkbench().handle(mode, {'action': 'result', 'id': ident})


def verify_guest_receipt(row, request, result_reader=_saved_result):
    """Bind saved target observation to the accepted request; never rerun it.

    This checks receipt integrity and guest execution, not independent proof of
    every calculation, physical application, model training or an entity's identity.
    """
    _require(row.get('state') == 'response_received', 'No completed response observed')
    science = packets.existing_packets()._load('science_workflow')
    request = science.validate_request(request)
    _require(row.get('route') in ('viewer-openclaw','viewer-omega') and row.get('kind') == 'science'
        and row.get('text') == packets.canonical(request).decode('utf8'), 'Exact supported calculator input required')
    events = row.get('adapter_events', [])
    _require(type(events) is list and all(type(x) is dict and x.get('job_id') == row['id']
        and x.get('route') == row['route'] and x.get('automatic_replay_allowed') is False
        for x in events), 'Event binding changed')
    def event(phase):
        matches = [x for x in events if x.get('phase') == phase]
        _require(len(matches) == 1, 'One recorded ' + phase + ' required')
        return matches[0]
    mode = row['route'].removeprefix('viewer-')
    intent = event('viewer_send_intent')
    _require(intent.get('mode') == mode and intent.get('engine') == row['engine']
        and intent.get('profile') == row['profile'] and intent.get('prompt_sha256') == hashlib.sha256(
        ('/science ' + row['text']).encode('utf8')).hexdigest(), 'Prompt identity changed')
    answer = row.get('detail', {}).get('route_result', {}).get('result')
    _require(type(answer) is dict and answer == event('viewer_response_observed').get('answer'),
             'Response does not match retained observation')
    _require(answer.get('mode') == mode and answer.get('requested_engine') == row['engine']
        and answer.get('learning_profile') == row['profile'], 'Selected route changed')
    _require(answer.get('engine') == 'scientific_workflow' and answer.get('status') == 'scientific_report'
        and answer.get('executed') is True and answer.get('uncertain') is False
        and answer.get('language_model_used') is False, 'Guest computation not confirmed')
    _require(type(answer.get('created')) in (int, float) and type(intent.get('at')) in (int, float)
        and math.isfinite(answer['created']) and math.isfinite(intent['at'])
        and answer['created'] >= intent['at'], 'Response predates request or invalid timestamp')
    ident = answer.get('science_receipt')
    _require(type(ident) is str and re.fullmatch('[0-9a-f]{32}', ident), 'Missing exact receipt identity')
    expected_id = science.digest({'agent':mode, 'request':request,
                                  'protocol':science.protocol_for(request)})[:32]
    _require(ident == expected_id, 'Science receipt does not belong to this exact caller and input')
    saved = result_reader(mode, ident)
    fields = {'ok','caller','status','id','input_sha256','protocol_sha256','result',
              'result_sha256','execution_environment','automatic_replay_allowed'}
    _require(type(saved) is dict and set(saved) == fields and saved.get('ok') is True
        and saved.get('caller') == mode and saved.get('id') == ident
        and saved.get('status') == 'scientific_report' and saved.get('automatic_replay_allowed') is False
        and saved.get('execution_environment') == 'ubuntu-wsl2', 'Exact Ubuntu guest receipt required')
    _require(saved['input_sha256'] == science.digest(request)
        and saved['protocol_sha256'] == science.digest(science.protocol_for(request)), 'Saved input/protocol mismatch')
    metadata = answer.get('receipts')
    _require(type(metadata) is list and len(metadata) == 1 and type(metadata[0]) is dict
        and all(metadata[0].get(k) == saved[k] for k in ('id','input_sha256','result_sha256')),
        'Viewer receipt metadata mismatch')
    report = saved['result']
    origin = request.get('provenance', {}).get('origin') if request['operation'] == 'molecule_count' else request.get('origin')
    _require(type(report) is dict and science.digest(report) == saved['result_sha256']
        and report.get('status') == 'scientific_report' and report.get('report_kind') == request['operation']
        and report.get('question') == request['question'] and report.get('data_origin') == origin
        and all(report.get(k) == saved[k] for k in ('input_sha256','protocol_sha256')),
        'Report content binding mismatch')
    _require(all(report.get(k) is False for k in ('external_change_applied','physical_outcome_established',
        'input_provenance_verified','general_scientific_discovery')), 'Unsupported physical/application claim')
    _require(type(report.get('results')) is dict and type(report.get('limitations')) is list
        and 1 <= len(report['limitations']) <= 16 and all(type(x) is str and 0 < len(x) <= 1000
        for x in report['limitations']), 'Report scope missing')
    _require(science.canonical(science.analyze(request)) == science.canonical(report),
             'Saved guest result differs from deterministic calculator recheck')
    return {'status':'observed_guest_computation','execution_environment':'ubuntu-wsl2',
        'science_receipt':ident,'input_sha256':saved['input_sha256'],
        'result_sha256':saved['result_sha256'],'report':report,
        'same_implementation_recheck_passed':True,
        'independent_mathematics_checked_here':False,'physical_application_verified':False,
        'language_model_used':False,'reviewed_by_maren':False}


class IsolatedBridge(legacy.LocalBridge):
    @staticmethod
    def _selection(packet):
        checked = packets.verify(packet)
        if checked['execution']['local_queue_eligible'] is not True:
            raise ValueError('Preparation only: no supported guest calculator dispatch for this selection')
        base, selected = legacy.LocalBridge._selection(checked['base_packet'])
        _require(base['task']['action'] == 'calculator' and selected['id'] in
                 ('viewer-openclaw','viewer-omega'), 'Fixed Viewer calculator route required')
        return checked, selected

    @staticmethod
    def _key(packet):
        return 'isolated-coordination:' + packet['packet_sha256']

    @staticmethod
    def _job_fields(packet):
        return legacy.LocalBridge._job_fields(packet['base_packet'])

    @staticmethod
    def _view(packet, row, *, receipt=False):
        result = legacy.LocalBridge._view(packet, row, receipt=receipt)
        result['stable_key'] = IsolatedBridge._key(packet)
        result.update(participant=packet['participant'], guest_execution_observed=False,
            physical_application_verified=False, model_training_performed=False)
        return result

    def inspect(self, packet, *, result_reader=_saved_result):
        checked = packets.verify(packet)
        if not checked['execution']['local_queue_eligible']:
            return {'status':'prepared_only','packet_sha256':checked['packet_sha256'],
                'delivered':False,'reviewed_by_maren':False,'guest_execution_observed':False}
        before = None
        for _ in range(legacy.MAX_INSPECTION_PAGES):
            rows = self.store.list_prompts(limit=100, before=before)
            for row in rows:
                if row['key'] != self._key(checked):
                    continue
                self._check_binding(checked, row)
                detail = self.store.detail(row['id'])
                self._check_binding(checked, detail)
                _require(detail['id'] == row['id'], 'Receipt identity changed; no replay')
                result = self._view(checked, detail, receipt=True)
                if detail['state'] == 'response_received':
                    try:
                        evidence = verify_guest_receipt(detail, checked['base_packet']['task']['calculation'], result_reader)
                        result.update(guest_execution_observed=True, guest_evidence=evidence)
                    except Exception as error:
                        # Unknown/invalid evidence stays unverified, without leaking source text.
                        result['guest_evidence'] = {'status':'unverified','error_type':type(error).__name__,
                            'note':'Saved target receipt could not be verified; no resubmission or host fallback.'}
                return result
            if len(rows) < 100:
                return {'status':'not_submitted','packet_sha256':checked['packet_sha256'],
                    'guest_execution_observed':False,'reviewed_by_maren':False}
            before = rows[-1]['id']
        raise RuntimeError('Inspection bound reached; state remains unknown. No request replayed.')

    def note(self, packet):
        raise ValueError('Use the prepared handoff and actual review record; this helper creates no review notes')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='command', required=True)
    subs.add_parser('catalog')
    prep = subs.add_parser('prepare')
    prep.add_argument('--task', required=True, type=Path)
    prep.add_argument('--participant', required=True)
    prep.add_argument('--route'); prep.add_argument('--engine'); prep.add_argument('--profile'); prep.add_argument('--model')
    prep.add_argument('--out', required=True, type=Path)
    for name in ('verify','submit-local','inspect'):
        child = subs.add_parser(name)
        child.add_argument('--packet', required=True, type=Path)
    args = parser.parse_args()
    if args.command == 'catalog':
        value = packets.catalog()
    elif args.command == 'prepare':
        value = write_new_json(args.out, packets.prepare(read_json_file(args.task), args.participant,
            route=args.route, engine=args.engine, profile=args.profile, model=args.model))
    else:
        packet = packets.verify(read_json_file(args.packet))
        if args.command == 'verify':
            value = {'status':'prepared','packet_sha256':packet['packet_sha256'],'execution':packet['execution']}
        else:
            value = getattr(IsolatedBridge(), 'submit' if args.command == 'submit-local' else 'inspect')(packet)
    print(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
