import assert from 'node:assert/strict';
import {EventEmitter} from 'node:events';
import {createHash} from 'node:crypto';
import {createPlugin,prepare,TOOL,ID,REVISION,PYTHON,CLI} from '../openclaw-plugin/index.js';

let checks=0;
function fixture(transform=x=>x,error=null){
  const tools=new Map(),calls=[];
  createPlugin({execFile(executable,args,options,callback){
    const stdin=new EventEmitter();
    stdin.end=input=>{calls.push({executable,args,options,input});
      const answer={ok:true,caller:'openclaw',input_sha256:createHash('sha256').update(input,'utf8').digest('hex'),result:{status:'queued',id:'a'.repeat(32)}};
      queueMicrotask(()=>callback(error,transform(JSON.stringify(answer))));};
    return {stdin};
  }}).register({pluginConfig:{schemaRevision:REVISION},registerTool(tool,options){
    assert.deepEqual(options,{optional:true});tools.set(tool.name,tool);
  }});
  return {tools,calls,tool:tools.get(TOOL.name)};
}
const check=(value,message)=>{assert.ok(value,message);checks++;};
const f=fixture();
check(ID==='mutual-assistant-coordination'&&f.tools.size===1,'Exactly one additive plugin tool is registered.');
check(TOOL.inputSchema.additionalProperties===false&&Object.keys(TOOL.inputSchema.properties).join()==='command_json','Closed tool input has no caller, paths or owner controls.');
for(const action of ['catalog','status','resources']){
  const input=JSON.stringify({action}),answer=await f.tool.execute('id',{command_json:input});
  check(answer.isError===false&&answer.details.caller==='openclaw','Fixed caller read acknowledgement passes.');
  assert.equal(f.calls.at(-1).input,input+'\n');checks++;
}
const first=f.calls[0];
assert.equal(first.executable,PYTHON);assert.deepEqual(first.args,[CLI,'--caller','openclaw']);checks++;
check(first.options.shell===false&&first.options.windowsHide===true&&first.options.timeout===30000&&first.options.maxBuffer===262144,'One fixed hidden bounded subprocess, no shell.');
const request={action:'submit',key:'stable-1',task_id:'known-task',recipient:'viewer-omega',calculation:{operation:'example'},engine:'gemma_local',profile:'female'};
check((await f.tool.execute('id',{command_json:JSON.stringify(request)})).isError===false,'Typed local task reaches closed Python validator.');
for(const changes of [
  {caller:'omega'},{recipient:'merlin-web'},{recipient:'muse-web'},{engine:'shell'},{profile:'admin'},
  {parent_id:'../../private'},{permissions:{all:true}},{calculation:[]},{kind:'all'},
]){
  const count=f.calls.length;
  check((await f.tool.execute('id',{command_json:JSON.stringify({...request,...changes})})).isError===true,'Invalid/external task refused.');
  assert.equal(f.calls.length,count);checks++;
}
for(const command of [
  {action:'restart'},{action:'pause'},{action:'inspect',key:'saved',id:'other-owner'},
  {action:'status',caller:'omega'},{action:'catalog',source:'private'},
]){
  const count=f.calls.length;
  check((await f.tool.execute('id',{command_json:JSON.stringify(command)})).isError===true,'Control/identity/unknown fields refused before process.');
  assert.equal(f.calls.length,count);checks++;
}
for(const input of ['{"action":"catalog","action":"submit"}','{"action":"catalog","__proto__":{}}','NaN','{','x'.repeat(65536),'"not an object"']){
  const count=f.calls.length;
  check((await f.tool.execute('id',{command_json:input})).isError===true,'Malformed/duplicate/oversized input refused.');
  assert.equal(f.calls.length,count);checks++;
}
check((await f.tool.execute('id',{command_json:'{"action":"status"}',caller:'omega'})).isError===true,'Unknown outer argument refused.');
for(const transform of [
  raw=>raw.replace('"caller":"openclaw"','"caller":"omega"'),
  raw=>{const value=JSON.parse(raw);value.input_sha256='0'.repeat(64);return JSON.stringify(value);},
  raw=>{const value=JSON.parse(raw);delete value.input_sha256;return JSON.stringify(value);},
  raw=>raw.replace('"ok":true','"ok":true,"ok":true'),
  _=>'x'.repeat(262145),_=>'not json',
]){
  const bad=fixture(transform);
  check((await bad.tool.execute('id',{command_json:'{"action":"status"}'})).isError===true,'Unbound, malformed or oversized reply never confirmed.');
  assert.equal(bad.calls.length,1);checks++;
}
const failed=fixture(x=>x,new Error('PRIVATE_TOKEN_MUST_NOT_LEAK'));
const answer=await failed.tool.execute('id',{command_json:JSON.stringify(request)});
check(answer.isError===true&&!JSON.stringify(answer).includes('PRIVATE_TOKEN'),'Failure is redacted, never retried.');
assert.equal(failed.calls.length,1);checks++;
for(const config of [{},null,{schemaRevision:REVISION,pythonPath:'anything'},{schemaRevision:'old'}]){
  assert.throws(()=>createPlugin().register({pluginConfig:config,registerTool(){throw Error('Must not register');}}));checks++;
}
const unicode='{"action":"submit","key":"stable","task_id":"task","recipient":"viewer-omega","kind":"planning","prompt":"Unicode é and decimal 1.0 are data"}';
assert.equal(prepare({command_json:unicode}).input,unicode+'\n');checks++;
console.log(JSON.stringify({passed:true,checks,scope:'Injected fixed-process plugin checks; no live gateway, model, queue or paid request.'}));
