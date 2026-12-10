"""On-demand telemetry for the one already-running Ubuntu distribution.

No inference, queue, model, configuration, start or restart command is exposed.
The running-list check and probe are not atomic: a concurrent shutdown between
them can let WSL start the distribution again. This is not a no-start guarantee.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import threading
import time

DISTRO = 'ExecutionKiosk-Ubuntu'
WSL = r'C:\Windows\System32\wsl.exe'
LIMIT = 8192
TIMEOUT = 8
MAX_MEMORY_MIB = ((1 << 64) - 1) // 1048576
LIST_COMMAND = (WSL, '--list', '--running', '--quiet')
PROBE = ("import json,os; m={a[0].rstrip(':'):int(a[1]) for a in "
         "(x.split() for x in open('/proc/meminfo')) if a[0] in "
         "('MemTotal:','MemAvailable:')}; print(json.dumps({'total_kib':"
         "m['MemTotal'],'available_kib':m['MemAvailable'],'logical_cpus':os.cpu_count()}))")
PROBE_COMMAND = (WSL, '--distribution', DISTRO, '--user', 'kiosk', '--exec',
                 '/usr/bin/python3', '-c', PROBE)
CAVEAT = ('Running-state observation and telemetry are not transactional. '
          'Concurrent shutdown may allow WSL to start the guest during the probe; '
          'no explicit start or restart is requested.')


def _run(argv, *, timeout, maximum):
    """Bound both captured streams and the lifetime of our own telemetry child."""
    if argv not in (LIST_COMMAND, PROBE_COMMAND) or timeout != TIMEOUT or maximum != LIMIT:
        raise ValueError('Only the fixed telemetry commands are permitted')
    child = subprocess.Popen(list(argv), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, shell=False,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    output = [None, None]
    too_large = threading.Event()
    def read(index, stream):
        try:
            output[index] = stream.read(maximum + 1)
            if len(output[index]) > maximum:
                too_large.set()
        except (OSError, ValueError):
            output[index] = None
        finally:
            stream.close()
    readers = [threading.Thread(target=read, args=(i, s), daemon=True)
               for i, s in enumerate((child.stdout, child.stderr))]
    for reader in readers:
        reader.start()
    deadline = time.monotonic() + timeout
    try:
        while child.poll() is None:
            if too_large.is_set():
                raise ValueError('Telemetry output exceeded its bound')
            if time.monotonic() >= deadline:
                raise subprocess.TimeoutExpired(argv, timeout)
            time.sleep(.02)
        for reader in readers:
            reader.join(timeout=1)
        if any(reader.is_alive() for reader in readers) or any(v is None for v in output):
            raise ValueError('Telemetry streams did not close')
        if any(len(v) > maximum for v in output):
            raise ValueError('Telemetry output exceeded its bound')
        return subprocess.CompletedProcess(argv, child.returncode, *output)
    finally:
        if child.poll() is None:
            child.kill()  # Only this function's fixed, read-only telemetry child.
            try:
                child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass


def _stdout(result):
    if (type(result.returncode) is not int or result.returncode != 0
            or type(result.stdout) is not bytes or len(result.stdout) > LIMIT
            or type(result.stderr) is not bytes or len(result.stderr) > LIMIT):
        raise ValueError('Telemetry command did not return a bounded successful reply')
    return result.stdout


def _running(raw):
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        text = raw.decode('utf-16')
    elif b'\x00' in raw:
        text = raw.decode('utf-16-le')
    else:
        text = raw.decode('utf-8-sig')
    names = [name.strip() for name in text.splitlines() if name.strip()]
    if (len(names) > 64 or len(names) != len(set(names))
            or any(not re.fullmatch(r'[A-Za-z0-9_. -]{1,128}', name) for name in names)):
        raise ValueError('Running distribution listing is malformed')
    return DISTRO in names


def _snapshot(raw, now):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate telemetry field')
            result[key] = value
        return result
    def reject(_):
        raise ValueError('Nonfinite telemetry')
    value = json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_constant=reject)
    keys = {'total_kib', 'available_kib', 'logical_cpus'}
    if type(value) is not dict or set(value) != keys or any(type(value[k]) is not int for k in keys):
        raise ValueError('Closed integer telemetry required')
    total, available, cpus = (value[k] for k in ('total_kib', 'available_kib', 'logical_cpus'))
    if (not 4096 * 1024 <= total <= MAX_MEMORY_MIB * 1024
            or not 0 <= available <= total or not 1 <= cpus <= 4096
            or type(now) not in (float, int) or not math.isfinite(now) or now < 0):
        raise ValueError('Telemetry values are outside supported bounds')
    return {'total_mib': total // 1024, 'available_mib': available // 1024,
            'logical_cpus': cpus, 'sampled_at': now, 'source': 'linux_proc_meminfo'}


def observe(*, runner=None, clock=None):
    """Return observation status plus an optional resource_policy snapshot."""
    run, now = runner or _run, clock or time.time
    result = {'status': 'unavailable', 'distribution': DISTRO, 'running_observed': False,
              'snapshot': None, 'explicit_start_requested': False, 'caveat': CAVEAT}
    try:
        listed = _stdout(run(LIST_COMMAND, timeout=TIMEOUT, maximum=LIMIT))
        if not _running(listed):
            return dict(result, status='not_running', reason='Guest was not listed as running; no probe sent')
        result['running_observed'] = True
        raw = _stdout(run(PROBE_COMMAND, timeout=TIMEOUT, maximum=LIMIT))
        result.update(status='observed', snapshot=_snapshot(raw, now()),
                      reason='Read-only guest memory and logical CPU sample')
    except (AttributeError, OSError, ValueError, TypeError, RecursionError, subprocess.SubprocessError):
        result['reason'] = 'Running-state or guest telemetry could not be verified; no usable snapshot'
    return result
