"""Independent exact optimum by intersecting affine pieces, not PS search."""
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def evaluate(x):
    return max(abs(x / 2 - Q(2, 5)), abs(x - Q(1, 2)))

def main():
    # E is the upper envelope of these four affine functions. Every minimum
    # of this convex piecewise-linear function on [0,1] occurs at an endpoint
    # or an intersection of two pieces, or on a flat piece containing one.
    pieces = [(Q(1,2), -Q(2,5)), (-Q(1,2), Q(2,5)),
              (Q(1), -Q(1,2)), (-Q(1), Q(1,2))]
    candidates = {Q(0), Q(1)}
    for i, (slope, intercept) in enumerate(pieces):
        for other_slope, other_intercept in pieces[i + 1:]:
            if slope != other_slope:
                x = (other_intercept - intercept) / (slope - other_slope)
                if 0 <= x <= 1:
                    candidates.add(x)
    ranked = sorted((evaluate(x), x) for x in candidates)
    assert ranked[0] == (Q(1,10), Q(3,5))
    expected = [
        (3, Q(1,2), Q(3,20), Q(3,40)),
        (9, Q(383,640), Q(129,1280), Q(51,512)),
    ]
    rows = []
    for n, gain, upper, lower in expected:
        assert evaluate(gain) == upper
        assert lower <= ranked[0][0] <= upper
        rows.append({'evaluations': n, 'gain': str(gain), 'upper': str(upper),
                     'lower': str(lower), 'gap': str(upper-lower)})
    assert Q(rows[0]['gap']) / Q(rows[1]['gap']) == 64
    report = {
        'status': 'passed',
        'method': 'Independent exact affine-envelope candidate enumeration; no PS solver import.',
        'candidate_count': len(candidates),
        'candidates': [{'gain': str(x), 'error': str(evaluate(x))} for x in sorted(candidates)],
        'optimum_gain': str(ranked[0][1]), 'optimum_error': str(ranked[0][0]),
        'rows': rows, 'gap_ratio': 64,
        'scope': 'Confirms the mathematical optimum and supplied checkpoint arithmetic; does not itself reproduce PS evaluations or verify display calibration.',
        'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    (ROOT / 'Independent-fixture.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, indent=2))

if __name__ == '__main__':
    main()
