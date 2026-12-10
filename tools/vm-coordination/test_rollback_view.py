import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import rollback_desk_view as restore


class RollbackTests(unittest.TestCase):
    def setup_tree(self, root):
        records=[]
        for name in ('exchange_cli.py','exchange_app.py'):
            p=root/name;p.write_bytes(b'new version')
            (root/('before-'+name)).write_bytes(b'old version')
            records.append({'path':str(p),'before_sha256':hashlib.sha256(b'old version').hexdigest(),'after_sha256':hashlib.sha256(b'new version').hexdigest()})
        (root/'Installed-resource-view.json').write_text(json.dumps({'files':records}))

    def test_only_recorded_entrypoints_restored(self):
        with tempfile.TemporaryDirectory(prefix='resource-rollback-test-') as directory:
            root=Path(directory);self.setup_tree(root)
            (root/'keep.sqlite3').write_bytes(b'receipts')
            with patch.object(restore,'EVIDENCE',root):result=restore.rollback()
            self.assertEqual((root/'exchange_cli.py').read_bytes(),b'old version')
            self.assertEqual((root/'exchange_app.py').read_bytes(),b'old version')
            self.assertEqual((root/'keep.sqlite3').read_bytes(),b'receipts')
            self.assertTrue(result['data_and_helpers_preserved'])

    def test_concurrent_change_is_preserved_before_any_restore(self):
        with tempfile.TemporaryDirectory(prefix='resource-rollback-test-') as directory:
            root=Path(directory);self.setup_tree(root)
            (root/'exchange_app.py').write_bytes(b'newer work')
            with patch.object(restore,'EVIDENCE',root),self.assertRaises(ValueError):restore.rollback()
            self.assertEqual((root/'exchange_cli.py').read_bytes(),b'new version')
            self.assertEqual((root/'exchange_app.py').read_bytes(),b'newer work')

    def test_changed_backup_not_restored(self):
        with tempfile.TemporaryDirectory(prefix='resource-rollback-test-') as directory:
            root=Path(directory);self.setup_tree(root)
            (root/'before-exchange_cli.py').write_bytes(b'bad backup')
            with patch.object(restore,'EVIDENCE',root),self.assertRaises(ValueError):restore.rollback()
            self.assertEqual((root/'exchange_cli.py').read_bytes(),b'new version')


if __name__=='__main__':unittest.main()
