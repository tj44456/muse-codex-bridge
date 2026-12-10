"""Typed normal Viewer entry, using the same durable model-callable connector."""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

def call(transport, mode, command, session_id, engine, learning_profile):
    if mode not in {'openclaw', 'omega'}:
        raise ValueError('Unknown existing Viewer assistant')
    if str(HERE) not in sys.path: sys.path.insert(0, str(HERE))
    import coordination_client as client
    if Path(client.__file__).resolve() != (HERE/'coordination_client.py').resolve():
        raise ValueError('Fixed coordination client path changed')
    # Keep the existing foreground uncertainty gate. This does not silently
    # abandon a prior turn or claim that its activity has ended.
    with transport._mutex:
        if any(record.get('uncertain') for record in transport._saved()):
            raise ValueError('Inspect the existing uncertain Viewer turn first')
    answer = client.call(mode, command)
    result = answer['result']
    return {
        'status': 'coordination_receipt',
        'text': json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False),
        'engine': 'coordination', 'requested_engine': engine,
        'learning_profile': learning_profile, 'session_id': session_id,
        'mode': mode, 'tool_calls': 1, 'tools': [{'name': 'execution_kiosk_coordination'}],
        'receipts': [result], 'uncertain': False,
        'model_inference_used': False, 'physical_outcome_established': False,
        'note': 'Durable board receipt. Accepted or queued is not completed; inspect with the same key.'}

