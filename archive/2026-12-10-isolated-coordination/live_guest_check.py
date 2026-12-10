"""Two distinct synthetic tasks through existing Viewer routes; no paid calls.

Default is inspection only. --submit accepts only previously unsubmitted exact
packets. Existing unknown calls are retained and never resent. No worker tick,
restart, foreground/input action or control change is available.
"""
from datetime import datetime, timezone
from fractions import Fraction
import ctypes
import hashlib
import json
from pathlib import Path
import sys

APP=Path(r'F:\logic-theorist\execution-kiosk-agents\isolated-coordination-20261210')
sys.path.insert(0,str(APP))
import isolated_packets as packets
from isolated_bridge import IsolatedBridge, read_json_file, write_new_json

HERE=Path(__file__).resolve().parent
science=packets.existing_packets()._load('science_workflow')


def retain(path,value):
    if not path.exists():
        write_new_json(path,value)
    if read_json_file(path)!=value:
        raise ValueError('Original fixture changed; preserve it and stop')


def fixture(route,pixels,fps):
    core=science.shared_core()
    request=next(x for x in core.examples() if x['operation']=='precision_evidence')
    request['data']['candidates'][0]['pixels_per_frame']=str(pixels)
    request['data']['candidates'][0]['frames_per_second']=str(fps)
    passage=f'Distinct synthetic {route} fixture: {pixels} pixels per frame at {fps} frames per second. Stationary brightness control is not motion.'
    path=HERE/(route+'-fixture.json')
    retain(path,{'data':request['data'],'assumptions':request['assumptions'],'description':passage})
    sha=hashlib.sha256(path.read_bytes()).hexdigest()
    request['source_refs']=[{'source_id':'isolated_guest_fixture','source_sha256':sha,
        'passage':passage,'excerpt_sha256':hashlib.sha256(passage.encode()).hexdigest()}]
    task={'task_id':'TASK-010','intent':'Verify this distinct benign guest calculation without desktop input or paid inference.',
        'action':'calculator','sources':[{'source_id':'synthetic','reference':path.name,'sha256':sha}],
        'acceptance_tests':[f'Motion result is exactly {pixels*fps} pixels per second.',
            'Stationary brightness change has zero displacement.',
            'Inspect the exact Ubuntu receipt, preserve controls and unknown calls.'],
        'calculation':{'operation':'shared_verification','question':passage,'origin':'synthetic','request':request}}
    packet=packets.prepare(task,'owner-ai-components',route=route)
    retain(HERE/(route+'-packet.json'),packet)
    return packet


def independent(evidence,expected):
    result=evidence['report']['results']['result']
    motion=next(x for x in result['candidates'] if x['id']=='motion')
    actual=motion['exact_pixels_per_second']
    control=result['control']
    delta=control['net_displacement_pixels']
    if (Fraction(actual['numerator'],actual['denominator'])!=expected
        or Fraction(delta['numerator'],delta['denominator'])!=0
        or control['brightness_change_is_not_motion_evidence'] is not True):
        raise ValueError('Independent fixture mathematics did not agree')
    return {'expected_pixels_per_second':expected,'independent_fraction_check':True,
        'stationary_displacement_pixels':0,'physical_motion_verified':False}


def main():
    submit='--submit' in sys.argv
    bridge=IsolatedBridge()
    before=ctypes.windll.user32.GetForegroundWindow()
    results=[]
    for route,pixels,fps in [('viewer-openclaw',7,24),('viewer-omega',8,25)]:
        packet=fixture(route,pixels,fps)
        observed=bridge.inspect(packet)
        if submit and observed['status']=='not_submitted':
            observed=bridge.submit(packet)
        summary={'route':route,'status':observed['status'],
            'project_id':observed.get('project_id'),'packet_sha256':packet['packet_sha256'],
            'guest_execution_observed':observed.get('guest_execution_observed',False),
            'reviewed_by_maren':False,'paid_requests_sent':0,'automatic_replay':False}
        if observed.get('guest_execution_observed'):
            ev=observed['guest_evidence']
            summary.update(independent(ev,pixels*fps))
            summary.update(science_receipt=ev['science_receipt'],
                input_sha256=ev['input_sha256'],result_sha256=ev['result_sha256'],
                execution_environment=ev['execution_environment'],
                same_implementation_recheck_passed=ev['same_implementation_recheck_passed'])
        elif 'guest_evidence' in observed:
            summary['unverified_evidence']=observed['guest_evidence']
        results.append(summary)
        print(json.dumps(summary),flush=True)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    evidence={'observed_utc':datetime.now(timezone.utc).isoformat(),'checks':results,
        'host_foreground_unchanged_during_this_sample':before==ctypes.windll.user32.GetForegroundWindow(),
        'host_input_actions':0,'worker_controls_changed':0,'private_source_reads':0,
        'scope':'Synthetic guest calculations and short passive foreground sample, not zero resource contention or long-term game/movie performance.',
        'automatic_replay':False,'paid_requests_sent':0,'dot_delivery_tested':False}
    dest=HERE/('Guest-check-'+stamp+'.json')
    write_new_json(dest,evidence)
    print(json.dumps({'evidence':str(dest)}))


if __name__=='__main__':
    main()
