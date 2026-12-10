import copy
import unittest
from vm_view import read_vm_resources


class ViewTests(unittest.TestCase):
    def fixture(self):
        return {'status': 'partial', 'routes': [{}] * 38, 'ram': {'configured_ceiling_mib': 637050000000},
                'inference': {'symbolic_math': {'status':'guest_preview_incomplete', 'execution_stage':'guest_local', 'plan': {'context_tokens':1024}}},
                'training':{}, 'calculator':None, 'limitations':['preview only']}

    def test_passes_observation_without_queue_or_settings_interface(self):
        calls=[]
        sample={'available_mib': 30000}
        value=self.fixture()
        def report(**kwargs):
            calls.append(kwargs)
            return copy.deepcopy(value)
        actual=read_vm_resources(observer=lambda:{'status':'observed','snapshot':sample},reporter=report)
        self.assertEqual(calls,[{'guest_sample':sample}])
        self.assertFalse(actual['coordination']['queue_mutations'])
        self.assertFalse(actual['coordination']['normal_model_board_tools_installed'])
        self.assertEqual(actual['ram']['configured_ceiling_mib'],637050000000)

    def test_unavailable_guest_stays_unavailable(self):
        def report(**kwargs):
            self.assertIsNone(kwargs['guest_sample'])
            return self.fixture()
        actual=read_vm_resources(observer=lambda:{'status':'not_running','snapshot':None},reporter=report,compact=True)
        self.assertEqual(actual['guest_observation']['status'],'not_running')
        self.assertEqual(actual['supported_selection_count'],38)
        self.assertEqual(actual['inference']['symbolic_math']['context_tokens'],'not a generative model setting')

    def test_failure_not_marked_ready(self):
        def fail(): raise ValueError('telemetry failure')
        with self.assertRaises(ValueError):
            read_vm_resources(observer=fail,reporter=lambda **_:self.fixture())


if __name__=='__main__': unittest.main()
