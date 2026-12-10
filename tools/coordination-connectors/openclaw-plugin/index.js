// Additive plugin: all existing Execution Kiosk tools remain unchanged.
import {execFile as nativeExecFile} from 'node:child_process';
import {createHash} from 'node:crypto';

export const ID = 'mutual-assistant-coordination';
export const REVISION = 'mutual-coordination-v1';
export const PYTHON = '/mnt/c/Python314/python.exe';
export const CLI = 'F:\\logic-theorist\\execution-kiosk-agents\\coordination-connectors-20261210\\coordination_cli.py';
const MAX_INPUT = 65536, MAX_REPLY = 262144;
const RECIPIENTS = new Set(['viewer-openclaw','viewer-omega','webui-qwen','webui-helper']);
const ENGINES = new Set(['math_first','local_ai','symbolic_math','brain_learning','gemma_local','gemma_abliterated']);
const PROFILES = new Set(['default','male','female']);
const ownObject = x => x !== null && typeof x === 'object' && !Array.isArray(x) && Object.getPrototypeOf(x) === Object.prototype;
const exact = (x, keys) => ownObject(x) && Object.keys(x).length === keys.length && keys.every(k => Object.hasOwn(x,k));
const sha = text => createHash('sha256').update(text,'utf8').digest('hex');

function strictJson(text) {
  let at=0;
  const ws=()=>{while(at<text.length && /[ \t\r\n]/u.test(text[at]))at++;};
  const string=()=>{const start=at++;while(at<text.length){const c=text[at++];if(c==='"')return JSON.parse(text.slice(start,at));if(c==='\\')at++;}throw Error('Unterminated string');};
  function value(depth=0){
    if(depth>16)throw Error('JSON nesting exceeds bound');ws();const c=text[at];
    if(c==='"')return string();
    if(c==='{'||c==='['){
      const object=c==='{', result=object?{}:[], seen=new Set();at++;ws();
      if(text[at]===(object?'}':']')){at++;return result;}
      while(at<text.length){
        if(object){ws();if(text[at]!=='"')throw Error('Object key required');const key=string();
          if(seen.has(key)||['__proto__','constructor','prototype'].includes(key))throw Error('Duplicate or forbidden JSON key');
          seen.add(key);ws();if(text[at++]!==':')throw Error('Colon required');result[key]=value(depth+1);
        }else result.push(value(depth+1));
        ws();const end=text[at++];if(end===(object?'}':']'))return result;if(end!==',')throw Error('Separator required');
      }throw Error('Unterminated JSON collection');
    }
    const match=/^(?:true|false|null|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)/u.exec(text.slice(at));
    if(!match)throw Error('Invalid JSON value');at+=match[0].length;const result=JSON.parse(match[0]);
    if(typeof result==='number' && !Number.isFinite(result))throw Error('Finite JSON required');return result;
  }
  const result=value();ws();if(at!==text.length)throw Error('Trailing JSON data');return result;
}

export function prepare(payload) {
  if(!exact(payload,['command_json']) || typeof payload.command_json!=='string'
      || !payload.command_json.trim() || Buffer.byteLength(payload.command_json,'utf8')>=MAX_INPUT
      || Buffer.from(payload.command_json,'utf8').toString('utf8')!==payload.command_json)throw Error('One complete bounded command_json string required');
  const request=strictJson(payload.command_json), action=request?.action;
  if(!ownObject(request))throw Error('Closed command object required');
  if(['catalog','status','resources'].includes(action)){
    if(!exact(request,['action']))throw Error('Read command accepts action only');
  }else if(action==='inspect'){
    if(!exact(request,['action','key']) || typeof request.key!=='string' || !request.key || request.key.length>128)throw Error('Inspect requires the saved caller key only');
  }else if(action==='submit'){
    const kind=request.kind??'calculator';
    const mandatory=['action','key','task_id','recipient',kind==='calculator'?'calculation':'prompt'];
    const allowed=new Set([...mandatory,'kind','engine','profile','parent_id']);
    if(!['calculator','planning','research'].includes(kind) || mandatory.some(k=>!Object.hasOwn(request,k))
        || Object.keys(request).some(k=>!allowed.has(k)) || !RECIPIENTS.has(request.recipient))throw Error('Use one supported closed local task');
    for(const key of ['key','task_id'])if(typeof request[key]!=='string'||!request[key]||request[key].length>128)throw Error('Stable bounded key and task_id required');
    if(Object.hasOwn(request,'engine')&&!ENGINES.has(request.engine)||Object.hasOwn(request,'profile')&&!PROFILES.has(request.profile))throw Error('Use an existing engine and memory profile');
    if(Object.hasOwn(request,'parent_id')&&(typeof request.parent_id!=='string'||!/^[a-f0-9]{32}$/u.test(request.parent_id)))throw Error('Use the actual parent receipt ID');
    if(kind==='calculator'&&!ownObject(request.calculation)||kind!=='calculator'&&(typeof request.prompt!=='string'||!request.prompt.trim()))throw Error('Complete typed calculation or advisory prompt required');
  }else throw Error('Only catalog, status, resources, submit or inspect are supported');
  const input=payload.command_json+'\n';return {request,input,input_sha256:sha(input)};
}

export const TOOL = Object.freeze({name:'execution_kiosk_coordination',
  description:'Read catalog/status/resources, submit one bounded local collaborative calculation or advisory task, or inspect its saved result. Sender is fixed as OpenClaw, never supplied in JSON. Read catalog first. Keep the same key after an uncertain receipt; never invent a new key or replay. Submission is queued, not completed or verified. Existing Pause, resource and unknown-work gates apply. No external services, arbitrary execution, training or owner-control changes.',
  inputSchema:{type:'object',additionalProperties:false,required:['command_json'],properties:{command_json:{type:'string',minLength:2,maxLength:65535,description:'Closed JSON action catalog/status/resources; inspect adds saved key; submit uses key,task_id,recipient,calculation (or kind planning/research and prompt), optional engine/profile/parent_id. Recipient is viewer-openclaw/viewer-omega/webui-qwen/webui-helper. Read catalog for exact schema.'}}}});
const failure = () => ({isError:true,content:[{type:'text',text:'Coordination receipt could not be confirmed. Keep the same saved key and inspect; no automatic resend or execution claim was made.'}]});

export function createPlugin({execFile=nativeExecFile}={}) {
  let queue=Promise.resolve();
  return {id:ID,name:'Mutual Assistant Coordination',register(api){
    if(!exact(api.pluginConfig,['schemaRevision'])||api.pluginConfig.schemaRevision!==REVISION)throw Error('Exact owner-installed coordination configuration required');
    api.registerTool({name:TOOL.name,description:TOOL.description,parameters:TOOL.inputSchema,
      async execute(_id,payload){
        let prepared;try{prepared=prepare(payload);}catch{return failure();}
        const work=()=>new Promise(resolve=>{
          let settled=false;const finish=value=>{if(!settled){settled=true;resolve(value);}};
          try{
            const child=execFile(PYTHON,[CLI,'--caller','openclaw'],{shell:false,windowsHide:true,timeout:30000,maxBuffer:MAX_REPLY,encoding:'utf8'},(error,stdout)=>{
              try{
                if(error || typeof stdout!=='string' || Buffer.byteLength(stdout,'utf8')>MAX_REPLY)throw Error('Unconfirmed bridge');
                const envelope=strictJson(stdout);
                if(!exact(envelope,['ok','caller','input_sha256','result']) || envelope.ok!==true
                    || envelope.caller!=='openclaw' || envelope.input_sha256!==prepared.input_sha256 || !ownObject(envelope.result))throw Error('Mismatched reply');
                finish({isError:false,content:[{type:'text',text:stdout}],details:envelope});
              }catch{finish(failure());}
            });
            child.stdin.on('error',()=>finish(failure()));child.stdin.end(prepared.input);
          }catch{finish(failure());}
        });
        const pending=queue.then(work,work);queue=pending.then(()=>{},()=>{});return pending;
      }},{optional:true});
  }};
}
export default createPlugin();
