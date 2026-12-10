import importlib.util
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(HERE))
sys.path.insert(0,str(ROOT/'assistant-viewer'))
import coordination_client

def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result

class Tests(unittest.TestCase):
    def test_all_36_viewer_selections_use_typed_shared_entry_without_model(self):
        t=module('staged_coordination_transport',HERE/'viewer/transport.py')
        t.ROOT=ROOT
        answer={'ok':True,'caller':'placeholder','input_sha256':'a'*64,'result':{'state':'ready','result_observed':False}}
        for mode in ('openclaw','omega'):
            for engine in sorted(t.ENGINES):
                for profile in ('default','male','female'):
                    with self.subTest(mode=mode,engine=engine,profile=profile), tempfile.TemporaryDirectory() as home:
                        client=t.Transport(state_dir=Path(home),runner=lambda *a,**kw:self.fail('No model process'),
                            resource_api=None, memory=None)
                        client.prompt_limit=lambda _:24000
                        with patch.object(coordination_client,'call',return_value=answer) as call:
                            result=client.send(mode,'/coordinate {"action":"catalog"}',engine=engine,learning_profile=profile)
                        self.assertEqual(call.call_args.args,(mode,{'action':'catalog'}))
                        self.assertEqual(result['requested_engine'],engine)
                        self.assertEqual(result['learning_profile'],profile)
                        self.assertFalse(result['model_inference_used'])
                        self.assertEqual(result['status'],'coordination_receipt')
    def test_existing_uncertain_viewer_turn_blocks_new_intake(self):
        helper=module('coordination_viewer_helper_test',HERE/'viewer_coordination.py')
        class Transport:
            _mutex=threading.Lock()
            def _saved(self): return [{'uncertain':True}]
        with patch.object(coordination_client,'call',side_effect=AssertionError('No intake')):
            with self.assertRaises(ValueError): helper.call(Transport(),'omega',{'action':'submit'},None,'local_ai','default')
    def test_staged_omega_sdk_uses_fixed_caller(self):
        sdk=module('staged_coordination_omega',HERE/'omega/omega_execution_kiosk.py')
        with patch('subprocess.Popen',side_effect=RuntimeError('Fixed process reached')) as process:
            with self.assertRaisesRegex(RuntimeError,'Fixed process reached'): sdk.coordinate({'action':'catalog'})
        self.assertEqual(process.call_args.args[0][-2:],['--caller','omega'])
    def test_stop_during_lock_wait_prevents_submission(self):
        t=module('staged_coordination_cancel',HERE/'viewer/transport.py');t.ROOT=ROOT
        cancel=threading.Event()
        @contextmanager
        def slot(*a,**kw): cancel.set();yield
        with tempfile.TemporaryDirectory() as home:
            transport=t.Transport(state_dir=Path(home));transport.prompt_limit=lambda _:24000
            with patch.object(t,'_slot',slot),patch.object(coordination_client,'call',side_effect=AssertionError('No submission')):
                result=transport.send('omega','/coordinate {"action":"status"}',cancellation_event=cancel)
            self.assertEqual(result['status'],'not_sent')

if __name__=='__main__': unittest.main()
