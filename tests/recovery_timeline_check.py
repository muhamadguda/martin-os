from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from martin import recovery_timeline as R
from martin import file_operations as F
class Checks(unittest.TestCase):
    def test_receipts_service_transitions_and_read_only_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'original.txt';source.write_text('preserve');dest=root/'out';dest.mkdir()
            receipt=F.handle(dict(action='apply',token=F.handle(dict(action='preview',paths=[str(source)],operation='copy',destination=str(dest)),root/'file-operations')['token']),root/'file-operations')['receipt']
            with patch.object(R,'failed_units',return_value=['qa.service']):
                report=R.handle(root,[]);file=next(r for r in report['rows'] if r['kind']=='Files');self.assertEqual(file['ref'],receipt['id']);self.assertEqual(file['action'],'fileUndo')
                self.assertEqual(len([r for r in report['rows'] if r['kind']=='Services']),1)
                self.assertEqual(len(R.handle(root,[])['rows']),2)
            with patch.object(R,'failed_units',return_value=[]):
                report=R.handle(root,[]);self.assertEqual(len([r for r in report['rows'] if r['kind']=='Services']),2)
            self.assertEqual(source.read_text(),'preserve');self.assertEqual((dest/source.name).read_text(),'preserve')
    def test_partial_sources_and_no_backup_claim(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(R,'failed_units',side_effect=ValueError('unavailable')):
            root=Path(tmp);(root/'display-trial.json').write_text('invalid')
            r=R.handle(root,[]);self.assertTrue(r['ok']);self.assertEqual(len(r['warnings']),2);self.assertIn('not a full system backup',r['text'])
if __name__=='__main__':unittest.main()
