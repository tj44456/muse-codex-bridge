"""Reproduce the handoff locally; uses only a disposable checkpoint directory."""
from pathlib import Path
from fractions import Fraction
import json
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'core'))
import anytime_core as core


def main():
    storage=HERE/'demo-runs'
    storage.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='anytime-',dir=storage) as temporary:
        path=Path(temporary)/'checkpoint.json'
        three=core.run_brightness(3,checkpoint_path=path)
        raw=subprocess.check_output([sys.executable,'-B',str(HERE/'core/anytime_core.py'),
            'run','--evaluations','9','--checkpoint',str(path)],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        nine=json.loads(raw)
        direct=core.evaluate_brightness(9)
        if nine['checkpoint_state']!=direct['checkpoint_state']:
            raise ValueError('Separate-process resume did not match uninterrupted state')
        ratio=Fraction(three['certified_gap'])/Fraction(nine['certified_gap'])
        print('Synthetic CPU calculation only; no display setting is changed.')
        for result in (three,nine):
            print(f"{result['evaluation_count']} evaluations: gain={result['best_gain']}, "
                  f"best error={result['best_error']}, lower bound={result['lower_bound']}, "
                  f"remaining gap={result['certified_gap']}")
        print('Gap reduction factor:',ratio)
        print('Separate-process save/restart/resume matched uninterrupted result: PASS')
        print('Known mathematical optimum: gain=3/5, error=1/10.')


if __name__=='__main__':main()
