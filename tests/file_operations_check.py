"""Real file effects, stale review refusal, collision preservation and guarded undo."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from martin import file_operations as F


class Checks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.root = self.home / 'state'
        self.source = self.home / 'source';self.source.mkdir()
        self.dest = self.home / 'dest';self.dest.mkdir()
        self.a = self.source / 'One #1.txt';self.a.write_text('مرحبا original')
        self.b = self.source / 'Two.txt';self.b.write_text('second')

    def tearDown(self):
        self.temp.cleanup()

    def call(self, **request):
        return F.handle(request, self.root)

    def preview(self, operation='copy', paths=None, **kw):
        return self.call(action='preview', operation=operation, paths=paths or [str(self.a), str(self.b)], destination=str(self.dest), **kw)

    def test_copy_review_and_one_use_guarded_undo(self):
        p = self.preview();self.assertTrue(p['token'])
        self.assertFalse(list(self.dest.iterdir()))
        r = self.call(action='apply', token=p['token']);self.assertTrue(r['ok'])
        self.assertEqual((self.dest/self.a.name).read_text(), self.a.read_text())
        with self.assertRaises(FileNotFoundError):self.call(action='apply', token=p['token'])
        u = self.call(action='undoPreview', receipt=r['receipt']['id'])
        self.assertTrue(u['token']);self.assertTrue((self.dest/self.a.name).exists())
        self.call(action='apply', token=u['token'])
        self.assertFalse(list(self.dest.iterdir()));self.assertEqual(self.a.read_text(), 'مرحبا original')
        with self.assertRaises(ValueError):self.call(action='undoPreview', receipt=r['receipt']['id'])

    def test_move_and_prefix_rename_round_trip(self):
        for operation, kw in [('move', {}), ('rename', dict(prefix='Reviewed '))]:
            p = self.preview(operation, **kw);r = self.call(action='apply', token=p['token'])
            self.assertFalse(self.a.exists());self.assertFalse(self.b.exists())
            u = self.call(action='undoPreview', receipt=r['receipt']['id'])
            self.call(action='apply', token=u['token'])
            self.assertEqual(self.a.read_text(), 'مرحبا original');self.assertEqual(self.b.read_text(), 'second')

    def test_stale_source_and_new_destination_refuse_all_effects(self):
        p = self.preview();self.a.write_text('independent edit')
        with self.assertRaises(ValueError):self.call(action='apply', token=p['token'])
        self.assertFalse(list(self.dest.iterdir()))
        p = self.preview();(self.dest/self.b.name).write_text('keep destination')
        with self.assertRaises(ValueError):self.call(action='apply', token=p['token'])
        self.assertFalse((self.dest/self.a.name).exists());self.assertEqual((self.dest/self.b.name).read_text(), 'keep destination')

    def test_collision_symlinks_folders_and_duplicate_names(self):
        (self.dest/self.a.name).write_text('existing')
        self.assertFalse(self.preview()['token'])
        link=self.source/'Link.txt';link.symlink_to(self.a)
        self.assertFalse(self.preview(paths=[str(link)])['token'])
        parent=self.home/'linked';parent.symlink_to(self.source,target_is_directory=True)
        self.assertFalse(self.preview(paths=[str(parent/self.a.name)])['token'])
        self.assertFalse(self.preview(paths=[str(self.source)])['token'])
        another=self.home/'other';another.mkdir();other=another/self.b.name;other.write_text('other')
        self.assertFalse(self.preview(paths=[str(self.b),str(other)])['token'])
        self.assertEqual((self.dest/self.a.name).read_text(), 'existing')

    def test_undo_refuses_modified_copy_and_occupied_original(self):
        r=self.call(action='apply',token=self.preview()['token']);(self.dest/self.a.name).write_text('new work')
        self.assertFalse(self.call(action='undoPreview',receipt=r['receipt']['id'])['token'])
        (self.dest/self.a.name).unlink();(self.dest/self.b.name).unlink()
        r=self.call(action='apply',token=self.preview('move')['token']);self.a.write_text('replacement')
        self.assertFalse(self.call(action='undoPreview',receipt=r['receipt']['id'])['token'])
        self.assertEqual(self.a.read_text(),'replacement')

    def test_expired_and_partial_receipts_never_replay(self):
        p=self.preview()
        with patch.object(F.time,'time',return_value=F.time.time()+601):
            with self.assertRaises(ValueError):self.call(action='apply',token=p['token'])
        p=self.preview();execute=F.execute;calls=[]
        def fail_second(row):
            calls.append(row)
            if len(calls)==2:raise OSError('fixture failure')
            execute(row)
        with patch.object(F,'execute',side_effect=fail_second):r=self.call(action='apply',token=p['token'])
        self.assertFalse(r['ok']);self.assertEqual(r['receipt']['state'],'partial')
        self.assertTrue((self.dest/self.a.name).exists());self.assertFalse((self.dest/self.b.name).exists())
        u=self.call(action='undoPreview',receipt=r['receipt']['id']);self.assertEqual(len(u['rows']),1)
        self.call(action='apply',token=u['token']);self.assertFalse(list(self.dest.iterdir()))
        self.assertEqual(self.root.stat().st_mode & 0o777,0o700)
        self.assertTrue(all(p.stat().st_mode & 0o777 == 0o600 for p in self.root.glob('*.json')))


if __name__=='__main__':unittest.main()
