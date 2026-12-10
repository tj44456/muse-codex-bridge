"""Prepare only the reviewed additive Viewer overlay; never install it."""
from pathlib import Path

ROOT = Path(r'F:\logic-theorist\execution-kiosk-agents')
TARGET = Path(__file__).resolve().parent / 'viewer' / 'transport.py'
source = (ROOT / 'assistant-viewer' / 'transport.py').read_text(encoding='utf8')


def replace(old, new):
    global source
    if source.count(old) != 1:
        raise ValueError('Expected one original Viewer fragment')
    source = source.replace(old, new)


replace("TOOL_POLICIES = {\"training-helper-tools-v6\": TOOLS, \"adaptive-science-v7\": SCIENCE_TOOLS}",
        "TOOL_POLICIES = {\"training-helper-tools-v6\": TOOLS, \"adaptive-science-v7\": SCIENCE_TOOLS}\n"
        "COORDINATION_PLUGIN = 'mutual-assistant-coordination'\n"
        "COORDINATION_TOOL = 'execution_kiosk_coordination'\n"
        "COORDINATION_PATH = '/opt/execution-kiosk-agents/coordination-plugin'")

replace("def parse_transcript(raw, start=0, *, maximum=MAX_REPLY):", '''def _coordination_record(value, command_json):
    """Retain a bound actual tool acknowledgement, not model prose or a proof."""
    if (type(command_json) is not str or len(command_json.encode('utf8')) >= 65536
            or type(value) is not dict or set(value) != {'ok', 'caller', 'input_sha256', 'result'}
            or value['ok'] is not True or value['caller'] != 'openclaw'
            or value['input_sha256'] != hashlib.sha256((command_json+'\\n').encode('utf8')).hexdigest()):
        return None
    request = _parse(command_json)
    result = value['result']
    if (type(request) is not dict or request.get('action') not in {'submit', 'inspect'}
            or type(result) is not dict or result.get('schema') != 'mutual-coordination.connector-result/v1'
            or result.get('action') != request['action']
            or type(request.get('key')) is not str or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,96}', request['key'])
            or type(result.get('key')) is not str or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,96}', result['key'])
            or (result['key'] != request['key'] and result.get('duplicate') is not True)
            or type(result.get('state')) is not str or not 1 <= len(result['state']) <= 80
            or type(result.get('accepted')) is not bool or type(result.get('result_observed')) is not bool
            or result.get('automatic_replay_allowed') is not False):
        return None
    ident = result.get('exchange_id')
    if ident is not None and (type(ident) is not str or not IDENT.fullmatch(ident)):
        return None
    raw = json.dumps(result, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode()
    if len(raw) > 262144:
        return None
    return {'coordination_exchange_id': ident, 'coordination_key': result['key'],
            'coordination_request_key': request['key'], 'duplicate': result.get('duplicate') is True,
            'coordination_action': request['action'], 'status': result['state'],
            'input_sha256': value['input_sha256'], 'result_sha256': hashlib.sha256(raw).hexdigest(),
            'accepted': result['accepted'], 'reported_result_observed': result['result_observed'],
            'evidence_kind': 'bound_coordination_tool_acknowledgement',
            'mathematical_result_independently_checked_here': False,
            'physical_outcome_established': False, 'automatic_replay_allowed': False}


def parse_transcript(raw, start=0, *, maximum=MAX_REPLY):''')
replace('    terminal = None\n    user_seen = False',
        '    terminal = None\n    user_seen = False\n    coordination_calls, coordination_receipts = {}, []')
replace('if type(name) is not str or name not in SCIENCE_TOOLS:',
        'if type(name) is not str or name not in SCIENCE_TOOLS | {COORDINATION_TOOL}:')
replace('                calls.append({"name": name})', '''                calls.append({"name": name})
                if name == COORDINATION_TOOL:
                    call_id, arguments = block.get('id'), block.get('arguments')
                    if (type(call_id) is str and 1 <= len(call_id) <= 200
                            and type(arguments) is dict and set(arguments) == {'command_json'}
                            and type(arguments['command_json']) is str):
                        if call_id in coordination_calls:
                            raise TransportError('Duplicate coordination tool-call identity')
                        coordination_calls[call_id] = arguments['command_json']''')
replace("                    if tool_name == 'execution_kiosk_science':", '''                    if tool_name == COORDINATION_TOOL:
                        expected = coordination_calls.get(message.get('toolCallId'))
                        coordination = _coordination_record(payload, expected)
                        receipt = coordination or {}
                        if coordination is not None:
                            coordination_receipts.append(coordination)
                    if tool_name == 'execution_kiosk_science':''')
replace('    return {"text": text, "tool_calls": len(calls), "tools": calls, "receipts": receipts,', '''    if coordination_receipts:
        text = _display(text + '\\n\\nRecorded local coordination acknowledgements '
            '(queued intake is not completion; these checks do not independently verify the mathematics or physical effects):\\n'
            + '\\n'.join(json.dumps(item, ensure_ascii=True, sort_keys=True)
                        for item in coordination_receipts[:2]), maximum)
    return {"text": text, "tool_calls": len(calls), "tools": calls, "receipts": receipts,
            "coordination_receipts": coordination_receipts[:8],''')
replace("    expected_tools = TOOL_POLICIES.get(revision) if type(revision) is str else None", '''    expected_tools = TOOL_POLICIES.get(revision) if type(revision) is str else None
    entries = config.get('plugins', {}).get('entries', {})
    coordination = entries.get(COORDINATION_PLUGIN) if type(entries) is dict else None
    if coordination is not None:
        paths = config.get('plugins', {}).get('load', {}).get('paths')
        retained_openai = entries.get('openai')
        if (revision != 'adaptive-science-v7'
                or type(coordination) is not dict or set(coordination) != {'enabled', 'config'}
                or coordination['enabled'] is not True
                or coordination['config'] != {'schemaRevision': 'mutual-coordination-v1'}
                or set(entries) - {'execution-kiosk-agents', COORDINATION_PLUGIN, 'openai'}
                or ('openai' in entries and (type(retained_openai) is not dict
                    or set(retained_openai) != {'enabled'} or retained_openai['enabled'] is not False))
                or type(paths) is not list or len(paths) != 2
                or any(type(path) is not str for path in paths)
                or set(paths) != {'/opt/execution-kiosk-agents/plugin', COORDINATION_PATH}):
            raise TransportError('The exact separate coordination plugin configuration changed')
        expected_tools = SCIENCE_TOOLS | {COORDINATION_TOOL}''')

TARGET.parent.mkdir(parents=True, exist_ok=True)
with TARGET.open('x', encoding='utf8', newline='\n') as stream:
    stream.write(source)
print(TARGET)
