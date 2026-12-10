"""Additive Viewer policy/receipt checks. No live gateway, model, queue or account."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(r'F:\logic-theorist\execution-kiosk-agents')
HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('coordination_staged_transport', HERE / 'viewer/transport.py')
t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)
t.ROOT = ROOT


def config(coordination=False, revision='adaptive-science-v7'):
    result = {'gateway': {'mode':'local','bind':'loopback','port':18819},
        'plugins': {'entries': {'execution-kiosk-agents': {'enabled':True,'config':{'schemaRevision':revision}}}},
        'agents': {'defaults':{'model':{'primary':'localstudy/qwen3-4b-instruct-2507','fallbacks':[]}}},
        'models': {'providers':{'localstudy':{'baseUrl':'http://127.0.0.1:1235/v1'}}},
        'tools': {'profile':'minimal','alsoAllow':sorted(t.TOOL_POLICIES[revision]),'deny':['group:openclaw'],'elevated':{'enabled':False}}}
    if coordination:
        result['plugins']['entries'][t.COORDINATION_PLUGIN] = {'enabled':True,'config':{'schemaRevision':'mutual-coordination-v1'}}
        result['plugins']['load'] = {'paths':['/opt/execution-kiosk-agents/plugin',t.COORDINATION_PATH]}
        result['plugins']['allow'] = ['execution-kiosk-agents',t.COORDINATION_PLUGIN]
        result['tools']['alsoAllow'].append(t.COORDINATION_TOOL)
    return result


COMMAND = '{"action":"inspect","key":"known-key"}'


def envelope():
    return {'ok':True,'caller':'openclaw','input_sha256':hashlib.sha256((COMMAND+'\n').encode()).hexdigest(),
        'result':{'schema':'mutual-coordination.connector-result/v1','action':'inspect','key':'known-key',
            'task_id':'TASK-001','exchange_id':'a'*32,'state':'result_observed',
            'accepted':True,'result_observed':True,'automatic_replay_allowed':False}}


def events(payload=None):
    provider={'provider':'localstudy','model':'qwen3-4b-instruct-2507'}
    return [
        {'type':'message','message':{'role':'user','content':[{'type':'text','text':'Read saved receipt'}]}},
        {'type':'message','message':{'role':'assistant',**provider,'stopReason':'toolUse',
            'content':[{'type':'toolCall','id':'actual-call-id','name':t.COORDINATION_TOOL,'arguments':{'command_json':COMMAND}}]}},
        {'type':'message','message':{'role':'toolResult','toolName':t.COORDINATION_TOOL,'toolCallId':'actual-call-id',
            'content':[{'type':'text','text':json.dumps(envelope() if payload is None else payload)}]}},
        {'type':'message','message':{'role':'assistant',**provider,'stopReason':'stop','content':[{'type':'text','text':'Ordinary model explanation.'}]}},
    ]


def parse(rows):
    return t.parse_transcript(b''.join(json.dumps(row).encode()+b'\n' for row in rows))


class PolicyTests(unittest.TestCase):
    def test_old_configs_and_separate_exact_plugin_pass(self):
        self.assertEqual(len(t.SCIENCE_TOOLS),19)
        for value in (config(revision='training-helper-tools-v6'),config(),config(True)):
            self.assertEqual(t.validate_configuration(value)['model'],'qwen3-4b-instruct-2507')

    def test_new_tool_without_plugin_is_refused(self):
        value=config();value['tools']['alsoAllow'].append(t.COORDINATION_TOOL)
        with self.assertRaises(t.TransportError):t.validate_configuration(value)

    def test_installed_disabled_openai_entry_is_preserved_not_enabled(self):
        value=config(True);value['plugins']['entries']['openai']={'enabled':False}
        self.assertEqual(t.validate_configuration(value)['model'],'qwen3-4b-instruct-2507')
        for entry in ({'enabled':True},{'enabled':0},{'enabled':False,'config':{}},None):
            value['plugins']['entries']['openai']=entry
            with self.subTest(entry=entry),self.assertRaises(t.TransportError):t.validate_configuration(value)

    def test_coordination_requires_exact_plugin_allowlist(self):
        value=config(True)
        value['plugins']['allow'].reverse()
        self.assertEqual(t.validate_configuration(value)['model'],'qwen3-4b-instruct-2507')
        for allow in (None,[],['execution-kiosk-agents'],[t.COORDINATION_PLUGIN],
                      ['execution-kiosk-agents','execution-kiosk-agents'],
                      ['execution-kiosk-agents',t.COORDINATION_PLUGIN,'openai'],
                      ['execution-kiosk-agents',t.COORDINATION_PLUGIN,'unreviewed'],
                      ['execution-kiosk-agents',{}],{'execution-kiosk-agents':True}):
            value=config(True);value['plugins']['allow']=allow
            with self.subTest(allow=allow),self.assertRaises(t.TransportError):t.validate_configuration(value)
        value=config(True);del value['plugins']['allow']
        with self.assertRaises(t.TransportError):t.validate_configuration(value)

    def test_changed_plugin_paths_controls_or_other_tools_refused(self):
        variants=[]
        value=config(True);value['plugins']['entries'][t.COORDINATION_PLUGIN]['config']['caller']='omega';variants.append(value)
        value=config(True);value['plugins']['entries'][t.COORDINATION_PLUGIN]['enabled']=False;variants.append(value)
        value=config(True);value['plugins']['load']['paths'][-1]='/unreviewed/plugin';variants.append(value)
        value=config(True);value['plugins']['entries']['other']={'enabled':True};variants.append(value)
        value=config(True);value['tools']['alsoAllow'].append('exec');variants.append(value)
        value=config(True);value['tools']['elevated']['enabled']=True;variants.append(value)
        value=config(True);value['models']['providers']['cloud']={};variants.append(value)
        value=config(True,revision='training-helper-tools-v6');variants.append(value)
        for value in variants:
            with self.subTest(value=value), self.assertRaises(t.TransportError):t.validate_configuration(value)

    def test_actual_bound_tool_receipt_displayed_without_mathematical_claim(self):
        result=parse(events())
        self.assertEqual(result['tool_calls'],1)
        receipt=result['coordination_receipts'][0]
        self.assertEqual(receipt['coordination_exchange_id'],'a'*32)
        self.assertTrue(receipt['reported_result_observed'])
        self.assertFalse(receipt['mathematical_result_independently_checked_here'])
        self.assertIn('queued intake is not completion',result['text'])

    def test_mismatched_key_caller_hash_action_and_schema_not_evidence(self):
        variants=[]
        value=envelope();value['caller']='omega';variants.append(value)
        value=envelope();value['input_sha256']='0'*64;variants.append(value)
        for key,new in [('key','other'),('action','submit'),('schema','other'),('exchange_id','../private'),('automatic_replay_allowed',True),('accepted',1)]:
            value=envelope();value['result'][key]=new;variants.append(value)
        for value in variants:
            with self.subTest(value=value):self.assertEqual(parse(events(value))['coordination_receipts'],[])

    def test_unmatched_and_duplicate_tool_call_id_refused(self):
        rows=events();rows[2]['message']['toolCallId']='other';self.assertEqual(parse(rows)['coordination_receipts'],[])
        rows=events();rows.insert(2,copy.deepcopy(rows[1]))
        with self.assertRaises(t.TransportError):parse(rows)

    def test_bound_duplicate_may_return_original_canonical_key(self):
        value=envelope();value['result'].update(key='original-key',duplicate=True)
        result=parse(events(value))['coordination_receipts'][0]
        self.assertEqual(result['coordination_request_key'],'known-key')
        self.assertEqual(result['coordination_key'],'original-key')
        self.assertTrue(result['duplicate'])
        value['result']['duplicate']=1
        self.assertEqual(parse(events(value))['coordination_receipts'],[])
        value['result'].update(duplicate=True,key='../invalid key')
        self.assertEqual(parse(events(value))['coordination_receipts'],[])

    def test_model_prose_is_not_receipt(self):
        rows=events();rows=[rows[0],rows[-1]]
        rows[-1]['message']['content'][0]['text']=json.dumps(envelope())
        self.assertEqual(parse(rows)['coordination_receipts'],[])


if __name__=='__main__':unittest.main()
