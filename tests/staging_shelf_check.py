"""Persistent reference safety and collection behavior, without desktop changes."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from platform_help import home_env
from martin import staging_shelf as S

class Shelf(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.file=self.root/'A file #1.txt';self.file.write_text('original')
        self.env=patch.dict(os.environ,home_env(self.root));self.env.start();self.addCleanup(self.env.stop)
    def request(self,action,**kw):
        state=S.handle({});return S.handle(dict(action=action,version=state['version'],**kw))
    def test_stage_deduplicate_persist_remove_without_touching_original(self):
        r=self.request('stage',urls=[self.file.as_uri(),self.file.as_uri()]);self.assertEqual(len(r['items']),1)
        self.assertEqual(r['items'][0]['uri'],self.file.as_uri());self.assertTrue(S.handle({})['items'][0]['available'])
        self.request('remove',ids=[r['items'][0]['id']]);self.assertEqual(S.handle({})['items'],[]);self.assertEqual(self.file.read_text(),'original')
    def test_batch_is_atomic_for_nonlocal_and_missing_paths(self):
        for other in ['https://example.com/a','file://remote/a',(self.root/'missing').as_uri()]:
            with self.assertRaises((ValueError,OSError)):self.request('stage',urls=[self.file.as_uri(),other])
            self.assertEqual(S.handle({})['items'],[])
    def test_group_delete_returns_refs_and_deduplicates(self):
        self.request('stage',urls=[self.file.as_uri()]);r=self.request('create',name='Project');g=r['groups'][-1]['id']
        self.request('stage',urls=[self.file.as_uri()],group=g);r=self.request('deleteGroup',group=g)
        self.assertEqual(len(r['items']),1);self.assertEqual(r['items'][0]['group'],'inbox')
    def test_missing_file_reference_survives(self):
        self.request('stage',urls=[self.file.as_uri()]);self.file.unlink();r=S.handle({})
        self.assertEqual(len(r['items']),1);self.assertFalse(r['items'][0]['available'])
    def test_version_guard_and_special_files(self):
        r=self.request('create',name='Project')
        with self.assertRaises(ValueError):S.handle(dict(action='rail',version='missing',enabled=False))
        if not hasattr(os,'mkfifo'):return
        pipe=self.root/'fifo';os.mkfifo(pipe)
        with self.assertRaises(ValueError):self.request('stage',urls=[pipe.as_uri()])
    def test_move_reference_preserves_source_and_collection_is_unique(self):
        r=self.request('stage',urls=[self.file.as_uri()]);item=r['items'][0]['id'];r=self.request('create',name='Work');g=r['groups'][-1]['id']
        r=self.request('move',ids=[item],group=g);self.assertEqual(r['items'][0]['group'],g);self.assertEqual(self.file.read_text(),'original')
        with self.assertRaises(ValueError):self.request('create',name='work')

if __name__=='__main__':unittest.main()
