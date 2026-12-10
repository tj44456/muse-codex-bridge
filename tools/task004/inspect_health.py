"""Read-only current source/task identity, reports, queue counts and D status.

Only fixed local status reads occur. No starts, model calls, lock clearance,
database updates or checkpoint repair. Raw job/prompt content is never emitted.
"""
from contextlib import closing
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
import argparse

STATE = Path(r'F:\ExecutionKiosk\Integrations')
M = Path(r'F:\logic-theorist\execution-kiosk-agents\learning-live-20261209\maintenance')
PS = r'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe'


def read(path): return json.loads(path.read_bytes())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def queue(path, table):
    # Both identifiers are constants in main; report only grouped counts.
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True, timeout=2)) as db:
        db.execute('PRAGMA query_only=ON')
        return {'integrity':db.execute('PRAGMA quick_check').fetchone()[0],
                'states':dict(db.execute('SELECT status,COUNT(*) FROM '+table+' GROUP BY status')),
                'readonly_connection':True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save',type=Path,required=True)
    args = parser.parse_args()
    # Refuse old evidence before source/task/queue inspection begins. Exclusive
    # final creation also preserves a file created by someone else meanwhile.
    args.save = args.save.absolute()
    if os.path.lexists(args.save):
        parser.error('Report destination already exists; choose a new file')
    start = time.time()
    protected = {str(STATE/name/'control.json'):sha(STATE/name/'control.json') for name in ('AssistantGuardian','AssistantGuardianPeers')}
    recovery = STATE/'IterationRecovery'
    names = ('multipart-streaming-slow-state.json','multipart-streaming-slow-last-run.json')
    protected.update({str(recovery/name):sha(recovery/name) for name in names})
    sys.path.insert(0,str(M))
    import maintenance_status
    observed = maintenance_status.status(M/'live-20261209-v1')
    reports = []
    for role, path in (('guardian',STATE/'AssistantGuardian/latest.json'),('peer_a',STATE/'AssistantGuardianPeers/peer_a/latest.json'),('peer_b',STATE/'AssistantGuardianPeers/peer_b/latest.json')):
        value = read(path)
        row = {'role':role,'status':value.get('status'),'sequence':value.get('sequence'),
               'report_age_seconds':round(time.time()-value['observed_at'],3),
               'report_sha256':sha(path),'provider_calls':value.get('provider_calls'),
               'replayed_jobs':value.get('replayed_jobs'),'actions':value.get('repairs',value.get('starts'))}
        if role == 'guardian':
            row['components'] = {k:{f:v.get(f) for f in ('health','action','reason','repair_supported','uncertain_work')} for k,v in value['components'].items()}
            # Include scope so registration alone is not mistaken for runtime.
            for key, component in value['components'].items():
                meta = component.get('metadata',{})
                if 'scope' in meta: row['components'][key]['observation_scope']=meta['scope']
            merlin = value['components']['merlin_vm'].get('observation',{})
            row['merlin_reported_queue'] = {k:merlin.get(k) for k in ('state_counts','total_jobs','unknown_jobs','unresolved_jobs','set_aside_unknown_jobs','inference_tested')}
            row['learning_worker_reported_lanes'] = value['components']['learning_workers'].get('metadata',{}).get('lanes')
        else:
            row['targets'] = {k:{f:v.get(f) for f in ('action','reason','error_type')} for k,v in value['observations'].items()}
        reports.append(row)
    ledger = read(STATE/'AssistantGuardianPeers/ledger.json')
    peers = {key:{'pending':value['pending'],'attempt_count':len(value['attempt_times']),'failure_count':value['failure_count']} for key,value in ledger['lanes'].items()}
    queues = {}
    for label,path,table in (
        ('local_control',Path(r'F:\ExecutionKiosk\LocalFirstControl\state\control.sqlite3'),'invocations'),
        ('eight_calculator_worker',STATE/'VerifiedCalculations/state/journal.sqlite','jobs'),
        ('quantum_worker',Path(r'F:\ExecutionKiosk\QuantumCalculations\state\journal.sqlite'),'jobs'),
        ('learning_worker',Path(r'F:\ExecutionKiosk\LearningCalculations\state\journal.sqlite'),'jobs'),
    ):
        try: queues[label]=queue(path,table)
        except Exception as error: queues[label]={'status':'inspection_required','error_type':type(error).__name__}
    ps = subprocess.run([PS,'-NoProfile','-NonInteractive','-Command',"Get-Volume -DriveLetter D | Select-Object DriveLetter,HealthStatus,OperationalStatus | ConvertTo-Json -Compress"],capture_output=True,timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    volume = json.loads(ps.stdout.decode('utf-8-sig')) if ps.returncode==0 else {'status':'read_failed','exit_code':ps.returncode}
    dirty = subprocess.run(['fsutil.exe','dirty','query','D:'],capture_output=True,timeout=10,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    rs,rl = read(recovery/names[0]),read(recovery/names[1])
    preserved = {Path(k).parent.name+'/'+Path(k).name:sha(Path(k))==v for k,v in protected.items()}
    result = {'schema':'task004-readonly-health/v1','checked_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
              'duration_seconds':round(time.time()-start,3),
              'source_and_task_verification':observed['source_and_task_verification'],
              'maintenance_holds_present':bool(observed['maintenance_holds_present']),
              'reports':reports,'peer_repair_ledger':peers,'local_queues':queues,
              'drive_d':{'volume':volume,'dirty_query_exit_code':dirty.returncode,'dirty_query':dirty.stdout.decode('utf-8','replace').strip(),'repair_attempted':False},
              'incomplete_checkpoint':{'status':rl.get('status'),'reason':rl.get('reason'),'pending_present':rs.get('pending') is not None,'last_failure_type':rs.get('last_failure',{}).get('code'),'published_record_count':len(rs.get('records',[])),'last_attempt_duration_seconds':round(rs.get('last_failure',{}).get('at',0)-rs.get('last_attempt',0),3),'automatic_restore':rl.get('scope',{}).get('automatic_restore'),'metadata_hashes':{name:sha(recovery/name) for name in names},'archive_contents_read':False},
              'protected_metadata_unchanged_during_inspection':preserved,
              'production_mutations':False,'provider_calls':0,'job_replay':False,
              'limits':'Latest Guardian/peer observations plus direct local queue counts. Not an inventory of every gateway/tool job; not current model inference or physical device verification.'}
    args.save.parent.mkdir(parents=True,exist_ok=True)
    with args.save.open('x',encoding='utf-8') as stream:
        stream.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'saved':str(args.save),'source_verification':result['source_and_task_verification'],'preserved':all(preserved.values()),'queues':queues,'drive_d':volume}))


if __name__ == '__main__':main()
