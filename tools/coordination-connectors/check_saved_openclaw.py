"""Verify retained normal OpenClaw native-call evidence, without inference."""
from __future__ import annotations
import copy
import hashlib
import json


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def verify(intent, events, returned):
    assert __debug__, 'Run without Python -O'
    expected = intent['command']
    assert expected['action'] in ('submit', 'inspect')
    assert expected['key'] == 'task016-openclaw-03'
    if expected['action'] == 'submit':
        assert expected['task_id'] == 'TASK-16007'
        assert expected['calculation']['volume'] == {'value': 7, 'lower': 7, 'upper': 7, 'unit': 'mL'}
    else:
        assert set(expected) == {'action', 'key'}
    messages = [row['message'] for row in events if row.get('type') == 'message']
    calls = [(message, block) for message in messages if message.get('role') == 'assistant'
             for block in message.get('content', []) if block.get('type') == 'toolCall']
    assert len(calls) == 1, 'Exactly one real native call is required'
    message, call = calls[0]
    assert message.get('provider') == 'localstudy'
    assert message.get('model') == 'qwen3-4b-instruct-2507'
    assert call['name'] == 'execution_kiosk_coordination'
    assert set(call['arguments']) == {'command_json'}
    raw = call['arguments']['command_json']
    assert json.loads(raw) == expected, 'Model arguments differ from recorded exact task'
    outputs = [row for row in messages if row.get('role') == 'toolResult']
    assert len(outputs) == 1
    output = outputs[0]
    assert output['toolName'] == call['name'] and output['toolCallId'] == call['id']
    assert len(output['content']) == 1 and output['content'][0]['type'] == 'text'
    envelope = json.loads(output['content'][0]['text'])
    assert set(envelope) == {'ok', 'caller', 'input_sha256', 'result'}
    assert envelope['ok'] is True and envelope['caller'] == 'openclaw'
    assert envelope['input_sha256'] == hashlib.sha256((raw + '\n').encode('utf8')).hexdigest()
    result = envelope['result']
    assert result['key'] == expected['key'] and result['task_id'] == 'TASK-16007'
    assert result['action'] == expected['action'] and result['accepted'] is True
    if expected['action'] == 'inspect':
        assert result['state'] == 'result_observed' and result['result_observed'] is True
    assert result['automatic_replay_allowed'] is False
    assert returned['status'] == 'completed' and returned['uncertain'] is False
    assert returned['tool_calls'] == 1 and returned['engine'] == 'local_ai'
    assert returned['learning_profile'] == 'default'
    receipts = [row for row in returned['receipts'] if row.get('coordination_key') == expected['key']]
    assert len(receipts) == 1
    receipt = receipts[0]
    assert receipt['coordination_exchange_id'] == result['exchange_id']
    assert receipt['input_sha256'] == envelope['input_sha256']
    assert receipt['result_sha256'] == digest(result)
    return {'passed': True, 'route': 'openclaw', 'engine': 'local_ai', 'profile': 'default',
            'provider': message['provider'], 'model': message['model'],
            'native_call_id': call['id'], 'tool': call['name'], 'key': expected['key'],
            'action': expected['action'], 'task_id': result['task_id'], 'exchange_id': result['exchange_id'],
            'input_sha256': envelope['input_sha256'], 'request_sha256': digest(expected),
            'result_sha256': digest(result), 'actual_model_tool_call': True,
            'actual_call_arguments_equal_recorded_task': True,
            'observed_receipt_state': result['state'],
            'tool_reply_reports_computation_result': result['result_observed'],
            'automatic_replay_allowed': False, 'new_model_calls': 0, 'new_dispatches': 0,
            'scope': 'Read-only validation of retained actual native model call and exact matching receipt; downstream computation is separate'}


def rejected_mutations(intent, events, returned):
    checks = []
    changed = copy.deepcopy(intent)
    changed['command']['recipient'] = 'viewer-openclaw'
    try:
        verify(changed, events, returned)
    except AssertionError:
        checks.append('changed intended recipient rejected')
    else:
        raise AssertionError('Changed request accepted')
    changed = copy.deepcopy(events)
    row = next(row for row in changed if row.get('message', {}).get('role') == 'toolResult')
    row['message']['toolCallId'] = 'wrong-native-call'
    try:
        verify(intent, changed, returned)
    except AssertionError:
        checks.append('mismatched native tool result rejected')
    else:
        raise AssertionError('Wrong tool output accepted')
    return checks
