"""Verify retained normal-client tool provenance without sending inference."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import time

HERE=Path(__file__).resolve().parent
PRIVATE=Path(r'F:\ExecutionKiosk\Integrations\CoordinationConnectors\webui\normal-client-tests')
PUBLIC=Path(r'F:\logic-theorist\maintenance\normal-model-coordination-20261210\webui')
TOOL='shared_assistant_coordination_20261210'

def verify(chat,intent,source):
    assert chat['id']==intent['chat_id'], 'Saved chat identity differs'
    row=chat['chat']['history']['messages'][intent['assistant_id']]
    assert row['id']==intent['assistant_id'] and row['model']==intent['model'] and row['done']is True and not row.get('error'), 'Original normal response is incomplete or changed'
    calls=[x for x in row.get('output',[])if x.get('type')=='function_call']
    assert len(calls)==1, 'Expected exactly one actual native tool call'
    call=calls[0]
    assert call.get('name')=='shared_coordination' and call.get('tool_id')==TOOL and call.get('status')=='completed', 'Wrong or incomplete native tool'
    args=json.loads(call['arguments'])
    assert set(args)=={'request_json'}, 'Unexpected public tool arguments'
    request=json.loads(args['request_json'])
    assert request==source, 'Model changed exact source calculation'
    outputs=[x for x in row['output']if x.get('type')=='function_call_output'and x.get('call_id')==call['call_id']]
    assert len(outputs)==1 and outputs[0].get('status')=='completed', 'Matching actual tool output absent'
    parts=outputs[0]['output'];assert len(parts)==1 and parts[0]['type']=='input_text', 'Unexpected output shape'
    answer=json.loads(parts[0]['text'])
    expected=hashlib.sha256(json.dumps(request,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode('ascii')).hexdigest()
    caller='webui-qwen'if intent['model']=='qwen3-4b-instruct-2507'else'webui-helper'
    assert answer.get('ok')is True and answer.get('caller')==caller and answer.get('input_sha256')==expected, 'Caller/request acknowledgement mismatch'
    result=answer['result']
    assert result.get('action')=='submit'and result.get('accepted')is True and result.get('key')==source['key']and result.get('task_id')==source['task_id'], 'Accepted receipt differs'
    assert result.get('recipient')==source['recipient']and result.get('automatic_replay_allowed')is False, 'Recipient/replay policy differs'
    assert type(result.get('exchange_id'))is str and len(result['exchange_id'])==32, 'Durable exchange identity absent'
    return {'passed':True,'route':caller,'model':intent['model'],'chat_id':intent['chat_id'],'assistant_message_id':intent['assistant_id'],
            'tool_id':TOOL,'native_call_id':call['call_id'],'request_sha256':expected,'key':source['key'],'task_id':source['task_id'],
            'exchange_id':result['exchange_id'],'recipient':result['recipient'],'accepted':True,'observed_submission_state':result['state'],
            'calculation_result_observed_in_this_submission_reply':result['result_observed'],'inference_requests':1,
            'actual_native_model_tool_call':True,'model_supplied_request_matches_exact_source':True,
            'paid_provider_requests':0,'automatic_replay_allowed':False,'scope':'Actual model-generated native tool intake; downstream calculation and physical outcomes require separate receipts.'}

def run(route):
    folder=PRIVATE/route;intent=json.loads((folder/'completion-intent.json').read_text(encoding='utf8'));source=json.loads((folder/'source.json').read_text(encoding='utf8'))
    saved=max(folder.glob('chat-*.json'),key=lambda p:p.stat().st_mtime)
    raw=saved.read_bytes();result=verify(json.loads(raw),intent,source)
    result['saved_chat_sha256']=hashlib.sha256(raw).hexdigest()
    PUBLIC.mkdir(parents=True,exist_ok=True)
    out=PUBLIC/(route+'-verified-native-call-'+str(time.time_ns())+'.json')
    with out.open('x',encoding='utf8')as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('route',choices=('webui-qwen','webui-helper'));run(p.parse_args().route)
