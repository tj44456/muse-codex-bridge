"""Restore only the recorded desk entry points; preserve all data and helpers."""
import json
from install_desk_view import EVIDENCE, atomic, safe, sha
from pathlib import Path


def rollback():
    journal = json.loads((EVIDENCE / 'Installed-resource-view.json').read_text(encoding='utf-8'))
    pending=[]
    for entry in journal['files']:
        if entry['before_sha256'] is None:
            continue
        target = safe(Path(entry['path']))
        backup = safe(EVIDENCE / ('before-' + target.name))
        raw = backup.read_bytes()
        if sha(raw) != entry['before_sha256'] or sha(target.read_bytes()) != entry['after_sha256']:
            raise ValueError('Files changed since installation; inspect before rollback')
        pending.append((target,raw))
    for target,raw in pending:
        atomic(target,raw)
    return {'restored':[str(p) for p,_ in pending], 'data_and_helpers_preserved':True}


if __name__=='__main__':print(json.dumps(rollback(),indent=2))
