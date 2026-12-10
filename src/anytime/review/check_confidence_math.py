"""Independent exact checks of staged confidence math, not sampling attestation."""
from __future__ import annotations
from fractions import Fraction as Q
from functools import lru_cache
from itertools import product
from math import comb
from pathlib import Path
import hashlib
import importlib
import json
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (ROOT/'staged', ROOT/'core', ROOT.parent/'shared-verification-supplement-20261203'/'staged'):
    sys.path.insert(0, str(p))
mod = importlib.import_module('anytime_calculations')

@lru_cache(None)
def integrated_polynomial(n, s):
    # Independently integrate t^s (1-t)^(n-s) by its finite binomial expansion.
    return sum((Q((-1)**j * comb(n-s, j), s+j+1) for j in range(n-s+1)), Q(0))

def likelihood(n, s, p):
    return p**s * (1-p)**(n-s)

@lru_cache(None)
def interval(n, s, alpha, bits):
    return mod._cs_interval(n, s, alpha, bits)

def main():
    checks = {}
    count = 0
    for n in range(25):
        for s in range(n+1):
            assert integrated_polynomial(n, s) == Q(1, (n+1)*comb(n,s))
            count += 1
    checks['independent_polynomial_integral_identities'] = count

    count = 0
    for n in range(12):
        for s in range(n+1):
            for p in (Q(1,10), Q(1,2), Q(9,10)):
                current = integrated_polynomial(n,s)/likelihood(n,s,p)
                next0 = integrated_polynomial(n+1,s)/likelihood(n+1,s,p)
                next1 = integrated_polynomial(n+1,s+1)/likelihood(n+1,s+1,p)
                assert (1-p)*next0 + p*next1 == current
                count += 1
    checks['exact_martingale_recursion_checks'] = count

    count = 0
    alphas = (Q(1,20), Q(1,5), Q(1,2))
    for n in range(1,13):
        for s in range(n+1):
            for alpha in alphas:
                for bits in (4,10):
                    low, high = interval(n,s,alpha,bits)
                    peak = Q(s,n)
                    assert 0 <= low <= peak <= high <= 1
                    if low > 0:
                        assert likelihood(n,s,low) < alpha*integrated_polynomial(n,s)
                    if high < 1:
                        assert likelihood(n,s,high) < alpha*integrated_polynomial(n,s)
                    for i in range(33):
                        p = Q(i,32)
                        if likelihood(n,s,p) >= alpha*integrated_polynomial(n,s):
                            assert low <= p <= high
                        count += 1
    checks['conservative_grid_membership_checks'] = count

    # Enumerate every length-10 path, not a random Monte Carlo sample. The final
    # running intersection excludes p iff at least one rounded prefix did.
    coverage = []
    horizon = 10
    paths = list(product((0,1), repeat=horizon))
    for alpha in alphas:
        for bits in (4,10):
            final = []
            for path in paths:
                low, high, s = Q(0), Q(1), 0
                for n, x in enumerate(path, 1):
                    s += x
                    a, b = interval(n,s,alpha,bits)
                    low, high = max(low,a), min(high,b)
                final.append((s, low, high))
            for i in range(11):
                p = Q(i,10)
                missed = sum((likelihood(horizon,s,p) for s,lo,hi in final
                              if not lo <= p <= hi), Q(0))
                total = sum((likelihood(horizon,s,p) for s,_,_ in final), Q(0))
                assert total == 1
                assert missed <= alpha
                coverage.append({'alpha':str(alpha),'bits':bits,'p':str(p),'miss_probability':str(missed)})
    checks['exhaustive_path_coverage'] = {'horizon':horizon,'paths_per_setting':len(paths),'settings':len(coverage),'all_passed':True}

    count = 0
    for path in product((False,True), repeat=6):
        rows = [{'id':f'fresh-{i}','failure':x} for i,x in enumerate(path)]
        data = {'alpha':'0.05','resolution_bits':4,'observations':rows}
        actual, verified = mod._confidence(data)
        lo,hi,s = Q(0),Q(1),0
        for n,x in enumerate(path,1):
            s += int(x)
            a,b=interval(n,s,Q(1,20),4)
            lo,hi=max(lo,a),min(hi,b)
        reported=actual['running_intersection']
        assert not verified and not actual['sampling_design_verified']
        assert (reported is None) == (lo > hi)
        if reported is not None:
            assert Q(reported['lower'])==lo and Q(reported['upper'])==hi
        count += 1
    checks['public_confidence_result_running_intersections'] = count

    # Endpoint cases remain correctly covered even though division-form
    # likelihood ratios need a boundary convention. No 0/0 is used by module.
    assert interval(256,0,Q(1,20),16)[0] == 0
    assert interval(256,256,Q(1,20),16)[1] == 1
    checks['maximum_sample_boundary_cases'] = 2

    # Observe rather than assert the counter interface, which the parent may
    # correct separately. It must not label a budget as actual completed work.
    bisect=[]
    for value in ('0','1','4','2'):
        result,ok=mod._bisection({'radicand':value,'halvings':128,'checkpoint':None})
        bisect.append({'radicand':value,'bound_verified':ok,'result':result})
    assert [x['result']['completed_iterations'] for x in bisect] == [0,0,1,128]
    assert all(x['bound_verified'] for x in bisect)
    first,_=mod._bisection({'radicand':'2','halvings':10,'checkpoint':None})
    mod._validate_bisection_checkpoint(first['checkpoint'],'2')
    resumed,_=mod._bisection({'radicand':'2','halvings':20,'checkpoint':first['checkpoint']})
    full,_=mod._bisection({'radicand':'2','halvings':20,'checkpoint':None})
    assert resumed['checkpoint']==full['checkpoint']
    assert resumed['completed_iterations']==20 and resumed['new_iterations']==10
    assert resumed['validation_reconstruction_iterations']==10
    assert Q(first['width'])==Q(2,1024)
    exact,_=mod._bisection({'radicand':'4','halvings':128,'checkpoint':bisect[2]['result']['checkpoint']})
    assert exact['completed_iterations']==1 and exact['new_iterations']==0
    checks['corrected_bisection_counter_and_resume_cases']=6
    report={'status':'passed','module_sha256':hashlib.sha256(Path(mod.__file__).read_bytes()).hexdigest(),
        'checks':checks,'coverage_values':coverage,'bisection_counter_observations':bisect,
        'source':'https://arxiv.org/pdf/2002.03658 Example 3; uniform Beta(1,1) mixture.',
        'scope':'Finite exact regression evidence and algebraic review. Not a proof of coverage for every parameter/horizon, not real-trial independence or physical application.',
        'mathematical_argument':'For fixed iid Bernoulli p in (0,1), the integrated likelihood ratio is a nonnegative mean-one martingale. Ville bounds ever crossing 1/alpha. Outward intervals include the exact acceptance set, and their running intersection retains coverage. At p=0 or1 the sole positive-probability path always retains that endpoint.'}
    target=HERE/'Confidence-math-checks.json'
    target.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':report['status'],'module_sha256':report['module_sha256'],'checks':checks,'evidence':str(target)},indent=2))

if __name__=='__main__': main()
