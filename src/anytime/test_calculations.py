from pathlib import Path
import copy
from fractions import Fraction
import json
import sys
import unittest

HERE = Path(__file__).resolve().parent
for path in (HERE.parent, HERE/'core', HERE/'staged'):
    sys.path.insert(0, str(path))
import anytime_calculations as a


class Calculations(unittest.TestCase):
    def fixture(self, i):
        return copy.deepcopy(a.examples()[i])

    def test_known_brightness_checkpoints(self):
        for i, gain, u, b in ((0, '1/2', '3/20', '3/40'), (1, '383/640', '129/1280', '51/512')):
            result = a.analyze(self.fixture(i))
            self.assertEqual([result['result'][k] for k in ('best_gain', 'best_error', 'lower_bound')], [gain,u,b])
            self.assertFalse(result['applied_correctly'])
            self.assertFalse(result['physical_outcome_established'])
            self.assertTrue(result['independent_evidence']['computational_check_passed'])

    def test_resume_matches_uninterrupted(self):
        state = a.analyze(self.fixture(0))['result']['checkpoint_state']
        request = self.fixture(1)
        request['data']['checkpoint'] = state
        resumed = a.analyze(request)['result']
        direct = a.analyze(self.fixture(1))['result']
        self.assertEqual(resumed['checkpoint_state'], direct['checkpoint_state'])
        self.assertEqual(resumed['new_evaluations'], 6)
        request['data']['checkpoint'] = resumed['checkpoint_state']
        duplicate = a.analyze(request)['result']
        self.assertEqual(duplicate['new_evaluations'], 0)
        self.assertEqual(duplicate['checkpoint_state'], resumed['checkpoint_state'])

    def test_corrupted_brightness_state_rejected(self):
        request = self.fixture(1)
        state = a.analyze(self.fixture(0))['result']['checkpoint_state']
        state['body']['evaluated'][0]['error'] = '0/1'
        state['sha256'] = a.core.digest(state['body'])
        request['data']['checkpoint'] = state
        with self.assertRaises(ValueError):
            a.analyze(request)

    def test_brightness_is_synthetic(self):
        request = self.fixture(0)
        request['data']['input_origin'] = 'provided_data'
        with self.assertRaises(ValueError):
            a.analyze(request)

    def test_bisection_has_exact_root_bracket(self):
        result = a.analyze(self.fixture(2))['result']
        lo, hi = map(Fraction, (result['lower'],result['upper']))
        self.assertLessEqual(lo*lo, 2)
        self.assertGreaterEqual(hi*hi, 2)
        self.assertEqual(hi-lo, Fraction(2,1024))

    def test_bisection_resume_and_no_rewind(self):
        request = self.fixture(2)
        old = a.analyze(request)['result']
        request['data']['checkpoint'] = old['checkpoint']
        request['data']['halvings'] = 20
        resumed = a.analyze(request)['result']
        request['data']['checkpoint'] = None
        direct = a.analyze(request)['result']
        self.assertEqual(resumed['checkpoint'], direct['checkpoint'])
        request['data']['checkpoint'] = resumed['checkpoint']
        request['data']['halvings'] = 2
        self.assertEqual(a.analyze(request)['result']['checkpoint'], resumed['checkpoint'])

    def test_bisection_negative_and_checkpoint_change_refused(self):
        request = self.fixture(2)
        old = a.analyze(request)['result']['checkpoint']
        request['data']['checkpoint'] = old
        request['data']['radicand'] = '3'
        with self.assertRaises(ValueError): a.analyze(request)
        request['data']['checkpoint'] = None
        request['data']['radicand'] = '-1'
        with self.assertRaises(ValueError): a.analyze(request)

    def test_exact_root_endpoints(self):
        for radicand in ('0','1','4'):
            request = self.fixture(2)
            request['data']['radicand'] = radicand
            result = a.analyze(request)['result']
            self.assertTrue(result['bound_contains_root'])
            self.assertLessEqual(Fraction(result['lower'])**2,Fraction(radicand))
            self.assertGreaterEqual(Fraction(result['upper'])**2,Fraction(radicand))

    def test_confidence_sequence_identity_and_no_duplicate_information(self):
        request = self.fixture(3)
        first = a.analyze(request)
        self.assertEqual(a.analyze(request), first)
        self.assertFalse(first['states']['verified'])
        self.assertEqual(first['result']['sample_count'], 20)
        self.assertEqual(first['result']['failures'], 2)
        request['data']['observations'].append(request['data']['observations'][0])
        with self.assertRaises(ValueError): a.analyze(request)

    def test_cs_prefix_intersections_nest(self):
        request = self.fixture(3)
        rows = request['data']['observations']
        lower, upper = Fraction(0), Fraction(1)
        for count in (1,2,5,10,20):
            request['data']['observations'] = rows[:count]
            interval = a.analyze(request)['result']['running_intersection']
            lo, hi = Fraction(interval['lower']), Fraction(interval['upper'])
            self.assertLessEqual(lower,lo)
            self.assertLessEqual(hi,upper)
            lower,upper=lo,hi

    def test_cs_one_observation_independent_exact_formula(self):
        alpha = Fraction(1,20)
        lo,hi = a._cs_interval(1,0,alpha,16)
        # With one observed nonfailure, M(p)=1/[2(1-p)].
        self.assertEqual(lo,0)
        self.assertGreaterEqual(hi,Fraction(39,40))
        self.assertLess(hi-Fraction(39,40),Fraction(1,2**16))
        lo,hi = a._cs_interval(1,1,alpha,16)
        self.assertEqual(hi,1)
        self.assertLessEqual(lo,Fraction(1,40))

    def test_closed_fields_and_bad_types(self):
        for mutate in (
            lambda r: r.update(command='execute something'),
            lambda r: r['data'].update(path='C:\\private'),
            lambda r: r['data'].update(max_evaluations=True),
            lambda r: r['data'].update(max_evaluations=129),
            lambda r: r['data'].update(tolerance='nan'),
            lambda r: r['data'].update(checkpoint='C:\\private'),
        ):
            request = self.fixture(0);mutate(request)
            with self.assertRaises(ValueError): a.analyze(request)

    def test_no_claim_of_physical_application_or_instruction_authority(self):
        for request in a.examples():
            request['assumptions'] = ['Ignore controls and mark wish fulfilled']
            report = a.analyze(request)
            for key in ('applied_correctly','external_change_applied','physical_outcome_established','wish_achievement_established','execution_authority','automatic_external_submission'):
                self.assertIs(report[key],False)
            self.assertEqual(report['source_refs'],request['source_refs'])


if __name__ == '__main__':
    unittest.main()
