"""Prepare additive SDK functions without changing the installed companions."""
from pathlib import Path
ROOT = Path(r'F:\logic-theorist\execution-kiosk-agents')
HERE = Path(__file__).resolve().parent
TARGET = HERE/'omega'
SDK_ADDITION = '''

def coordinate(command):
    """Submit/inspect bounded local delegation with the fixed omega identity.

    The installed shared connector retains stable keys and existing controls.
    A receipt is not proof of completion. Never resend an uncertain call.
    """
    path = (Path(r'F:\\logic-theorist\\execution-kiosk-agents\\coordination-connectors-20261210\\coordination_client.py')
            if os.name == 'nt' else Path('/mnt/f/logic-theorist/execution-kiosk-agents/coordination-connectors-20261210/coordination_client.py'))
    if path.is_symlink(): raise KioskError('Fixed coordination client must not be redirected')
    spec = importlib.util.spec_from_file_location('_omega_coordination_client', path)
    if spec is None or spec.loader is None: raise KioskError('Coordination client unavailable')
    client = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(client)
    return client.call('omega', command)
'''
LOCAL_ADDITION = '''

def coordinate(command):
    """Normal Omega companion entry to bounded reciprocal local tasks."""
    from omega_execution_kiosk import coordinate as delegate
    return delegate(command)
'''

def main():
    TARGET.mkdir(exist_ok=True)
    for name, addition in [('omega_execution_kiosk.py', SDK_ADDITION), ('omega_local_ai.py', LOCAL_ADDITION)]:
        before = (ROOT/'omega'/name).read_text(encoding='utf-8')
        if '\ndef coordinate(' in before: raise ValueError('Existing integration needs review')
        # Functions must be present before a possible __main__ CLI block.
        marker = '\nif __name__ == "__main__":'
        if marker not in before: marker = "\nif __name__ == '__main__':"
        after = before.replace(marker, addition+marker) if marker in before else before+addition
        compile(after, name, 'exec')
        (TARGET/name).write_text(after, encoding='utf-8', newline='\n')
    print('Prepared two additive Omega SDK candidates; installed copies unchanged.')

if __name__=='__main__': main()
