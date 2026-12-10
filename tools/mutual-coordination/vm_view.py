"""On-demand resource overview for the installed mutual coordination desk.

No queue admission or policy changes. The fixed Ubuntu telemetry probe only
runs after its running-distribution check; it is not a VM start control.
"""
import hashlib
from pathlib import Path
import types

ROOT = Path(r'F:\logic-theorist\execution-kiosk-agents\vm-coordination-20261210')
PINS = {
    'vm_resources': 'ed7462aede95280d2db7b3eadd90289bdb6f8738e9bb0d5b709f0bdedc8b6931',
    'guest_observation': '15bedadf76d1b6f339d08a52e5aeddac8587761c8ee00ba1325f4fe66c322908',
}


def _load(name):
    path = ROOT / (name + '.py')
    if not path.is_file() or any(p.is_symlink() or getattr(p.stat(), 'st_file_attributes', 0) & 0x400 for p in (path, *path.parents)):
        raise ValueError('Installed resource-view module is unavailable or redirected')
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != PINS[name]:
        raise ValueError('Resource-view module changed; review required')
    module = types.ModuleType('_mutual_view_' + name)
    module.__file__ = str(path)
    exec(compile(source, str(path), 'exec'), module.__dict__)
    if path.read_bytes() != source:
        raise ValueError('Resource-view module changed during loading')
    return module


def read_vm_resources(*, compact=False, observer=None, reporter=None):
    observation = (observer or _load('guest_observation').observe)()
    value = (reporter or _load('vm_resources').report)(guest_sample=observation.get('snapshot'))
    value['guest_observation'] = observation
    value['coordination'] = {
        'standing_permission': 'Existing mutual board local policy; unchanged.',
        'normal_dispatch_resource_checks': 'Existing resource_policy admission and actual guest/model checks; unchanged.',
        'normal_model_board_tools_installed': False,
        'sources_changed': False,
        'queue_mutations': False,
        'vm_reconfigured': False,
        'model_weights_changed': False,
        'paid_provider_requests_sent': False,
    }
    return summarize(value) if compact else value


def summarize(value):
    def row(item):
        plan = item.get('combined_allowance') or item.get('plan') or {}
        generation = item.get('generative_token_fields_apply') is True
        return {
            'preview_status': item.get('status'),
            'execution_stage': item.get('execution_stage'),
            'ram_allowance_mib': plan.get('memory_budget_mib'),
            'cpu_threads': plan.get('cpu_threads'),
            'context_tokens': plan.get('context_tokens') if generation else 'not a generative model setting',
            'output_tokens': plan.get('max_new_tokens') if generation else 'not a generative model setting',
            'training_steps': plan.get('training_steps'),
            'training_rows': plan.get('training_rows'),
            'training_sequence_tokens': plan.get('training_sequence_tokens') if generation else 'not a language-model training sequence',
            'training_gpu_readiness': 'not established by this RAM preview',
        }
    return {
        'status': value['status'],
        'purpose': 'Read-only overview. This does not allocate memory, start training, or enable missing assistant connections.',
        'ram': value.get('ram'),
        'guest_observation': value.get('guest_observation'),
        'supported_selection_count': len(value['routes']),
        'inference': {k: row(v) for k, v in value['inference'].items()},
        'training': {k: row(v) for k, v in value['training'].items()},
        'calculator': row(value['calculator']) if value.get('calculator') else None,
        'coordination': value['coordination'],
        'limitations': value['limitations'],
    }
