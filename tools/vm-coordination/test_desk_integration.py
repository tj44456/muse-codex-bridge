import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import vm_view

APP = Path(r'F:\logic-theorist\execution-kiosk-agents\mutual-coordination-20261210')
STAGE = Path(__file__).parent / 'desk-update'
sys.path.insert(0, str(APP))


def module(name, file):
    spec = importlib.util.spec_from_file_location(name, file)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


class IntegrationTests(unittest.TestCase):
    def test_resource_command_does_not_create_queue_components(self):
        cli=module('_vm_cli_test',STAGE/'exchange_cli.py')
        with patch.object(cli,'components',side_effect=AssertionError('queue accessed')), patch.object(vm_view,'read_vm_resources',return_value={'status':'partial'}) as read:
            self.assertEqual(cli.run(SimpleNamespace(command='resources')),{'status':'partial'})
            read.assert_called_once_with()

    def test_resource_button_uses_background_read_only_compact_view(self):
        ui=module('_vm_ui_test',STAGE/'exchange_app.py')
        view=ui.Window.__new__(ui.Window)
        calls=[]
        view.background=lambda fn:calls.append(fn())
        with patch.object(vm_view,'read_vm_resources',return_value={'status':'available'}) as read:
            view.resources()
            read.assert_called_once_with(compact=True)
        self.assertEqual(calls,[{'status':'available'}])

    def test_new_command_retains_pause_command(self):
        cli=module('_vm_cli_parse',STAGE/'exchange_cli.py')
        self.assertEqual(cli.parser().parse_args(['resources']).command,'resources')
        self.assertEqual(cli.parser().parse_args(['pause']).command,'pause')


if __name__=='__main__':unittest.main()
