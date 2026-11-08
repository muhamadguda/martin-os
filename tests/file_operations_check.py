"""Real filesystem review, non-overwrite, transfer and reversal checks."""
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from martin import file_operations as F

class Operations(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.env=patch.dict(os.environ,HOME=str(self.root));self.env.start();self.addCleanup(self.env.stop)
        self.source=self.root/'source';self.source.mkdir();self.target=self.root/'target';self.target.mkdir()
        self.a=self.source/'A.txt';self.b=self.source/'B.txt';self.a.write_text('first');self.b.write_text('second')
    def review(self,mode='copy',**kw):return F.reviewed(dict(mode=mode,urls=[self.a.as_uri(),self.b.as_uri()],destination=str(self.target),**kw))
    def execute(self,value,undo=False):F.run_job(value['id'],undo);return F.read(value['id'])
    def test_review_does_not_modify_any_files(self):
        v=self.review();self.assertTrue(v['canApply']);self.assertEqual(list(self.target.iterdir()),[]);self.assertTrue(self.a.exists());self.assertEqual(len(v['rows']),2)
    def test_copy_and_undo_preserve_originals(self):
        v=self.execute(self.review());self.assertEqual(v['state'],'complete');self.assertEqual((self.target/'A.txt').read_text(),'first');self.assertTrue(self.a.exists())
        v=self.execute(v,True);self.assertEqual(v['state'],'undone');self.assertEqual(list(self.target.iterdir()),[]);self.assertEqual(self.a.read_text(),'first')
    def test_move_and_undo_restore_original_paths(self):
        v=self.execute(self.review('move'));self.assertFalse(self.a.exists());self.assertEqual((self.target/'A.txt').read_text(),'first')
        v=self.execute(v,True);self.assertEqual(v['state'],'undone');self.assertEqual(self.a.read_text(),'first');self.assertEqual(list(self.target.iterdir()),[])
    def test_rename_pattern_and_undo(self):
        v=self.execute(self.review('rename',pattern='{n}-{stem}{ext}'));self.assertEqual((self.source/'001-A.txt').read_text(),'first');self.assertFalse(self.a.exists())
        self.execute(v,True);self.assertEqual(self.a.read_text(),'first')
    def test_conflicts_block_or_are_explicitly_skipped(self):
        (self.target/'A.txt').write_text('existing');v=self.review();self.assertFalse(v['canApply'])
        v=self.execute(self.review(skip=True));self.assertEqual(v['state'],'complete');self.assertEqual(len(v['entries']),1);self.assertEqual((self.target/'A.txt').read_text(),'existing')
    def test_source_or_target_changes_prevent_any_transfer(self):
        v=self.review();self.a.write_text('edited');v=self.execute(v);self.assertEqual(v['state'],'failed');self.assertEqual(list(self.target.iterdir()),[])
        v=self.review();(self.target/'B.txt').write_text('appeared');v=self.execute(v);self.assertEqual(v['state'],'failed');self.assertFalse((self.target/'A.txt').exists())
    def test_undo_preserves_edited_targets_and_occupied_originals(self):
        v=self.execute(self.review());(self.target/'B.txt').write_text('edited');v=self.execute(v,True);self.assertEqual(v['state'],'failed');self.assertEqual((self.target/'B.txt').read_text(),'edited')
        for p in self.target.iterdir():p.unlink()
        v=self.execute(self.review('move'));self.b.write_text('new source');v=self.execute(v,True);self.assertEqual(v['state'],'failed');self.assertEqual(self.b.read_text(),'new source');self.assertTrue((self.target/'B.txt').exists())
    def test_duplicate_names_symlinks_and_folders_are_reviewed_as_blocked(self):
        v=self.review(pattern='same.txt');self.assertFalse(v['canApply'])
        link=self.source/'link';link.symlink_to(self.a);v=F.reviewed(dict(mode='copy',urls=[link.as_uri(),self.source.as_uri()],destination=str(self.target)))
        self.assertFalse(v['canApply']);self.assertTrue(all(r['state']=='blocked' for r in v['rows']))
    def test_cancel_keeps_originals_and_cleans_temporary_output(self):
        v=self.review('move');(F.folder()/(v['id']+'.cancel')).touch();v=self.execute(v);self.assertEqual(v['state'],'canceled');self.assertTrue(self.a.exists());self.assertEqual(list(self.target.iterdir()),[])
    def test_detached_worker_completes_and_receipt_can_be_reloaded(self):
        v=self.review();F.handle(dict(action='apply',id=v['id']))
        for _ in range(100):
            v=F.read(v['id'])
            if not v['running']:break
            time.sleep(.05)
        self.assertEqual(v['state'],'complete');self.assertEqual(len(F.handle(dict(action='recent'))['operation']['entries']),2)

if __name__=='__main__':unittest.main()
