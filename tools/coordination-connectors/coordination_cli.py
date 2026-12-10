"""Fixed caller CLI. Reads bounded stdin; no model-supplied commands or identity."""
import argparse
import hashlib
import json
import sys

from coordination_adapter import CALLERS, MAX_INPUT, MAX_OUTPUT, Connector, canonical, parse_request


def main(argv=None, *, stdin=None, stdout=None, factory=Connector):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--caller', required=True, choices=sorted(CALLERS))
    args = parser.parse_args(argv)
    stdin = stdin or sys.stdin.buffer
    stdout = stdout or sys.stdout.buffer
    raw = stdin.read(MAX_INPUT + 1)
    bound = {'caller': args.caller, 'input_sha256': hashlib.sha256(raw).hexdigest()}
    code = 0
    try:
        request = parse_request(raw)
        result = factory(args.caller).handle(request)
        output = dict(bound, ok=True, result=result)
        data = canonical(output, MAX_OUTPUT - 1) + b'\n'
    except Exception as error:
        code = 2
        # No raw prompts, private receipts, source paths or traceback in errors.
        output = dict(bound, ok=False, error_type=type(error).__name__,
            error='coordination_request_not_completed',
            message='Request rejected or acknowledgement unavailable. Inspect the original caller/key; do not resend with a new key.')
        data = canonical(output) + b'\n'
    stdout.write(data)
    stdout.flush()
    return code


if __name__ == '__main__':
    raise SystemExit(main())
