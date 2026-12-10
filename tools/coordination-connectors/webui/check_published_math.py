"""Recheck only the published synthetic results without API calls or dispatch."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import sys

from verify_saved_calculations import digest, verify


def main():
    if not __debug__:
        raise RuntimeError('Run without Python -O: this verifier uses assertions.')
    default = Path(__file__).resolve().parents[3] / 'archive/2026-12-10-task016/webui/Synthetic-calculation-observations.json'
    path = Path(sys.argv[1]) if len(sys.argv) == 2 else default
    document = json.loads(path.read_text(encoding='utf8'))
    assert document['schema'] == 'task016.synthetic-calculation-observations/v1'
    assert len(document['records']) == 2
    checks = []
    for item in document['records']:
        route, source, observation = item['route'], item['source'], item['observation']
        result = verify(route, source, observation)
        assert result['independently_verified'] is True
        checks.append({'route': route, 'check': 'exact independent arithmetic and digests', 'passed': True})
        changed = copy.deepcopy(observation)
        report = changed['mathematical_evidence']['report']
        report['results']['central_count']['numerator'] = str(int(report['results']['central_count']['numerator']) + 1)
        # Give the altered report a valid new hash: arithmetic must still reject it.
        changed['mathematical_evidence']['result_sha256'] = digest(report)
        try:
            verify(route, source, changed)
        except AssertionError:
            checks.append({'route': route, 'check': 'wrong numerator with recomputed digest rejected', 'passed': True})
        else:
            raise AssertionError('Wrong numerical result was accepted')
        changed = copy.deepcopy(observation)
        changed['mathematical_evidence']['input_sha256'] = '0' * 64
        try:
            verify(route, source, changed)
        except AssertionError:
            checks.append({'route': route, 'check': 'mismatched source digest rejected', 'passed': True})
        else:
            raise AssertionError('Mismatched source was accepted')
    print(json.dumps({'checks': checks, 'passed': len(checks), 'failures': 0,
                      'api_calls': 0, 'model_calls': 0, 'dispatches': 0}, indent=2))


if __name__ == '__main__':
    main()
