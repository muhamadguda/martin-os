from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from martin import precision_tools as P
class Checks(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.value=1.5
        self.z=patch.object(P,'zoom',side_effect=lambda:self.value);self.z.start();self.s=patch.object(P,'session',return_value='qa');self.s.start()
        def call(*args):self.value=float(args[-1]);return 'ok'
        self.c=patch.object(P.W,'call',side_effect=call);self.c.start()
    def tearDown(self):self.c.stop();self.s.stop();self.z.stop();self.tmp.cleanup()
    def call(self,**r):return P.handle(r,self.root)
    def test_exact_return_after_multiple_changes(self):
        self.call(action='set',value=2);self.call(action='set',value=3);self.assertEqual(self.call()['before'],1.5)
        self.call(action='restore');self.assertEqual(self.value,1.5);self.assertFalse(self.call()['canRestore'])
    def test_external_changes_and_new_session(self):
        self.call(action='set',value=2);self.value=1
        with self.assertRaises(ValueError):self.call(action='restore')
        self.call(action='set',value=3);self.assertEqual(self.call()['before'],1)
        with patch.object(P,'session',return_value='other'):
            with self.assertRaises(ValueError):self.call(action='restore')
    def test_invalid_values(self):
        for value in [True,0,10,'2']:
            with self.assertRaises(ValueError):self.call(action='set',value=value)
if __name__=='__main__':unittest.main()
