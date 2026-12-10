"""Reviewed publication primitive on disposable source files only."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import publish as p


class PublicationRollback(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=os.environ['TASK004_FIXTURE_ROOT'])
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.target = self.root/'installed.py'
        self.candidate = self.root/'candidate.py'
        self.backup = self.root/'before.py'
        self.target.write_bytes(b'VERSION = 1\n')
        self.candidate.write_bytes(b'VERSION = 2\n')
        self.backup.write_bytes(self.target.read_bytes())
        self.jobs = self.root/'jobs.json'
        self.jobs.write_bytes(b'{"accepted":"unknown-preserve","auto_replay":false}')
        self.jobs_before = self.jobs.read_bytes()

    def test_checked_update_and_source_only_rollback_preserve_acl_and_jobs(self):
        before, after = p.sha(self.target), p.sha(self.candidate)
        acl = p.security_descriptor(self.target)
        p.host_publish(self.candidate, self.target, before, after)
        self.assertEqual(self.target.read_bytes(), self.candidate.read_bytes())
        self.assertEqual(p.security_descriptor(self.target), acl)
        # The same checked replacement primitive restores only source bytes.
        # This does not call a complete live migration/rollback orchestrator.
        p.host_publish(self.backup, self.target, after, before)
        self.assertEqual(self.target.read_bytes(), self.backup.read_bytes())
        self.assertEqual(p.security_descriptor(self.target), acl)
        self.assertEqual(self.jobs.read_bytes(), self.jobs_before)

    def test_unreviewed_source_and_stale_destination_are_rejected(self):
        before, after = p.sha(self.target), p.sha(self.candidate)
        self.candidate.write_bytes(b'UNREVIEWED = True\n')
        with self.assertRaisesRegex(ValueError, 'Source drift'):
            p.host_publish(self.candidate, self.target, before, after)
        self.assertEqual(p.sha(self.target), before)
        with self.assertRaisesRegex(ValueError, 'Target drift'):
            p.host_publish(self.backup, self.target, '0'*64, p.sha(self.backup))

    def test_race_after_temporary_copy_does_not_overwrite_owner_change(self):
        before, after = p.sha(self.target), p.sha(self.candidate)
        original = p.save
        def save(path, raw):
            original(path, raw)
            self.target.write_bytes(b'OWNER_CHANGE = True\n')
        with patch.object(p, 'save', side_effect=save):
            with self.assertRaisesRegex(ValueError, 'Target changed during copy'):
                p.host_publish(self.candidate, self.target, before, after)
        self.assertEqual(self.target.read_bytes(), b'OWNER_CHANGE = True\n')
        self.assertEqual(self.jobs.read_bytes(), self.jobs_before)
        self.assertEqual(len(list(self.root.glob('.learning-install-*.tmp'))), 1)

    def test_interruption_before_replace_preserves_original_and_temp_evidence(self):
        before, after = p.sha(self.target), p.sha(self.candidate)
        original = p.save
        class SimulatedDeath(BaseException): pass
        def save(path, raw):
            original(path, raw)
            raise SimulatedDeath()
        with patch.object(p, 'save', side_effect=save):
            with self.assertRaises(SimulatedDeath):
                p.host_publish(self.candidate, self.target, before, after)
        self.assertEqual(p.sha(self.target), before)
        pending = list(self.root.glob('.learning-install-*.tmp'))
        self.assertEqual(len(pending), 1)
        self.assertEqual(p.sha(pending[0]), after)
        self.assertEqual(self.jobs.read_bytes(), self.jobs_before)


if __name__ == '__main__': unittest.main(verbosity=2)
