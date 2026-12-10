"""Supported local API installation, with durable one-attempt journals.

Preparation makes no API changes. Apply requires the prepared source hashes and
passing isolated checks. Uncertain POSTs are inspected, never retried. Full
backups contain private owner metadata and remain outside the source tree.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import urllib.request

HERE = Path(__file__).resolve().parent
STATE = Path(r'F:\ExecutionKiosk\Integrations\CoordinationConnectors\webui')
TOKEN = Path(r'F:\ExecutionKiosk\Integrations\OpenWebUI\private\owner-session-token.txt')
TOOL = 'shared_assistant_coordination_20261210'
PROFILES = ('qwen3-4b-instruct-2507', 'ai-training-helper-local')
FORM = ('id', 'base_model_id', 'name', 'meta', 'params', 'access_grants', 'is_active')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode('ascii')).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write(path, value, exclusive=False):
    raw = (json.dumps(value, ensure_ascii=True, indent=2, allow_nan=False) + '\n').encode('ascii')
    if exclusive:
        with path.open('xb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        return
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    os.replace(temporary, path)


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError('Local API redirect refused')


class Api:
    def __init__(self):
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    def call(self, path, body=None, method=None):
        require(path.startswith('/') and not path.startswith('//') and '\\' not in path and not any(c in path for c in '\r\n'), 'Fixed local API path required')
        request = urllib.request.Request('http://127.0.0.1:8080' + path,
            data=None if body is None else json.dumps(body, allow_nan=False).encode('utf8'),
            headers={'Authorization': 'Bearer ' + TOKEN.read_text().strip(), 'Content-Type': 'application/json'}, method=method)
        with self.opener.open(request, timeout=20) as response:
            raw = response.read(4*1024*1024+1)
        require(len(raw) <= 4*1024*1024, 'Local response bound exceeded')
        return json.loads(raw)


def snapshot(api):
    auth = api.call('/api/v1/auths/')
    require(auth.get('role') == 'admin' and type(auth.get('id')) is str, 'Existing authenticated owner required')
    tools = api.call('/api/v1/tools/')
    return {'owner_id': auth['id'], 'tools': {t['id']: api.call('/api/v1/tools/id/' + t['id']) for t in tools},
            'models': api.call('/api/v1/models/all'), 'choices': api.call('/api/models'),
            'task_config': api.call('/api/v1/tasks/config')}


def form(model):
    return {k: copy.deepcopy(model[k]) for k in FORM if k in model}


def plan_models(before):
    existing = {m['id']: m for m in before['models']}
    visible = {m['id']: m for m in before['choices']['data']}
    updates = []
    for ident in PROFILES:
        require(ident in visible, 'Supported normal model is unavailable')
        old = existing.get(ident)
        if old is None:
            require(ident == PROFILES[0] and not visible[ident].get('info'), 'Only the known base Qwen overlay may be created')
            current = visible[ident]
            body = {'id': ident, 'base_model_id': None, 'name': current['name'],
                    'meta': copy.deepcopy(current.get('meta') or {}), 'params': copy.deepcopy(current.get('params') or {}),
                    'access_grants': [], 'is_active': True}
            action = 'create'
        else:
            require(old.get('user_id') == before['owner_id'], 'Model profile is not owned by the authenticated owner')
            require(old.get('is_active') is True, 'Preserve disabled profiles; inspect before changing')
            body = form(old); action = 'update'
        ids = body['meta'].get('toolIds') or []
        require(type(ids) is list and all(type(x) is str for x in ids) and TOOL not in ids, 'Unexpected existing tool binding')
        body['meta']['toolIds'] = [*ids, TOOL]
        updates.append({'id': ident, 'action': action, 'before': old, 'body': body})
    return updates


def verify_model(actual, planned):
    body = planned['body']
    for k, expected in body.items():
        if k == 'meta':
            require(all(actual.get('meta', {}).get(x) == v for x, v in expected.items()), 'Model metadata readback mismatch')
        else:
            require(actual.get(k) == expected, 'Model form readback mismatch: ' + k)
    if planned['before'] is not None:
        previous = form(planned['before']); expected = copy.deepcopy(form(actual))
        # The one intended difference is appending this tool; timestamps and
        # history ids are server-managed and not part of the submitted form.
        if 'toolIds' in previous['meta']:
            expected['meta']['toolIds'] = copy.deepcopy(previous['meta']['toolIds'])
        else:
            expected['meta'].pop('toolIds', None)
        require(expected == previous, 'Existing model settings changed outside toolIds')


def prepare(api=None, state=STATE):
    require(not state.exists(), 'Prepared or attempted installation exists; inspect it without repeating')
    api = api or Api(); before = snapshot(api)
    require(TOOL not in before['tools'], 'Existing coordination tool must be reviewed, not overwritten')
    source = (HERE/'shared_coordination_tool.py').read_bytes()
    client = (HERE.parent/'coordination_client.py').read_bytes()
    compile(source, str(HERE/'shared_coordination_tool.py'), 'exec')
    updates = plan_models(before)
    tool = {'id': TOOL, 'name': 'Shared Assistant Coordination', 'content': source.decode('utf8'),
            'meta': {'description': 'Bounded local assistant task exchange with owner/profile binding.'}, 'access_grants': []}
    plan = {'version': 1, 'source_sha256': hashlib.sha256(source).hexdigest(),
            'client_sha256': hashlib.sha256(client).hexdigest(), 'before_sha256': digest(before),
            'tool': tool, 'models': updates, 'provider_requests': 0, 'model_calls': 0}
    state.mkdir(parents=True)
    write(state/'before.json', before, True); write(state/'plan.json', plan, True)
    return {'state': 'prepared', 'model_actions': [{'id': x['id'], 'action': x['action']} for x in updates],
            'post_calls': 0, 'existing_tools_preserved': list(before['tools'])}


def apply(api=None, state=STATE):
    require(not (state/'journal.json').exists(), 'An attempt exists; inspect readback and never retry automatically')
    api = api or Api(); plan = read(state/'plan.json'); before = read(state/'before.json')
    tests = read(HERE/'test-results.json')
    require(tests.get('passed') is True and tests.get('failures') == 0 and tests.get('errors') == 0, 'Passing isolated tests required')
    require(tests.get('source_sha256') == source_hashes(), 'Run isolated checks against current source before apply')
    require(hashlib.sha256((HERE/'shared_coordination_tool.py').read_bytes()).hexdigest() == plan['source_sha256'], 'Reviewed tool source changed')
    require(hashlib.sha256((HERE.parent/'coordination_client.py').read_bytes()).hexdigest() == plan['client_sha256'], 'Reviewed client source changed')
    require(digest(snapshot(api)) == plan['before_sha256'] == digest(before), 'Live configuration drift; inspect without replacement')
    journal = {'status': 'prepared', 'operations': [], 'automatic_retry': False}
    write(state/'journal.json', journal, True)
    write(state/'owner-binding.json', {'version': 1, 'owner_id': before['owner_id'], 'client_sha256': plan['client_sha256']}, True)
    operations = [('/api/v1/tools/create', plan['tool'], 'tool')]
    operations += [('/api/v1/models/create' if x['action']=='create' else '/api/v1/models/model/update', x['body'], x['id']) for x in plan['models']]
    try:
        for endpoint, body, label in operations:
            if label == 'tool':
                require(TOOL not in {x['id'] for x in api.call('/api/v1/tools/')}, 'Tool appeared after preparation')
            else:
                update = next(x for x in plan['models'] if x['id'] == label)
                rows = {x['id']: x for x in api.call('/api/v1/models/all')}
                require(rows.get(label) == update['before'], 'Model drift before its single update')
            # Write intent before one POST. A timeout leaves inspection_required;
            # re-running apply is rejected even if no response was received.
            journal['operations'].append({'label': label, 'endpoint': endpoint, 'request_sha256': digest(body), 'state': 'intent'})
            write(state/'journal.json', journal)
            response = api.call(endpoint, body)
            journal['operations'][-1].update(state='acknowledged', response=response)
            write(state/'journal.json', journal)
        after = snapshot(api); write(state/'after.json', after, True)
        validate_after(before, plan, after)
        journal['status'] = 'installed'; write(state/'journal.json', journal)
        return {'status': 'installed', 'post_calls': len(operations), 'model_calls': 0, 'provider_requests': 0}
    except Exception:
        journal['status'] = 'inspection_required'; write(state/'journal.json', journal)
        raise


def validate_after(before, plan, after):
    require(before['owner_id'] == after['owner_id'], 'Owner changed')
    require(before['task_config'] == after['task_config'], 'Task-model settings changed')
    require(set(after['tools']) == set(before['tools']) | {TOOL}, 'Unexpected tool inventory change')
    require(all(after['tools'][k] == v for k,v in before['tools'].items()), 'An existing tool changed')
    tool = after['tools'][TOOL]
    require(tool.get('content') == plan['tool']['content'] and tool.get('is_active') is True
            and tool.get('access_grants') == [] and tool.get('user_id') == before['owner_id'], 'New private tool readback mismatch')
    actual = {m['id']: m for m in after['models']}
    expected_ids = {m['id'] for m in before['models']} | set(PROFILES)
    require(set(actual) == expected_ids, 'Unexpected model inventory change')
    for update in plan['models']:
        verify_model(actual[update['id']], update)
    for old in before['models']:
        if old['id'] not in PROFILES:
            require(actual[old['id']] == old, 'Unrelated model changed')
    require({x['id'] for x in after['choices']['data']} == {x['id'] for x in before['choices']['data']}, 'Selectable model choices changed')


def inspect(api=None, state=STATE):
    api = api or Api(); plan = read(state/'plan.json'); before = read(state/'before.json')
    after = snapshot(api)
    try:
        validate_after(before, plan, after)
        status = 'installed_readback_matches'
    except Exception:
        status = 'incomplete_or_drifted_inspect_required'
    return {'status': status, 'api_mutations': 0, 'provider_requests': 0, 'automatic_retry': False}


def source_hashes():
    paths = {'webui/shared_coordination_tool.py':HERE/'shared_coordination_tool.py',
             'webui/install_webui.py':HERE/'install_webui.py',
             'coordination_client.py':HERE.parent/'coordination_client.py'}
    return {name:hashlib.sha256(path.read_bytes()).hexdigest() for name,path in paths.items()}


def refresh(api=None, state=STATE):
    """Refresh a reviewed preparation only before any live-write intent exists."""
    require(not (state/'journal.json').exists() and not (state/'owner-binding.json').exists(),
            'Live-write intent/binding exists; inspect it rather than refresh')
    old = read(state/'plan.json'); before = read(state/'before.json')
    api = api or Api()
    require(digest(before) == old['before_sha256'] == digest(snapshot(api)),
            'Original baseline or live configuration changed; refresh refused')
    tests = read(HERE/'test-results.json')
    current = source_hashes()
    require(tests.get('passed') is True and tests.get('failures') == 0 and tests.get('errors') == 0
            and tests.get('source_sha256') == current, 'Passing current-source isolated tests required')
    new = copy.deepcopy(old)
    source = (HERE/'shared_coordination_tool.py').read_bytes()
    compile(source, str(HERE/'shared_coordination_tool.py'), 'exec')
    new['source_sha256'] = current['webui/shared_coordination_tool.py']
    new['client_sha256'] = current['coordination_client.py']
    new['tool']['content'] = source.decode('utf8')
    require(new['models'] == plan_models(before), 'Prepared model actions changed; separate review required')
    existing = sorted(state.glob('plan-history-*.json'))
    require(len(existing) < 100, 'Prepared-plan history bound reached')
    archive = state / ('plan-history-%04d.json' % (len(existing) + 1))
    write(archive, old, True)
    new['revision'] = old.get('revision', 1) + 1
    new['refresh'] = {'prior_plan_sha256':digest(old), 'prior_plan_file':archive.name,
                      'current_test_report_sha256':digest(tests)}
    write(state/'plan.json', new)
    return {'status':'prepared_plan_refreshed', 'revision':new['revision'],
            'prior_plan_retained':archive.name, 'api_mutations':0, 'model_calls':0,
            'client_sha256':new['client_sha256']}


def rollback(api=None, state=STATE):
    require(not (state/'rollback-journal.json').exists(), 'Rollback already attempted; inspect without retry')
    api = api or Api(); plan = read(state/'plan.json'); before = read(state/'before.json')
    journal = read(state/'journal.json')
    require(journal.get('status') == 'installed', 'Uncertain or partial installation needs separate inspection')
    after = read(state/'after.json')
    require(snapshot(api) == after, 'Installed configuration changed; preserve it instead of overwriting')
    operations = []
    for update in reversed(plan['models']):
        if update['before'] is None:
            operations.append(('/api/v1/models/model/delete', {'id':update['id']}, 'POST', update['id']))
        else:
            operations.append(('/api/v1/models/model/update', form(update['before']), 'POST', update['id']))
    operations.append(('/api/v1/tools/id/'+TOOL+'/delete', None, 'DELETE', 'tool'))
    journal = {'status':'prepared','operations':[],'automatic_retry':False}
    write(state/'rollback-journal.json', journal, True)
    try:
        for endpoint, body, method, label in operations:
            if label == 'tool':
                require(api.call('/api/v1/tools/id/'+TOOL) == after['tools'][TOOL], 'New tool changed during rollback')
            else:
                expected = next(x for x in after['models'] if x['id'] == label)
                require(api.call('/api/v1/models/model?id='+label) == expected, 'Profile changed during rollback')
            journal['operations'].append({'label':label,'endpoint':endpoint,'state':'intent'})
            write(state/'rollback-journal.json',journal)
            response=api.call(endpoint,body,method=method)
            journal['operations'][-1].update(state='acknowledged',response=response)
            write(state/'rollback-journal.json',journal)
        restored=snapshot(api)
        require(restored['tools']==before['tools'] and restored['task_config']==before['task_config'], 'Prior tools/settings not restored')
        old={x['id']:x for x in before['models']}; actual={x['id']:x for x in restored['models']}
        require(set(old)==set(actual), 'Prior model inventory not restored')
        require(all(form(actual[k])==form(v) for k,v in old.items()), 'Prior model form not restored')
        journal['status']='rolled_back';write(state/'rollback-journal.json',journal)
        return {'status':'rolled_back','model_calls':0,'provider_requests':0,'queue_changes':False}
    except Exception:
        journal['status']='inspection_required';write(state/'rollback-journal.json',journal)
        raise


def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=('prepare','refresh','apply','inspect','rollback'));a=p.parse_args()
    try:
        print(json.dumps(globals()[a.action](), indent=2))
    except Exception as error:
        print(json.dumps({'status': 'stopped', 'error_type': type(error).__name__,
                          'detail': str(error) if isinstance(error, ValueError) else 'Local API/filesystem failure; inspect private journal without retry.'}))
        raise SystemExit(1)

if __name__ == '__main__':
    main()
