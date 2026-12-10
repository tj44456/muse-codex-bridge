"""Install only the tested read-only desk view; no services or jobs changed."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import uuid

HERE = Path(__file__).resolve().parent
DESK = Path(r'F:\logic-theorist\execution-kiosk-agents\mutual-coordination-20261210')
EVIDENCE = Path(r'F:\logic-theorist\maintenance\vm-coordination-20261210')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def safe(path):
    if any(p.is_symlink() or getattr(p.stat(), 'st_file_attributes', 0) & 0x400
           for p in (path, *path.parents) if p.exists()):
        raise ValueError('Redirected installation path refused')
    return path


def atomic(path, raw):
    safe(path)
    temporary = safe(path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp'))
    try:
        with temporary.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def install():
    tests = json.loads((EVIDENCE / 'Focused-tests.json').read_text(encoding='utf-8'))
    if tests.get('passed') is not True or tests.get('tests') != 35:
        raise ValueError('The expected focused tests must pass first')
    baseline = json.loads((EVIDENCE / 'before-resource-view.json').read_text(encoding='utf-8'))
    expected = {r['path']: r['sha256'] for r in baseline['files']}
    sources = {'vm_view.py': HERE / 'vm_view.py',
               'exchange_cli.py': HERE / 'desk-update/exchange_cli.py',
               'exchange_app.py': HERE / 'desk-update/exchange_app.py'}
    pending = []
    for name, source in sources.items():
        raw = safe(source).read_bytes()
        compile(raw, name, 'exec')
        target = safe(DESK / name)
        old = target.read_bytes() if target.exists() else None
        if name == 'vm_view.py':
            if old is not None:
                raise ValueError('An existing resource view must be inspected, not replaced')
        elif old is None or sha(old) != expected[str(target)]:
            raise ValueError('Existing desk changed since the snapshot')
        pending.append((target, old, raw))
    journal = {'time_utc': datetime.now(timezone.utc).isoformat(), 'status': 'prepared',
               'scope': 'Read-only resource UI/CLI extension only; no gateway restart or queue mutation.',
               'files': [{'path': str(p), 'before_sha256': sha(old) if old is not None else None,
                          'after_sha256': sha(raw)} for p, old, raw in pending]}
    journal_path = EVIDENCE / 'Installed-resource-view.json'
    if journal_path.exists():
        raise ValueError('Installation journal already exists; inspect before retrying')
    journal_path.write_text(json.dumps(journal, indent=2), encoding='utf-8')
    written = []
    try:
        for target, old, raw in pending:
            atomic(target, raw)
            written.append((target, old, raw))
            if target.read_bytes() != raw:
                raise ValueError('Installed view readback mismatch')
        journal['status'] = 'installed'
    except Exception:
        restored=[]
        for target, old, raw in reversed(written):
            if target.read_bytes() != raw:
                restored.append({'path':str(target),'status':'concurrent_change_preserved'})
                continue
            if old is None:
                target.unlink()
            else:
                atomic(target,old)
            restored.append({'path':str(target),'status':'restored_previous'})
        journal.update(status='failed',rollback=restored)
        raise
    finally:
        atomic(journal_path,json.dumps(journal,indent=2).encode('utf-8'))
    return journal


if __name__ == '__main__':
    print(json.dumps(install(), indent=2))
