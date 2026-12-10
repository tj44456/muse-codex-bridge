"""Test report preservation without importing relay or launching receivers."""
import argparse,contextlib,hashlib,importlib.util,io,json,pathlib,sys,tempfile,time
from unittest.mock import patch

def main():
    p=argparse.ArgumentParser();p.add_argument('--report',type=pathlib.Path,required=True);args=p.parse_args()
    sys.dont_write_bytecode=True
    module_path=pathlib.Path(__file__).with_name('verify_receiver.py')
    spec=importlib.util.spec_from_file_location('receiver_reuse_guard_fixture',module_path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    with tempfile.TemporaryDirectory(prefix='task003-report-guard-') as temporary:
        root=pathlib.Path(temporary);sentinel=root/'original-report.json'
        original=b'{"original_evidence":"preserve these exact bytes"}\n';sentinel.write_bytes(original)
        fixture=root/'must-not-be-created';missing_paths=root/'must-not-read.json'
        argv=['verify_receiver.py','--paths',str(missing_paths),'--source-root',str(root/'missing-source'),
              '--fixture-parent',str(fixture),'--report',str(sentinel)]
        errors=io.StringIO()
        with patch.object(sys,'argv',argv),patch.object(module.subprocess,'run') as launch,contextlib.redirect_stderr(errors):
            try:module.main()
            except SystemExit as exc:exit_code=exc.code
            else:raise AssertionError('Existing report was not refused')
            assert exit_code==2 and launch.call_count==0
        assert 'Existing report preserved; choose a new --report path.' in errors.getvalue()
        assert sentinel.read_bytes()==original and not fixture.exists()
        assert not missing_paths.exists() and len(list(root.iterdir()))==1
        result={'at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'passed':True,
            'existing_report_refused_before_path_read_or_fixture':True,'receiver_launch_calls':0,
            'sentinel_unchanged_sha256':hashlib.sha256(original).hexdigest(),'fixture_created':False,
            'scope':'Disposable sentinel only. No receiver or production control launched; the eleven installed-binary fixtures were not rerun.'}
    with args.report.open('x',encoding='utf-8') as stream:json.dump(result,stream,indent=2)
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
