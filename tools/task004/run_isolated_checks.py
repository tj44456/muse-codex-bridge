"""Copy reviewed local code into fresh F: fixtures, run finite offline suites.

Does not install, modify production state, call models or start real services.
No network or subprocess is permitted inside a test-suite process.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import uuid

TOOLS = Path(__file__).resolve().parent
CONTROL = Path(r'F:\ExecutionKiosk\LocalFirstControl\releases\20261209-learning-v1')
GUARDIAN = Path(r'F:\ExecutionKiosk\AssistantGuardian-20261209')
PEER = Path(r'F:\ExecutionKiosk\AssistantGuardianPeers-20261209\peer_a')
OLD = Path(r'D:\ExecutionKiosk')
MAINTENANCE = Path(r'F:\logic-theorist\execution-kiosk-agents\learning-live-20261209\maintenance')


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture-parent', type=Path, required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    args = parser.parse_args()
    # Reserve a new evidence directory before creating any fixture. Never
    # replace an earlier test record, including on an interrupted rerun.
    args.evidence = args.evidence.absolute()
    if os.path.lexists(args.evidence):
        parser.error('Evidence destination already exists; choose a new directory')
    args.evidence.mkdir(parents=True, exist_ok=False)
    root = args.fixture_parent.resolve()/('task004-'+uuid.uuid4().hex)
    root.mkdir(parents=True, exist_ok=False)
    inventory = []
    def copy(source, folder, name=None):
        folder.mkdir(parents=True, exist_ok=True)
        target = folder/(name or source.name)
        shutil.copyfile(source, target)
        assert sha(source) == sha(target)
        inventory.append({'group':folder.name,'file':target.name,'sha256':sha(target)})

    control = root/'controller'
    for source in CONTROL.glob('*.py'): copy(source, control)
    copy(TOOLS/'test_authorization.py', control)
    guardian = root/'guardian-fixture'
    for name in ('guardian.py','policy.py','guardian_store.py','local_adapter.py'):
        copy(GUARDIAN/name, guardian)
    for name in ('test_guardian.py','test_policy.py','test_local_adapter.py'):
        copy(OLD/'AssistantGuardian-20261205'/name, guardian)
    peer = root/'peer-fixture'
    for name in ('watch.py','peer_policy.py','guardian_store.py'): copy(PEER/name, peer)
    copy(OLD/'AssistantGuardianPeers-20261205/staged/test_watch.py', peer)
    maintenance = root/'maintenance-fixture'
    for name in ('maintenance_install.py','test_maintenance_install.py'): copy(MAINTENANCE/name, maintenance)
    publication = root/'publication-fixture'
    copy(MAINTENANCE.parent/'calculators/publish.py', publication)
    copy(TOOLS/'test_publication_rollback.py', publication)
    bootstrap = '''import os,sys,socket,subprocess,unittest
from unittest.mock import patch
sys.path.insert(0,sys.argv[1])
def denied(*a,**k): raise AssertionError("Network/process launch forbidden in isolated test")
with patch.object(socket,"socket",denied),patch.object(subprocess,"Popen",denied):
 suite=unittest.defaultTestLoader.loadTestsFromNames(sys.argv[2:])
 result=unittest.TextTestRunner(verbosity=2).run(suite)
 print("TASK004_TEST_COUNT="+str(result.testsRun))
 sys.exit(0 if result.wasSuccessful() else 1)
'''
    env = dict(os.environ, TASK004_FIXTURE_RELEASE=str(control), TASK004_FIXTURE_ROOT=str(root), TMP=str(root), TEMP=str(root), PYTHONDONTWRITEBYTECODE='1')
    results = []
    for label, directory, modules in (
        ('authorization',control,['test_authorization']),
        ('guardian',guardian,['test_guardian','test_policy','test_local_adapter']),
        ('peers',peer,['test_watch']),
        ('maintenance',maintenance,['test_maintenance_install']),
        ('publication-rollback',publication,['test_publication_rollback']),
    ):
        started = time.monotonic()
        value = subprocess.run([sys.executable,'-I','-B','-c',bootstrap,str(directory),*modules], env=env, capture_output=True, timeout=90, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        raw = value.stdout+value.stderr
        text = raw.decode('utf-8','replace').replace(str(root),'<disposable-fixture>')
        (args.evidence/(label+'-tests.txt')).write_text(text, encoding='utf-8')
        counts = [line.split('=',1)[1] for line in text.splitlines() if line.startswith('TASK004_TEST_COUNT=')]
        results.append({'suite':label,'exit_code':value.returncode,'tests':int(counts[-1]) if counts else None,'elapsed_seconds':round(time.monotonic()-started,3),'network_and_subprocess_disabled':True})
    (args.evidence/'fixture-source-hashes.json').write_text(json.dumps(inventory,indent=2)+'\n')
    summary = {'schema':'task004-isolated-tests/v1','checked_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'suites':results,'all_passed':all(row['exit_code']==0 for row in results),'production_mutations':False,'provider_calls':0,'scope':'Installed source bytes copied into disposable stores. Injected owner and task interfaces, not human authentication or live service repair. Peer bootstrap was not invoked because fixture role is not a live peer.'}
    (args.evidence/'isolated-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))
    return 0 if summary['all_passed'] else 1


if __name__ == '__main__': raise SystemExit(main())
