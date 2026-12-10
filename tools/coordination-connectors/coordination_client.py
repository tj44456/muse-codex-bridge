"""Fixed Windows/WSL client for the owner-installed bounded coordination CLI."""
from __future__ import annotations
import json
import hashlib
import os
from pathlib import Path
import subprocess
from threading import Thread

CLI = r'F:\logic-theorist\execution-kiosk-agents\coordination-connectors-20261210\coordination_cli.py'
PYTHON = r'C:\Python314\python.exe' if os.name == 'nt' else '/mnt/c/Python314/python.exe'
MAX_INPUT, MAX_OUTPUT, MAX_ERROR = 65536, 262144, 4096
CALLERS = {'openclaw', 'omega', 'webui-qwen', 'webui-helper'}

class Unconfirmed(RuntimeError):
    pass

def strict(raw, maximum):
    if type(raw) is not bytes or not 0 < len(raw) <= maximum:
        raise ValueError('Complete bounded JSON required')
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result: raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    def reject(_): raise ValueError('Finite JSON required')
    value = json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_constant=reject)
    if type(value) is not dict: raise ValueError('JSON object required')
    return value

def call(caller, request, *, popen=None):
    """Caller is selected by the installed wrapper, never a tool argument.

    A failed/late acknowledgement never resubmits or clears the durable intent.
    """
    if caller not in CALLERS: raise ValueError('Unsupported fixed caller')
    raw = json.dumps(request, allow_nan=False, ensure_ascii=True, separators=(',', ':')).encode('ascii')
    strict(raw, MAX_INPUT)
    output, errors = {}, []
    process = (popen or subprocess.Popen)(
        [PYTHON, '-B', CLI, '--caller', caller], stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=False,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    def read(name, stream, limit):
        try:
            output[name] = stream.read(limit + 1)
            if len(output[name]) > limit:
                errors.append('output_bound')
                process.kill()
        except Exception:
            errors.append('output_read')
        finally: stream.close()
    readers = [Thread(target=read, args=('stdout', process.stdout, MAX_OUTPUT), daemon=True),
               Thread(target=read, args=('stderr', process.stderr, MAX_ERROR), daemon=True)]
    for reader in readers: reader.start()
    def write_input():
        try:
            process.stdin.write(raw)
        except Exception:
            errors.append('input_write')
        finally:
            process.stdin.close()
    writer = Thread(target=write_input, daemon=True)
    writer.start()
    try:
        code = process.wait(timeout=35)
        for thread in [writer, *readers]: thread.join(timeout=2)
        if errors or any(thread.is_alive() for thread in [writer, *readers]): raise ValueError('Incomplete child communication')
        answer = strict(output.get('stdout', b''), MAX_OUTPUT)
        if code or set(answer) != {'ok', 'caller', 'result', 'input_sha256'} or answer['ok'] is not True or answer['caller'] != caller or type(answer['result']) is not dict or answer['input_sha256'] != hashlib.sha256(raw).hexdigest():
            raise ValueError('Complete matching acknowledgement required')
        return answer
    except Exception as error:
        if process.poll() is None:
            process.kill()
            try: process.wait(timeout=3)
            except Exception: pass
        raise Unconfirmed('Coordination acknowledgement unconfirmed. Inspect the same caller/key; never resend with a new key. Existing work was not cleared.') from error
    finally:
        # Do not close a BufferedWriter concurrently with a blocked writer: its
        # internal lock could wait forever. Killing the child closes its reader.
        writer.join(timeout=1)

