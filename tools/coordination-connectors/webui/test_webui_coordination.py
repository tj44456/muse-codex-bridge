"""Isolated source/identity/schema tests; no live API or inference."""
from __future__ import annotations
import ast
import asyncio
import copy
import functools
import hashlib
import importlib.util
import inspect
import json
from pathlib import Path
import tempfile
import time
import types
import typing
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
INSTALLED=Path(r'F:\ExecutionKiosk\Integrations\OpenWebUI\venv\Lib\site-packages\open_webui')

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

tool=load('webui_candidate',HERE/'shared_coordination_tool.py')
installer=load('webui_installer',HERE/'install_webui.py')

def functions(path,names,namespace):
    tree=ast.parse(path.read_text(encoding='utf8'))
    selected=[x for x in tree.body if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef)) and x.name in names]
    if len(selected)!=len(names):raise AssertionError('Installed expected functions absent')
    exec(compile(ast.Module(body=selected,type_ignores=[]),str(path),'exec'),namespace)
    return namespace


class ToolTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=Path(self.tmp.name);self.binding=p/'owner.json';self.client=p/'client.py'
        self.client.write_text("import hashlib,json\ndef call(caller,request):\n raw=json.dumps(request,allow_nan=False,ensure_ascii=True,separators=(',',':')).encode('ascii')\n return {'ok':True,'caller':caller,'input_sha256':hashlib.sha256(raw).hexdigest(),'result':{'action':request.get('action'),'accepted':False}}\n",encoding='utf8')
        self.binding.write_text(json.dumps({'version':1,'owner_id':'fixture-owner','client_sha256':hashlib.sha256(self.client.read_bytes()).hexdigest()}),encoding='utf8')
        for name,value in [('_CLIENT',self.client),('_BINDING',self.binding)]:
            patcher=patch.object(tool,name,value);patcher.start();self.addCleanup(patcher.stop)
        self.user={'id':'fixture-owner','role':'admin'};self.model={'id':'qwen3-4b-instruct-2507'}
        self.meta={'user_id':'fixture-owner','model_id':self.model['id'],'model':copy.deepcopy(self.model)}
    def call(self,text='{"action":"catalog"}',user=None,model=None,meta=None):
        return asyncio.run(tool.Tools().shared_coordination(text,self.user if user is None else user,self.model if model is None else model,self.meta if meta is None else meta))
    def test_qwen_binding(self):self.assertEqual(self.call()['caller'],'webui-qwen')
    def test_helper_original_survives_task_model_override(self):
        m=copy.deepcopy(self.meta);m['model_id']='ai-training-helper-local';m['model']={'id':m['model_id']}
        self.assertEqual(self.call(meta=m)['caller'],'webui-helper')
    def test_wrong_owner(self):self.assertEqual(self.call(user={'id':'other','role':'admin'})['status'],'rejected')
    def test_nonadmin(self):self.assertEqual(self.call(user={'id':'fixture-owner','role':'user'})['status'],'rejected')
    def test_missing_context(self):self.assertEqual(self.call(meta={})['status'],'rejected')
    def test_metadata_owner_mismatch(self):
        m=copy.deepcopy(self.meta);m['user_id']='other';self.assertEqual(self.call(meta=m)['status'],'rejected')
    def test_unknown_model(self):self.assertEqual(self.call(model={'id':'external'})['status'],'rejected')
    def test_original_model_mismatch(self):
        m=copy.deepcopy(self.meta);m['model']['id']='other';self.assertEqual(self.call(meta=m)['status'],'rejected')
    def test_unknown_original_profile(self):
        m=copy.deepcopy(self.meta);m['model_id']='new-model';self.assertEqual(self.call(meta=m)['status'],'rejected')
    def test_missing_identity_file(self):
        self.binding.unlink();self.assertEqual(self.call()['status'],'rejected')
    def test_changed_client(self):
        self.client.write_text('raise RuntimeError("secret")');self.assertEqual(self.call()['status'],'rejected')
    def test_invalid_json(self):
        for value in ('[]','{"a":NaN}','{"a":1,"a":2}','{"__user__":{}}','{"x":{"__metadata__":{}}}','x'*65537):
            with self.subTest(value=value[:30]):self.assertEqual(self.call(value)['status'],'rejected')
    def test_deep_json(self):self.assertEqual(self.call('{"x":'+ '['*25+'0'+']'*25+'}')['status'],'rejected')
    def test_unconfirmed_is_never_success(self):
        with patch.object(tool,'_context',return_value=('webui-qwen',types.SimpleNamespace(call=lambda *_: {'ok':True}))):
            self.assertEqual(self.call()['status'],'inspection_required')
    def test_wrong_response_hash(self):
        with patch.object(tool,'_context',return_value=('webui-qwen',types.SimpleNamespace(call=lambda *_: {'ok':True,'caller':'webui-qwen','input_sha256':'0'*64,'result':{}}))):
            self.assertEqual(self.call()['status'],'inspection_required')
    def test_reserved_parameters_not_model_schema(self):
        ns={'inspect':inspect,'get_type_hints':typing.get_type_hints,'get_args':typing.get_args,'partial':functools.partial,'update_wrapper':functools.update_wrapper,'Callable':typing.Callable,'Awaitable':typing.Awaitable}
        functions(INSTALLED/'utils/tools.py',{'get_async_tool_function_and_apply_extra_params'},ns)
        wrapped=asyncio.run(ns['get_async_tool_function_and_apply_extra_params'](tool.Tools().shared_coordination,{'__user__':self.user,'__model__':self.model,'__metadata__':self.meta}))
        self.assertEqual(list(inspect.signature(wrapped).parameters),['request_json'])
        self.assertEqual(asyncio.run(wrapped(request_json='{"action":"catalog"}'))['caller'],'webui-qwen')
    def test_installed_middleware_filters_model_identity_arguments(self):
        ns={'inspect':inspect,'get_type_hints':typing.get_type_hints,'get_args':typing.get_args,'partial':functools.partial,'update_wrapper':functools.update_wrapper,'Callable':typing.Callable,'Awaitable':typing.Awaitable}
        functions(INSTALLED/'utils/tools.py',{'get_async_tool_function_and_apply_extra_params','get_updated_tool_function'},ns)
        wrapped=asyncio.run(ns['get_async_tool_function_and_apply_extra_params'](tool.Tools().shared_coordination,{'__user__':self.user,'__model__':self.model,'__metadata__':self.meta}))
        async def no_approval(*_):return False
        ns.update(time=time,re=__import__('re'),Any=typing.Any,JSONCodec=json,prepare_tool_call=lambda *_args,**_kwargs:None,requires_tool_approval=no_approval)
        functions(INSTALLED/'utils/middleware.py',{'execute_tool_call','_is_tool_result_error'},ns)
        t={'callable':wrapped,'type':'local','spec':{'parameters':{'properties':{'request_json':{'type':'string'}}}}}
        args={'request_json':'{"action":"catalog"}','__user__':{'id':'bad'},'__metadata__':{'model_id':'external'}}
        out=asyncio.run(ns['execute_tool_call']({}, {'tools':{'shared_coordination':t}}, None, {'name':'shared_coordination','arguments':json.dumps(args)}))
        self.assertEqual(out[1]['caller'],'webui-qwen');self.assertEqual(set(out[0]),{'request_json'})


def fixture():
    helper={'id':'ai-training-helper-local','user_id':'fixture-owner','base_model_id':'qwen3-4b-instruct-2507','name':'Helper','meta':{'toolIds':['existing'],'description':'keep'},'params':{'temperature':0.3},'access_grants':[],'is_active':True}
    return {'owner_id':'fixture-owner','models':[helper],'choices':{'data':[{'id':'qwen3-4b-instruct-2507','name':'Qwen'},{'id':'ai-training-helper-local','name':'Helper'}]},'tools':{'existing':{'id':'existing','content':'preserve'}},'task_config':{'TASK_MODEL':None}}


class InstallerTests(unittest.TestCase):
    def test_preserves_helper_and_creates_only_missing_qwen(self):
        before=fixture();saved=copy.deepcopy(before);p=installer.plan_models(before)
        self.assertEqual(before,saved);self.assertEqual([x['action']for x in p],['create','update'])
        self.assertEqual(p[0]['body']['base_model_id'],None)
        self.assertEqual(p[1]['body']['meta']['toolIds'],['existing',installer.TOOL])
        self.assertEqual(p[1]['body']['params'],saved['models'][0]['params'])
    def test_wrong_profile_owner(self):
        b=fixture();b['models'][0]['user_id']='other'
        with self.assertRaises(ValueError):installer.plan_models(b)
    def test_disabled_profile_preserved(self):
        b=fixture();b['models'][0]['is_active']=False
        with self.assertRaises(ValueError):installer.plan_models(b)
    def test_unknown_missing_profile_refused(self):
        b=fixture();b['models']=[]
        with self.assertRaises(ValueError):installer.plan_models(b)
    def test_existing_binding_not_repeated(self):
        b=fixture();b['models'][0]['meta']['toolIds'].append(installer.TOOL)
        with self.assertRaises(ValueError):installer.plan_models(b)
    def test_readback_rejects_unrelated_setting_change(self):
        p=installer.plan_models(fixture())[1];a=copy.deepcopy(p['body']);a['params']['temperature']=0.9
        with self.assertRaises(ValueError):installer.verify_model(a,p)
    def test_readback_accepts_only_toolids_delta(self):
        p=installer.plan_models(fixture())[1];installer.verify_model(copy.deepcopy(p['body']),p)
    def test_readback_preserves_absent_toolids(self):
        before=fixture();before['models'][0]['meta'].pop('toolIds')
        p=installer.plan_models(before)[1];installer.verify_model(copy.deepcopy(p['body']),p)
        self.assertNotIn('toolIds',p['before']['meta'])
    def test_installed_model_update_uses_body_id_not_query(self):
        source=(INSTALLED/'routers/models.py').read_text(encoding='utf8');tree=ast.parse(source)
        method=next(x for x in tree.body if isinstance(x,ast.AsyncFunctionDef) and x.name=='update_model_by_id')
        self.assertEqual([x.arg for x in method.args.args],['request','form_data','user','db'])
        self.assertIn("router.post('/model/update'",ast.get_source_segment(source,method.decorator_list[0]))
        self.assertIn('form_data.id',ast.get_source_segment(source,method))
    def test_previous_intent_blocks_post_replay(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'journal.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'never retry'):installer.apply(api=object(),state=p)
    def test_previous_rollback_blocks_replay(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'rollback-journal.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'without retry'):installer.rollback(api=object(),state=p)


class FakeApi:
    def __init__(self):self.data=fixture();self.mutations=[];self.fail_after_write=False
    def call(self,path,body=None,method=None):
        if body is not None or method=='DELETE':
            self.mutations.append((path,copy.deepcopy(body),method))
            if path=='/api/v1/tools/create':
                self.data['tools'][installer.TOOL]={**copy.deepcopy(body),'is_active':True,'user_id':'fixture-owner'}
                answer=self.data['tools'][installer.TOOL]
            elif path in ('/api/v1/models/create','/api/v1/models/model/update'):
                new={**copy.deepcopy(body),'user_id':'fixture-owner'}
                self.data['models']=[x for x in self.data['models'] if x['id']!=body['id']]+[new];answer=new
            elif path=='/api/v1/models/model/delete':
                self.data['models']=[x for x in self.data['models'] if x['id']!=body['id']];answer=True
            elif path=='/api/v1/tools/id/'+installer.TOOL+'/delete':
                self.data['tools'].pop(installer.TOOL);answer=True
            else:raise AssertionError(path)
            if self.fail_after_write:raise TimeoutError('Simulated acknowledgement lost after server write')
            return copy.deepcopy(answer)
        if path=='/api/v1/auths/':return {'id':'fixture-owner','role':'admin'}
        if path=='/api/v1/tools/':return [{'id':x}for x in self.data['tools']]
        if path.startswith('/api/v1/tools/id/'):return copy.deepcopy(self.data['tools'][path.rsplit('/',1)[1]])
        if path=='/api/v1/models/all':return copy.deepcopy(self.data['models'])
        if path.startswith('/api/v1/models/model?id='):return copy.deepcopy(next(x for x in self.data['models'] if x['id']==path.split('=',1)[1]))
        if path=='/api/models':return copy.deepcopy(self.data['choices'])
        if path=='/api/v1/tasks/config':return copy.deepcopy(self.data['task_config'])
        raise AssertionError(path)


class InstallationFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name);src=root/'source';src.mkdir();self.state=root/'state'
        (src/'shared_coordination_tool.py').write_bytes((HERE/'shared_coordination_tool.py').read_bytes())
        (root/'coordination_client.py').write_text('# isolated client fixture\n',encoding='utf8')
        (src/'install_webui.py').write_bytes((HERE/'install_webui.py').read_bytes())
        p=patch.object(installer,'HERE',src);p.start();self.addCleanup(p.stop)
        self.save_current_tests()
        self.api=FakeApi();self.before=copy.deepcopy(self.api.data)
    def save_current_tests(self):
        (installer.HERE/'test-results.json').write_text(json.dumps({'passed':True,'errors':0,'failures':0,'source_sha256':installer.source_hashes()}),encoding='utf8')
    def test_prepare_no_mutations(self):
        r=installer.prepare(self.api,self.state)
        self.assertEqual(r['post_calls'],0);self.assertEqual(self.api.mutations,[]);self.assertFalse((self.state/'owner-binding.json').exists())
    def test_apply_preserves_old_tools_and_returns_full_readback(self):
        installer.prepare(self.api,self.state);r=installer.apply(self.api,self.state)
        self.assertEqual(r['post_calls'],3);self.assertEqual(self.api.data['tools']['existing'],self.before['tools']['existing'])
        self.assertEqual(installer.inspect(self.api,self.state)['status'],'installed_readback_matches')
    def test_lost_acknowledgement_never_reposted(self):
        installer.prepare(self.api,self.state);self.api.fail_after_write=True
        with self.assertRaises(TimeoutError):installer.apply(self.api,self.state)
        self.assertIn(installer.TOOL,self.api.data['tools']);self.assertEqual(len(self.api.mutations),1)
        with self.assertRaisesRegex(ValueError,'never retry'):installer.apply(self.api,self.state)
        self.assertEqual(len(self.api.mutations),1);self.assertEqual(installer.read(self.state/'journal.json')['status'],'inspection_required')
    def test_live_drift_blocks_before_first_mutation(self):
        installer.prepare(self.api,self.state);self.api.data['models'][0]['params']['temperature']=0.99
        with self.assertRaisesRegex(ValueError,'drift'):installer.apply(self.api,self.state)
        self.assertEqual(self.api.mutations,[])
    def test_source_drift_blocks_before_first_mutation(self):
        installer.prepare(self.api,self.state);(installer.HERE/'shared_coordination_tool.py').write_text('changed',encoding='utf8')
        with self.assertRaisesRegex(ValueError,'current source|source changed'):installer.apply(self.api,self.state)
        self.assertEqual(self.api.mutations,[])
    def test_rollback_restores_original_objects(self):
        installer.prepare(self.api,self.state);installer.apply(self.api,self.state);r=installer.rollback(self.api,self.state)
        self.assertEqual(r['status'],'rolled_back');self.assertEqual(self.api.data,self.before)
    def test_rollback_refuses_concurrent_profile_change(self):
        installer.prepare(self.api,self.state);installer.apply(self.api,self.state)
        self.api.data['models'][0]['name']='Owner changed name';count=len(self.api.mutations)
        with self.assertRaisesRegex(ValueError,'configuration changed'):installer.rollback(self.api,self.state)
        self.assertEqual(len(self.api.mutations),count)
    def test_uncertain_rollback_never_reposted(self):
        installer.prepare(self.api,self.state);installer.apply(self.api,self.state);self.api.fail_after_write=True
        with self.assertRaises(TimeoutError):installer.rollback(self.api,self.state)
        count=len(self.api.mutations)
        with self.assertRaisesRegex(ValueError,'without retry'):installer.rollback(self.api,self.state)
        self.assertEqual(len(self.api.mutations),count)
    def test_refresh_retains_original_plan_and_changes_only_reviewed_pins(self):
        installer.prepare(self.api,self.state);old=installer.read(self.state/'plan.json')
        (installer.HERE.parent/'coordination_client.py').write_text('# reviewed client revision\n',encoding='utf8')
        self.save_current_tests();r=installer.refresh(self.api,self.state)
        self.assertEqual(r['api_mutations'],0);self.assertEqual(self.api.mutations,[])
        self.assertEqual(installer.read(self.state/'plan-history-0001.json'),old)
        new=installer.read(self.state/'plan.json');self.assertNotEqual(new['client_sha256'],old['client_sha256'])
        self.assertEqual(new['models'],old['models']);self.assertEqual(new['before_sha256'],old['before_sha256'])
    def test_refresh_refuses_live_baseline_drift(self):
        installer.prepare(self.api,self.state);self.api.data['models'][0]['name']='changed'
        with self.assertRaisesRegex(ValueError,'configuration changed'):installer.refresh(self.api,self.state)
        self.assertEqual(list(self.state.glob('plan-history-*')),[]);self.assertEqual(self.api.mutations,[])
    def test_refresh_refuses_uncertain_live_intent(self):
        installer.prepare(self.api,self.state);(self.state/'journal.json').write_text('{}')
        with self.assertRaisesRegex(ValueError,'Live-write intent'):installer.refresh(self.api,self.state)
        self.assertEqual(self.api.mutations,[])
    def test_refresh_requires_current_source_tests(self):
        installer.prepare(self.api,self.state)
        (installer.HERE.parent/'coordination_client.py').write_text('# untested revision\n',encoding='utf8')
        with self.assertRaisesRegex(ValueError,'current-source isolated tests'):installer.refresh(self.api,self.state)
        self.assertEqual(self.api.mutations,[])


if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromModule(__import__(__name__))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    (HERE/'test-results.json').write_text(json.dumps({'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'passed':result.wasSuccessful(),'live_api_calls':0,'model_calls':0,'source_sha256':installer.source_hashes()},indent=2)+'\n',encoding='utf8')
    raise SystemExit(not result.wasSuccessful())
