"""Offline independent arithmetic/data check; never submits or executes a job."""
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / 'archive' / '2026-12-10-task011'

def require(condition, message):
    if not condition: raise ValueError(message)

def verify(task, evidence, source):
    require(task['task_id']=='TASK-011', 'Wrong task identity')
    request = task['calculation']['request']
    data = request['data']; candidate = data['candidates'][0]
    require(len(data['candidates'])==1, 'Unexpected additional candidate')
    require(candidate['pixels_per_frame']=='9.25' and candidate['frames_per_second']=='24', 'Source inputs differ')
    require(data['control']=={'positions_pixels':[5,5,5], 'brightness':[12,23,34]}, 'Control differs')
    require(task['intent'].encode('utf8')==source, 'Original comment changed')
    ref = request['source_refs'][0]
    require(ref['source_sha256']==hashlib.sha256(source).hexdigest(), 'Source checksum differs')
    excerpt = ref['passage'].encode('utf8')
    require(excerpt in source and ref['excerpt_sha256']==hashlib.sha256(excerpt).hexdigest(), 'Excerpt binding differs')
    result = evidence['result']['reported_result']
    answer = result['candidates'][0]['exact_pixels_per_second']
    rational = Fraction(candidate['pixels_per_frame']) * Fraction(candidate['frames_per_second'])
    decimal = Decimal(candidate['pixels_per_frame']) * Decimal(candidate['frames_per_second'])
    require(rational==Fraction(answer['numerator'],answer['denominator'])==Fraction(decimal), 'Arithmetic differs')
    positions = data['control']['positions_pixels']
    brightness = data['control']['brightness']
    require(len(set(positions))==1 and len(set(brightness))>1, 'Control premise differs')
    control = result['control']
    displacement = control['net_displacement_pixels']
    require(Fraction(displacement['numerator'],displacement['denominator'])==positions[-1]-positions[0]==0, 'Control result differs')
    require(control['stationary_position'] is True and control['brightness_changed'] is True, 'Control flags differ')
    require(control['brightness_change_is_not_motion_evidence'] is True, 'Control scope differs')
    require(evidence['guest_receipt']['execution_environment']=='ubuntu-wsl2', 'Recorded target differs')
    require(evidence['provenance']['independently_authenticated_dot_caller'] is False, 'Unsupported Dot-authentication claim')
    return {'exact_pixels_per_second':str(rational),'independent_decimal':str(decimal),
            'stationary_displacement':0,'brightness_changed':True,
            'scope':'Offline arithmetic and saved-data consistency only; not independent runtime or sender attestation.'}

def main():
    task=json.loads((ARCHIVE/'TASK-011-calculator-task.json').read_text(encoding='utf8'))
    evidence=json.loads((ARCHIVE/'TASK-011-evidence.json').read_text(encoding='utf8'))
    source=(ARCHIVE/'TASK-011-source-comment.txt').read_bytes()
    result=verify(task,evidence,source)
    rejected=[]
    for kind in ('wrong_answer','wrong_input','wrong_source','false_dot_authentication'):
        bad_task,bad_evidence,bad_source=deepcopy(task),deepcopy(evidence),source
        if kind=='wrong_answer': bad_evidence['result']['reported_result']['candidates'][0]['exact_pixels_per_second']['numerator']=223
        elif kind=='wrong_input': bad_task['calculation']['request']['data']['candidates'][0]['pixels_per_frame']='9.5'
        elif kind=='wrong_source': bad_source+=b' altered'
        else: bad_evidence['provenance']['independently_authenticated_dot_caller']=True
        try: verify(bad_task,bad_evidence,bad_source)
        except ValueError: rejected.append(kind)
        else: raise RuntimeError('Invalid evidence accepted: '+kind)
    print(json.dumps({'valid_evidence_passed':True,'rejected_cases':rejected,'result':result},indent=2))

if __name__=='__main__': main()
