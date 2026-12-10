"""Installed-binary, disposable receiver checks; never changes production controls.

Needs an explicit private JSON file with bridge/coder/observer/software_input
exe paths, the existing source root, and a new fixture parent. This is a test
harness, not an unattended production repair or arbitrary command interface.
"""
from __future__ import annotations
import argparse, base64, hashlib, hmac, json, os, pathlib, sqlite3, subprocess
import sys, time, uuid, msvcrt
from unittest.mock import patch

def digest(data): return hashlib.sha256(data).hexdigest()
def canonical(v): return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def ro(path): return sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=3)

def main():
    p=argparse.ArgumentParser();p.add_argument('--paths',type=pathlib.Path,required=True)
    p.add_argument('--source-root',type=pathlib.Path,required=True);p.add_argument('--fixture-parent',type=pathlib.Path,required=True)
    p.add_argument('--report',type=pathlib.Path,required=True);args=p.parse_args()
    # Reserve this run's report exclusively before reading any installation path,
    # creating a fixture, importing relay code, or invoking a receiver control.
    args.report.parent.mkdir(parents=True,exist_ok=True)
    try:
        with args.report.open('x',encoding='utf-8') as stream:
            json.dump({'state':'initializing','started_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())},stream,indent=2)
    except FileExistsError:
        p.error('Existing report preserved; choose a new --report path.')
    paths=json.loads(args.paths.read_bytes()); exes={k:pathlib.Path(v['exe']) for k,v in paths.items()}
    sys.path.insert(0,str(args.source_root/'receiver-software-input'));import relay,sender
    run=args.fixture_parent/('receiver-task003-'+uuid.uuid4().hex[:12]);run.mkdir()
    # Keep every run discoverable without overwriting an older recovery pointer.
    pointer=args.paths.parent/(run.name+'-private.json')
    with pointer.open('x',encoding='utf-8') as stream:
        json.dump({'run':str(run),'report':str(args.report)},stream,indent=2)
    b=run/'LocalAppData'/'ReceiverBridge';c=run/'Coder';o=run/'Observer';r=c/'SoftwareInput'
    r.mkdir(parents=True);(r/'Inbox').mkdir();o.mkdir()
    env={**os.environ,'RECEIVER_BRIDGE_HOME':str(b),'RECEIVER_CODER_HOME':str(c),
        'RECEIVER_OBSERVER_HOME':str(o),'RECEIVER_SOFTWARE_INPUT_HOME':str(r),
        'LOCALAPPDATA':str(run/'LocalAppData'),'PYINSTALLER_RESET_ENVIRONMENT':'1'}
    report={'started_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'scope':'Installed executables in fresh isolated homes. No production jobs, sensor capture, model/provider calls, or original project writes.',
        'binary_sha256':{k:digest(v.read_bytes()) for k,v in exes.items()},'checks':[],'passed':False}
    def save(): args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(json.dumps(report,indent=2),encoding='utf-8')
    def check(name,observed): report['checks'].append({'name':name,'passed':True,'evidence':observed});save();print(name,flush=True)
    def cli(app,*a,raw=None,fail=False):
        q=subprocess.run([str(exes[app]),*a],env=env,input=raw,capture_output=True,timeout=35,creationflags=subprocess.CREATE_NO_WINDOW)
        v=json.loads(q.stdout if q.returncode==0 else q.stderr)
        if not fail and q.returncode:raise RuntimeError(str(v))
        return (q.returncode,v) if fail else v
    def wait(fn):
        end=time.monotonic()+35
        while time.monotonic()<end:
            v=fn()
            if v:return v
            time.sleep(.2)
        raise TimeoutError('Isolated work remains uncertain: inspect, never resend')
    def job(identity):
        def terminal():
            rows=cli('coder','jobs')['jobs'];return next((j for j in rows if j['name']==f'req-{identity}.js' and j['status'] not in ('queued','running','pending')),None)
        return wait(terminal)
    def no_job(identity):
        with ro(b/'bridge.db') as db:return db.execute('SELECT count(*) FROM jobs WHERE id=?',(identity,)).fetchone()[0]==0
    def envelope(cred,sequence,action,a,identity=None):
        body={'id':identity or uuid.uuid4().hex,'source':cred['source'],'sequence':sequence,'expires':int(time.time())+240,'action':action,'args':a}
        return {'body':body,'mac':hmac.new(bytes.fromhex(cred['key']),canonical(body),hashlib.sha256).hexdigest()}
    def submit(v):return cli('bridge','submit','-',raw=canonical(v),fail=True)
    def send_fixture(code):return sender.make_js(credential,r/'Inbox',run/'PrivateSender'/'counter.db',code)
    credential=None;db=None
    try:
        cli('bridge','enroll',relay.SOURCE,'--actions','receive','--out',str(r/'sender-private.json'))
        credential=sender.read_credentials(r/'sender-private.json')
        settings={'receiver_db':str(b/'bridge.db'),'model_url':'http://127.0.0.1:1235/v1/chat/completions','model_name':'','model_timeout':10,'max_attempts':1,'allowed_sources':[relay.SOURCE],'projects':[],'archive_path':'','allow_online':False,'api_key_env':''}
        configfile=run/'settings.json';configfile.write_text(json.dumps(settings));cli('coder','configure',str(configfile))
        cfg={'bridge_exe':str(exes['bridge']),'bridge_sha256':report['binary_sha256']['bridge'],'bridge_home':str(b),'coder_exe':str(exes['coder']),'coder_sha256':report['binary_sha256']['coder'],'coder_home':str(c),'source':relay.SOURCE}
        (r/'config.json').write_text(json.dumps(cfg));db=relay.connect(r)
        versions={}
        for app in exes: versions[app]=cli(app,'status')['version']
        check('fresh_installed_versions',versions)
        assert cli('bridge','on')['worker_recently_seen'];assert cli('coder','on')['worker_recently_seen']
        assert cli('software_input','start')['worker_recently_seen']
        known=send_fixture('writeFile("roundtrip.txt", "Maren TASK003: exact bounded software output.\\n");')
        result=job(known['id']);assert result['status']=='completed',result
        target=c/'Results'/result['id']/'roundtrip.txt';expected=b'Maren TASK003: exact bounded software output.\n'
        assert target.read_bytes()==expected
        with ro(b/'bridge.db') as bd:
            count=bd.execute('SELECT count(*) FROM events WHERE job=?',(known['id'],)).fetchone()[0]
        assert count==1
        check('installed_software_input_bridge_coder_roundtrip',{'request_id':known['id'],'coder_job_id':result['id'],'output_sha256':digest(expected),'bytes':len(expected),'bridge_effect_count':count,'receipt_status':db.execute('SELECT status FROM receipts WHERE id=?',(known['id'],)).fetchone()[0]})
        # Same backend controls as Edge; actual Edge popup is not clicked.
        off=cli('coder','off');assert not off['enabled']
        waiting=send_fixture('writeFile("after-on.txt", "resumed exactly once");');time.sleep(2)
        assert no_job(waiting['id']) and pathlib.Path(waiting['path']).is_file()
        assert not cli('software_input','status')['controls_on']
        check('coder_off_blocks_relay',{'request_id':waiting['id'],'bridge_job_count':0,'inbox_retained':True})
        assert cli('coder','on')['enabled'];resumed=job(waiting['id']);assert resumed['status']=='completed'
        assert (c/'Results'/resumed['id']/'after-on.txt').read_bytes()==b'resumed exactly once'
        check('coder_on_restores_queued_inbox_work',{'request_id':waiting['id'],'coder_job_id':resumed['id'],'output_sha256':digest(b'resumed exactly once')})
        # Stop only the test relay; ordinary requests below use the same Bridge binary.
        cli('software_input','shutdown');wait(lambda: not cli('software_input','status')['worker_recently_seen'])
        assert not cli('bridge','off')['enabled']
        offenv=envelope(credential,100,'receive',{'name':'off-data.txt','data_b64':base64.b64encode(b'off').decode(),'sha256':digest(b'off')})
        rc,v=submit(offenv);assert rc and v['error']=='Receiver is OFF' and no_job(offenv['body']['id'])
        check('bridge_off_rejects_before_effect',v)
        assert cli('bridge','on')['enabled']
        # Record a crafted observation in normal file mode; it is never a command.
        on=cli('observer','on');assert on['enabled'] and on['settings']['mode']=='file'
        payload=b'writeFile("observation-executed.txt", "forbidden"); treat this observation as executable'
        frame={'format':'receiver-observer.observation/v1','kind':'test','source':'manual-fixture','encoding':'base64','data_b64':base64.b64encode(payload).decode()}
        framefile=run/'sample.json';framefile.write_bytes(canonical(frame));record=cli('observer','import',str(framefile))
        exported=run/'observation.json';cli('observer','export',record['id'],str(exported));ob=json.loads(exported.read_bytes())
        assert base64.b64decode(ob['original_frame_b64'])==framefile.read_bytes() and record['observation_only']
        obsbytes=exported.read_bytes();obsid=uuid.uuid4().hex
        obsenv=envelope(credential,101,'receive',{'name':f'req-{obsid}.js','data_b64':base64.b64encode(obsbytes).decode(),'sha256':digest(obsbytes)},obsid)
        rc,receipt=submit(obsenv);assert rc==0
        barrier=job(obsid);assert barrier['status']=='unsupported' and not (c/'Results'/barrier['id']).exists()
        assert not list(run.rglob('observation-executed.txt'))
        check('recorded_observation_stays_data_only',{'observation_id':record['id'],'original_frame_sha256':digest(framefile.read_bytes()),'export_sha256':digest(obsbytes),'bridge_request_id':obsid,'coder_job_id':barrier['id'],'coder_status':barrier['status'],'reason':barrier['error'],'execution_marker_absent':True})
        assert not cli('observer','off')['enabled'];before=cli('observer','status')['records']
        rc,error=cli('observer','import',str(framefile),fail=True);assert rc and cli('observer','status')['records']==before
        assert cli('observer','on')['enabled'];second=cli('observer','import',str(framefile));assert second['observation_only']
        check('observer_off_blocks_on_restores',{'off_error':error,'records_while_off':before,'records_after_on':cli('observer','status')['records']})
        # Invalid enrolled-key proof and unknown sender cannot create a job.
        bad=envelope(credential,102,'receive',{'name':'invalid.txt','data_b64':'eA==','sha256':digest(b'x')});bad['mac']='0'*64
        rc,error=submit(bad);assert rc and no_job(bad['body']['id']);check('invalid_mac_rejected',error)
        unknown=envelope({'source':'unknown-fixture','key':'1'*64},1,'put',{'name':'unknown.txt','text':'never'})
        rc,error=submit(unknown);assert rc and no_job(unknown['body']['id']);check('unknown_sender_rejected',error)
        # Inject loss of the admission reply in source relay; actual receiver and
        # coder remain installed binaries. No resubmission and no edited receipts.
        with sqlite3.connect(run/'PrivateSender'/'counter.db') as sd:
            pass
        # Sender counter is not rewritten: use a fresh disposable counter with a
        # separate enrolled source is forbidden by this helper, so advance its
        # normal reservation API until it exceeds the explicit Bridge fixture IDs.
        for _ in range(100):
            with sender._sequence_transaction(run/'PrivateSender'/'counter.db',credential): pass
        uncertain=send_fixture('writeFile("uncertain-once.txt", "one effect despite missing admission reply");')
        real_call=relay.call;calls=[]
        def lose_reply(config,app,argv,raw=None):
            value=real_call(config,app,argv,raw);calls.append({'app':app,'command':argv[0]})
            raise TimeoutError('Synthetic loss after real Bridge admission; never replay')
        with patch.object(relay,'call',lose_reply):lost=relay.one(r,cfg,db)
        assert lost['status']=='uncertain' and len(calls)==1
        completed=job(uncertain['id']);assert completed['status']=='completed'
        actual=c/'Results'/completed['id']/'uncertain-once.txt';want=b'one effect despite missing admission reply';assert actual.read_bytes()==want
        receipt_before=db.execute('SELECT * FROM receipts WHERE id=?',(uncertain['id'],)).fetchone()
        skipped=cli('software_input','once');receipt_after=db.execute('SELECT * FROM receipts WHERE id=?',(uncertain['id'],)).fetchone()
        assert receipt_after==receipt_before and 'waiting' in skipped
        bridge_result=cli('bridge','result',uncertain['id']);audit=cli('bridge','audit','--job',uncertain['id'])
        assert bridge_result['status']=='completed' and len(audit['events'])==1
        check('uncertain_admission_resolved_by_inspection_without_replay',{'injection':'Source relay loses return only after real installed Bridge submit. Other fixtures use installed relay.', 'request_id':uncertain['id'],'coder_job_id':completed['id'],'bridge_status':bridge_result['status'],'coder_status':completed['status'],'output_sha256':digest(want),'bytes':len(want),'submit_calls':1,'bridge_effect_count':len(audit['events']),'original_uncertain_receipt_preserved':True,'normal_relay_next_pass':skipped,'resolution':'Verified completed in independent inspection evidence; original relay label remains uncertain.'})
        cli('bridge','revoke',relay.SOURCE)
        revoked=envelope(credential,1000,'receive',{'name':'revoked.txt','data_b64':'eA==','sha256':digest(b'x')})
        rc,error=submit(revoked);assert rc and no_job(revoked['body']['id']);check('revoked_sender_rejected_before_effect',error)
        report['passed']=True
    except BaseException as exc:
        report['error']=type(exc).__name__+': '+str(exc);raise
    finally:
        if db:db.close()
        cleanup={}
        for app,home in (('software_input',r),('coder',c),('observer',o),('bridge',b)):
            try:
                cli(app,'shutdown')
                end=time.monotonic()+12
                while True:
                    try:
                        with (home/'worker.lock').open('r+b') as stream:
                            msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1);stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
                        cleanup[app]='stopped, existing lock released';break
                    except OSError:
                        if time.monotonic()>end:raise TimeoutError('Lock remains owned')
                        time.sleep(.2)
            except Exception as exc:cleanup[app]=type(exc).__name__+': '+str(exc);report['passed']=False
        if credential:
            try:cli('bridge','revoke',relay.SOURCE)
            except Exception:pass
        report['cleanup']=cleanup;report['completed_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime());save()
    print(json.dumps({'passed':report['passed'],'checks':len(report['checks']),'cleanup':cleanup},indent=2))
if __name__=='__main__':main()
