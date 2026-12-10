"""Read-only shared Viewer resource previews, not allocation or execution rights.

Uses the existing policy and exact installed model capability rules. Imports,
catalogs and previews do not boot a VM, infer, train, resize or change a setting.
Qwen capability discovery may read the existing fixed loopback metadata endpoint.
"""
from __future__ import annotations

import builtins
import hashlib
import json
import math
from pathlib import Path
import time
import types

ROOT = Path(r'F:\logic-theorist\execution-kiosk-agents')
PINS = {
    'resource_policy': ('resource_policy.py', '153816fc3f8d7262613fc840978fbb2ab42e68f602fa29e435473a4c37d6a117'),
    'model_capabilities': ('model_capabilities.py', '8944e02c1140c7578371f4991323d305a52f06755fbe2072147c45e1ddd58010'),
    'capacity_math': ('capacity_math.py', '00655c700184533f532fb6d6064daa0a32a6f27c9859e912cc95dd5bf749e119'),
    'bridge': ('bridge.py', '62f11c546db0074991cf297b2cf3cb1e9e26fe653b3b8a6c8bf2a20f617ebce4'),
    'adapters': ('project-alpha-omega/adapters.py', '10e32f6264a40f8e963eb97a5b162f8e4f9a0f586cba0b1b2c637068e3872b1d'),
}
TRAINING = {'math_first':'chat_training', 'local_ai':'chat_training',
    'symbolic_math':'support_training', 'brain_learning':'brain_training',
    'gemma_local':'gemma_local', 'gemma_abliterated':'gemma_abliterated'}
EXTERNAL = ('dot-chatgpt','muse-web','muse-extension','merlin-web','merlin-extension','codex')
_CACHE = {}


def _load(name):
    relative, expected = PINS[name]
    path = ROOT / relative
    if not path.is_file() or any(p.exists() and (p.is_symlink() or getattr(p.stat(),'st_file_attributes',0) & 0x400) for p in (path,*path.parents)):
        raise ValueError('Fixed resource dependency unavailable or redirected')
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != expected:
        raise ValueError('Fixed resource dependency changed; review required')
    if name not in _CACHE:
        def fixed_import(target, globals=None, locals=None, fromlist=(), level=0):
            return _load(target) if level == 0 and target in PINS else builtins.__import__(target,globals,locals,fromlist,level)
        module = types.ModuleType('_vm_coordination_' + name)
        module.__file__ = str(path)
        module.__dict__['__builtins__'] = dict(vars(builtins),__import__=fixed_import)
        exec(compile(source,str(path),'exec'),module.__dict__)
        if path.read_bytes() != source: raise ValueError('Resource dependency changed during loading')
        _CACHE[name] = module
    return _CACHE[name]


def _json(value):
    return json.loads(json.dumps(value,ensure_ascii=False,allow_nan=False))


def _fresh(sample, now):
    age = now - sample['sampled_at']
    if not 0 <= age <= 30:
        raise ValueError('Telemetry must be fresh and not dated in the future')
    return sample


def catalog(adapters_module=None):
    adapters = adapters_module or _load('adapters')
    if tuple(adapters.ENGINES) != tuple(TRAINING) or tuple(adapters.PROFILES) != ('default','male','female'):
        raise ValueError('Installed response engine/profile catalog changed')
    if adapters.MODELS != {'webui-qwen':'qwen3-4b-instruct-2507','webui-helper':'ai-training-helper-local'}:
        raise ValueError('Installed local WebUI model catalog changed')
    result = []
    for route in ('viewer-openclaw','viewer-omega'):
        for engine in adapters.ENGINES:
            for profile in adapters.PROFILES:
                result.append({'route':route,'engine':engine,'profile':profile,'model':None,
                    'resource_policy':'shared_viewer','inference_plan_engine':engine,
                    'training_plan_engine':TRAINING[engine], 'calculator_plan_engine':'scientific_workflow',
                    'inference_stage':'host_qwen_inference' if engine in ('math_first','local_ai') else 'guest_local',
                    'guest_tool_stage':'ExecutionKiosk-Ubuntu',
                    'concrete_backend_verified_here':False,'training_started':False})
    for route,model in adapters.MODELS.items():
        result.append({'route':route,'engine':'local_ai','profile':None,'model':model,
            'resource_policy':'shared_viewer','inference_plan_engine':'local_ai',
            'training_plan_engine':'chat_training','calculator_plan_engine':'local_ai',
            'inference_stage':'host_qwen_inference','guest_tool_stage':'ExecutionKiosk-Ubuntu',
            'training_scope':'Existing shared Qwen base training only; not separate hosted-model weights.',
            'concrete_backend_verified_here':False,'training_started':False})
    return _json(result)


def report(*, resource_module=None, capability_reader=None, adapters_module=None,
           clock=None, guest_sample=None):
    """Return JSON-safe read-only previews; injected dependencies are for tests.

    An optional already-observed Linux guest snapshot can only reduce combined
    allowances. This function never launches or probes a guest. Actual dispatch
    must keep the existing fresh host, guest, model and GPU admission checks.
    """
    rp = resource_module or _load('resource_policy')
    reader = capability_reader or _load('model_capabilities').read_capability
    clock_fn = clock or time.time
    now = clock_fn()
    if type(now) not in (int,float) or not math.isfinite(now) or now < 0:
        raise ValueError('Finite current observation time required')
    routes = catalog(adapters_module)
    value = {'schema':'vm-coordination.resource-preview/v1','observed_at':now,
        'status':'deferred','policy':None,'policy_sha256':None,'host_snapshot':None,
        'guest_snapshot':None,'guest_telemetry_status':'not_observed',
        'routes':routes,'inference':{},'training':{},'calculator':None,
        'external':[{'route':r,'status':'unsupported_local_resource_control',
            'local_ceiling_applies_to_provider_model':False} for r in EXTERNAL],
        'admission_performed':False,'memory_reserved':False,'vm_started':False,
        'model_inference_started':False,'training_started':False,'settings_changed':False,
        'scope':'Preview only. A configured ceiling is not installed RAM, a reservation or execution authority.',
        'limitations':['Actual dispatch retains normal host/guest admission, Pause and unknown-work controls.',
            'Prompt/template space and exact tokenizer checks reduce the generation output allowance.',
            'Fresh guest RAM/CPU and independent GPU limits may further reduce or defer training.',
            'The model architectures and currently loaded contexts still bound tokens.',
            'Local model serving and guest tool execution are separate stages; no claim all inference runs in the VM.',
            'Shared physical hardware can still affect other programs; these previews do not prove zero interference.']}
    try:
        policy = rp.validate_settings(rp.settings())
        host = _fresh(rp.validate_snapshot(rp.snapshot()), clock_fn())
        value.update(policy=policy,policy_sha256=rp.digest(policy),host_snapshot=host)
    except (OSError,ValueError,TypeError,KeyError) as error:
        value['error']={'type':type(error).__name__,'reason':'Shared policy or fresh host telemetry unavailable; no preview admitted.'}
        return _json(value)
    guest = None
    if guest_sample is not None:
        try:
            guest = _fresh(rp.validate_snapshot(guest_sample),clock_fn())
            if guest['source'] != 'linux_proc_meminfo': raise ValueError('Explicit Linux guest observation required')
            value.update(guest_snapshot=guest,guest_telemetry_status='observed_snapshot')
        except (OSError,ValueError,TypeError,KeyError) as error:
            value['guest_telemetry_status']='unusable'
            value['guest_error']={'type':type(error).__name__,'reason':'Guest telemetry is not fresh/valid; no guest allowance established.'}
    reserve = policy['reserve_mib']
    value['ram']={'configured_ceiling_mib':policy['memory_limit_mib'],
        'measured_host_total_mib':host['total_mib'],'measured_host_available_mib':host['available_mib'],
        'owner_reserve_mib':reserve,'host_headroom_ceiling_mib':max(0,min(policy['memory_limit_mib'],host['available_mib']-reserve,host['total_mib']-reserve))//256*256,
        'guest_budget_observed':guest is not None,'configured_ceiling_adds_ram':False}
    caps = {}
    def preview(kind, engine):
        host_inference = kind=='inference' and engine in ('local_ai','math_first')
        item={'status':'deferred','kind':kind,'engine':engine,'plan':None,'guest_plan':None,
            'combined_allowance':None,'admitted':False,
            'execution_stage':'host_qwen_inference' if host_inference else 'guest_local',
            'guest_tool_stage_separate':host_inference,
            'gpu_telemetry_status':'not_observed','training_ready':False,
            'separate_gpu_check_required':engine=='chat_training',
            'generative_token_fields_apply':engine in ('math_first','local_ai','gemma_local','gemma_abliterated','chat_training')}
        try:
            cap = None
            if policy['mode']=='portable':
                family = 'qwen' if engine in ('math_first','local_ai') else engine
                key=(kind,family)
                if key not in caps: caps[key]=_json(reader(engine,kind))
                cap=dict(caps[key],engine=engine)
                _fresh(cap,clock_fn())
            plan=rp.plan(kind,engine,policy=policy,sample=host,capability=cap)
            item.update(status='host_preview',plan=plan)
            if host_inference:
                item['scope']='Host LM Studio inference preview; guest calculator/agent stages have separate admission.'
            elif guest is not None:
                guest_plan=rp.plan(kind,engine,policy=policy,sample=guest,capability=cap)
                fields=('memory_budget_mib','cpu_threads','context_tokens','max_new_tokens','training_steps','training_rows','training_sequence_tokens')
                item.update(guest_plan=guest_plan,status='host_and_guest_preview',
                    combined_allowance={k:min(plan[k],guest_plan[k]) for k in fields})
            elif guest_sample is not None:
                item['status']='guest_telemetry_unusable'
            else:
                item['status']='guest_preview_incomplete'
        except (OSError,ValueError,TypeError,KeyError) as error:
            item['status']='deferred'
            item['error']={'type':type(error).__name__,'reason':'Existing policy, telemetry, capability or model limit did not admit this preview.'}
        return item
    for engine in TRAINING:
        value['inference'][engine]=preview('inference',engine)
    for engine in dict.fromkeys((*TRAINING.values(),'neural_tracks')):
        value['training'][engine]=preview('training',engine)
    value['calculator']=preview('workflow','scientific_workflow')
    items=[*value['inference'].values(),*value['training'].values(),value['calculator']]
    complete=sum(x['status'] in ('host_preview','host_and_guest_preview') for x in items)
    value['status']='available' if complete==len(items) else 'partial' if complete else 'deferred'
    value['guest_runtime_verified']=False
    return _json(value)
