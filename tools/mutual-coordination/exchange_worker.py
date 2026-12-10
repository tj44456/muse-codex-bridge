"""One bounded scheduler pass; original assistant workers remain independent."""
from __future__ import annotations
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import uuid
from exchange_cli import components, HOME
from exchange_core import _safe


def once(home=HOME):
    record={'time_utc':datetime.now(timezone.utc).isoformat(), 'pid':os.getpid()}
    code=0
    try:
        board,routes=components(home)
        observed=board.inspect(routes)
        sent=board.tick(routes)
        record.update(ok=True,inspected=len(observed),dispatch_state=sent.get('state',sent.get('status')),
            board_status=board.status())
    except Exception as error:
        record.update(ok=False,error_type=type(error).__name__,error=str(error)[:500])
        code=1
    target=_safe(Path(home)/'last-check.json')
    temp=_safe(target.with_name('last-check-'+uuid.uuid4().hex+'.tmp'))
    try:
        with temp.open('x',encoding='utf8') as stream:
            json.dump(record,stream,ensure_ascii=False,indent=2)
            stream.flush(); os.fsync(stream.fileno())
        os.replace(temp,target)
    finally:
        if temp.exists(): temp.unlink()
    return code


if __name__=='__main__':
    raise SystemExit(once())
