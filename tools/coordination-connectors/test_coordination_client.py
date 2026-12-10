import hashlib
import io
import json
import subprocess
import threading
import unittest
from unittest.mock import patch
import coordination_client as c

REQUEST = {'action': 'status'}
RAW = json.dumps(REQUEST, allow_nan=False, ensure_ascii=True, separators=(',', ':')).encode('ascii')

class Pipe(io.BytesIO):
    def close(self): self.saved = self.getvalue(); super().close()

class Process:
    def __init__(self, answer=None, timeout=False):
        self.stdin = Pipe()
        self.stdout = io.BytesIO(json.dumps(answer or {
            'ok':True, 'caller':'omega', 'input_sha256':hashlib.sha256(RAW).hexdigest(),
            'result':{'state':'ready'}}).encode())
        self.stderr = io.BytesIO(b'')
        self.timeout, self.killed = timeout, False
    def wait(self, timeout=None):
        if self.timeout and not self.killed: raise subprocess.TimeoutExpired('fixed client', timeout)
        return 0
    def kill(self): self.killed = True
    def poll(self): return 0 if self.killed else None

class Tests(unittest.TestCase):
    def test_fixed_command_and_bound_receipt(self):
        child, calls = Process(), []
        def factory(*args, **kwargs): calls.append((args, kwargs)); return child
        result = c.call('omega', REQUEST, popen=factory)
        self.assertEqual(result['caller'], 'omega')
        self.assertEqual(calls[0][0][0], [c.PYTHON, '-B', c.CLI, '--caller', 'omega'])
        self.assertFalse(calls[0][1]['shell'])
        self.assertEqual(child.stdin.saved, RAW)
    def test_wrong_caller_and_input_hash_are_unconfirmed(self):
        for changes in ({'caller':'openclaw'}, {'input_sha256':'0'*64}, {'ok':False}):
            answer = {'ok':True,'caller':'omega','input_sha256':hashlib.sha256(RAW).hexdigest(),'result':{}}
            answer.update(changes)
            with self.subTest(changes=changes), self.assertRaises(c.Unconfirmed):
                c.call('omega', REQUEST, popen=lambda *a, **kw: Process(answer))
    def test_timeout_no_retry(self):
        child, calls = Process(timeout=True), []
        def factory(*a, **kw): calls.append(1); return child
        with self.assertRaises(c.Unconfirmed): c.call('omega', REQUEST, popen=factory)
        self.assertEqual(calls, [1]); self.assertTrue(child.killed)
    def test_stalled_stdin_writer_still_reaches_process_deadline(self):
        released=threading.Event()
        class Stalled(Pipe):
            def write(self, value): released.wait(2); return super().write(value)
        child=Process(timeout=True);child.stdin=Stalled()
        def kill(): child.killed=True;released.set()
        child.kill=kill
        with self.assertRaises(c.Unconfirmed): c.call('omega',REQUEST,popen=lambda *a,**kw:child)
        self.assertTrue(released.is_set())
    def test_no_arbitrary_caller_or_oversized_input_starts(self):
        for caller, request in [('dot', REQUEST), ('omega', {'x':'a'*65536}), ('omega', {'x':float('nan')})]:
            with self.subTest(caller=caller), self.assertRaises(ValueError):
                c.call(caller, request, popen=lambda *a, **kw: self.fail('No process'))
    def test_strict_duplicate_and_nonfinite(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'[]', b''):
            with self.assertRaises(ValueError): c.strict(raw, c.MAX_INPUT)
    def test_oversized_reply_no_success(self):
        child = Process(); child.stdout = io.BytesIO(b'x'*(c.MAX_OUTPUT+1))
        with self.assertRaises(c.Unconfirmed): c.call('omega', REQUEST, popen=lambda *a, **kw:child)

if __name__=='__main__': unittest.main()
