"""Independent Fraction checks of retained guest results; no dispatch/API calls."""
from __future__ import annotations
from fractions import Fraction
import hashlib
import json
from pathlib import Path

PRIVATE=Path(r'F:\ExecutionKiosk\Integrations\CoordinationConnectors\webui\normal-client-tests')
PUBLIC=Path(r'F:\logic-theorist\maintenance\normal-model-coordination-20261210\webui')
AVOGADRO=602214076000000000000000

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf8')).hexdigest()

def rational(value):
    return Fraction(int(value['numerator']),int(value['denominator']))

def verify(route,source,observation):
    volume=3 if route=='webui-qwen'else 4
    assert source['key']=='task016-'+route+'-01'
    expected=Fraction(volume*AVOGADRO,18)
    calculation=source['calculation']
    assert calculation['operation']=='molecule_count'
    for key,value,unit in [('volume',volume,'mL'),('density',1,'g/mL'),('molar_mass',18,'g/mol')]:
        assert calculation[key]=={'lower':value,'upper':value,'value':value,'unit':unit}, 'Known source input differs'
    assert observation.get('key')==source['key']and observation.get('task_id')==source['task_id']
    if observation.get('state')!='result_observed':
        return {'route':route,'state':observation.get('state'),'independently_verified':False,'automatic_replay_allowed':False,'reason':'Retained result not yet observed; no recomputation or submission'}
    evidence=observation['mathematical_evidence'];report=evidence['report'];result=report['results']
    assert evidence['execution_environment']=='ubuntu-wsl2'and evidence['status']=='observed_guest_computation'
    assert evidence['input_sha256']==report['input_sha256']==digest(calculation), 'Guest input not exact source'
    assert evidence['result_sha256']==digest(report), 'Guest result digest differs'
    assert report['report_kind']=='molecule_count'and report['data_origin']=='synthetic'
    assert int(result['avogadro_per_mol_exact'])==AVOGADRO
    assert rational(result['central_count'])==expected
    enclosure=result['input_bound_count_interval']
    assert rational(enclosure['lower'])==expected==rational(enclosure['upper'])
    assert report['physical_outcome_established']is False and report['external_change_applied']is False
    return {'route':route,'state':observation['state'],'task_id':source['task_id'],'stable_key':source['key'],
            'exchange_id':observation['exchange_id'],'receipt_sha256':observation['receipt_sha256'],
            'science_receipt':evidence['science_receipt'],'input_sha256':evidence['input_sha256'],'result_sha256':evidence['result_sha256'],
            'volume_ml':volume,'density_g_per_ml':1,'molar_mass_g_per_mol':18,'avogadro_exact':str(AVOGADRO),
            'expected_numerator':str(expected.numerator),'expected_denominator':str(expected.denominator),
            'central_and_lower_upper_exactly_equal':True,'independently_verified':True,'method':'Python fractions.Fraction(volume * exact Avogadro, 18); independent of installed science implementation',
            'assumptions':['Synthetic supplied volume/density/molar mass and bulk-composition model; not a physical measurement','Reported decimal is rounded; exact rational numerator/denominator were compared'],
            'guest_computation_language_model_used':False,'new_model_calls':0,'new_tool_dispatches':0,'external_or_physical_application_verified':False,
            'maren_review_received':False,'automatic_replay_allowed':False}

def run():
    results=[]
    for route in ('webui-qwen','webui-helper'):
        folder=PRIVATE/route;source=json.loads((folder/'source.json').read_text(encoding='utf8'))
        path=max(folder.glob('bound-math-inspect-*.json'),key=lambda p:p.stat().st_mtime)
        result=verify(route,source,json.loads(path.read_text(encoding='utf8')))
        result['saved_observation_sha256']=hashlib.sha256(path.read_bytes()).hexdigest();results.append(result)
    public={'schema':'task016.webui-independent-mathematics/v1','results':results,'api_calls':0,'model_calls':0,'dispatches':0}
    (PUBLIC/'Independent-WebUI-mathematics.json').write_text(json.dumps(public,indent=2)+'\n',encoding='utf8')
    print(json.dumps(public,indent=2))

if __name__=='__main__':run()
