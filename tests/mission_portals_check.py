"""Read-only portal bounds, Unicode, unavailable entries, and external open."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from martin.mission_portals import handle

class Portals(unittest.TestCase):
    def test_browse_and_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'مرحبا #1.txt').write_text('original');(root/'Child').mkdir();(root/'.hidden').write_text('private');(root/'link').symlink_to('/etc')
            result=handle({'root':str(root)})
            self.assertEqual(result['entries'][0]['kind'],'folder')
            self.assertEqual(next(e for e in result['entries'] if e['name']=='link')['kind'],'unavailable')
            self.assertTrue(next(e for e in result['entries'] if e['name']=='.hidden')['hidden'])
            with self.assertRaises(ValueError):handle({'root':str(root),'path':'/etc'})
            with self.assertRaises(OSError):handle({'root':str(root),'path':str(root/'link')})
            self.assertEqual((root/'مرحبا #1.txt').read_text(),'original')
    def test_limit_and_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for i in range(202):(root/str(i)).write_text('x')
            result=handle({'root':str(root)});self.assertTrue(result['truncated']);self.assertEqual(len(result['entries']),200)
            with patch('martin.mission_portals.subprocess.Popen') as launch:
                handle({'action':'open','root':str(root),'path':str(root/'1')})
                self.assertEqual(launch.call_args.args[0],['xdg-open',str(root/'1')])
            (root/'link').symlink_to(root/'1')
            with self.assertRaises(ValueError):handle({'action':'open','root':str(root),'path':str(root/'link')})

if __name__=='__main__':unittest.main()
