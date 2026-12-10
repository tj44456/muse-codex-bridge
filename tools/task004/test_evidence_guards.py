"""Evidence-overwrite refusal checks; no production inspection or full suites."""
import ast
from contextlib import redirect_stderr
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location('task004_guard_'+name, HERE/(name+'.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class EvidenceGuards(unittest.TestCase):
    def test_existing_evidence_refused_before_fixture_creation(self):
        module = load('run_isolated_checks')
        with tempfile.TemporaryDirectory(prefix='task004-evidence-guard-') as name:
            base = Path(name)
            evidence = base/'existing-evidence'
            evidence.mkdir()
            sentinel = evidence/'prior-result.txt'
            original = b'Prior accepted evidence. Preserve exactly.\n'
            sentinel.write_bytes(original)
            fixtures = base/'must-not-be-created'
            argv = ['run_isolated_checks.py','--fixture-parent',str(fixtures),'--evidence',str(evidence)]
            with patch.object(sys,'argv',argv), redirect_stderr(io.StringIO()) as stderr:
                with patch.object(module.shutil,'copyfile',side_effect=AssertionError('Fixture copy must not start')) as copies:
                    with patch.object(module.subprocess,'run',side_effect=AssertionError('Suite must not start')) as runs:
                        with self.assertRaises(SystemExit) as caught:
                            module.main()
            self.assertEqual(caught.exception.code,2)
            self.assertIn('Evidence destination already exists',stderr.getvalue())
            self.assertFalse(fixtures.exists())
            self.assertEqual(copies.call_count,0)
            self.assertEqual(runs.call_count,0)
            self.assertEqual(sentinel.read_bytes(),original)
            self.assertEqual(list(evidence.iterdir()),[sentinel])

    def test_existing_health_report_refused_before_inspection(self):
        module = load('inspect_health')
        with tempfile.TemporaryDirectory(prefix='task004-report-guard-') as name:
            target = Path(name)/'existing-report.json'
            original = b'{"prior":"preserve this evidence exactly"}\n'
            target.write_bytes(original)
            argv = ['inspect_health.py','--save',str(target)]
            with patch.object(sys,'argv',argv), redirect_stderr(io.StringIO()) as stderr:
                # The clock read is the first step after destination admission.
                # Its failure would expose accidental progress into inspection.
                with patch.object(module.time,'time',side_effect=AssertionError('Inspection must not start')) as started:
                    with patch.object(module.sqlite3,'connect',side_effect=AssertionError('No database reads')) as db:
                        with patch.object(module.subprocess,'run',side_effect=AssertionError('No status subprocess')) as runs:
                            with self.assertRaises(SystemExit) as caught:
                                module.main()
            self.assertEqual(caught.exception.code,2)
            self.assertIn('Report destination already exists',stderr.getvalue())
            self.assertEqual(started.call_count,0)
            self.assertEqual(db.call_count,0)
            self.assertEqual(runs.call_count,0)
            self.assertEqual(target.read_bytes(),original)

    def test_all_task_scripts_parse(self):
        paths = list(HERE.glob('*.py'))
        self.assertGreaterEqual(len(paths),5)
        for path in paths:
            with self.subTest(name=path.name):
                ast.parse(path.read_bytes(),filename=path.name)


if __name__ == '__main__':unittest.main(verbosity=2)
