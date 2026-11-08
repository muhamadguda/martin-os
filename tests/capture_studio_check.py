"""Private capture history, cancellation and no-overwrite export boundaries."""
import base64
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from martin.capture_studio import handle
PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=')
class Studio(unittest.TestCase):
    def test_capture_export_history(self):
        with tempfile.TemporaryDirectory() as tmp,patch('pathlib.Path.home',return_value=Path(tmp)):
            def capture(args,**kw):os.write(kw['stdout'],PNG);return SimpleNamespace(returncode=0)
            with patch('martin.capture_studio.subprocess.run',side_effect=capture):r=handle({'action':'capture','output':'QA-1'})
            p=Path(r['item']['path']);self.assertEqual(p.stat().st_mode&0o777,0o600);self.assertEqual(p.parent.stat().st_mode&0o777,0o700)
            self.assertEqual(handle({})['items'][0]['width'],1)
            target=Path(tmp)/'export #1.png';handle({'action':'export','path':str(p),'destination':str(target)});self.assertEqual(target.read_bytes(),PNG)
            with self.assertRaises(FileExistsError):handle({'action':'export','path':str(p),'destination':str(target)})
            self.assertEqual(target.read_bytes(),PNG)
            with self.assertRaises(ValueError):handle({'action':'export','path':str(target),'destination':str(Path(tmp)/'other.png')})
            link=Path(tmp)/'link';link.symlink_to(Path(tmp),target_is_directory=True)
            with self.assertRaises(OSError):handle({'action':'export','path':str(p),'destination':str(link/'out.png')})
    def test_cancel_failure_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp,patch('pathlib.Path.home',return_value=Path(tmp)):
            with patch('martin.capture_studio.subprocess.run',return_value=SimpleNamespace(returncode=1,stdout='')):
                self.assertFalse(handle({'action':'capture','mode':'region'})['ok'])
                with self.assertRaises(ValueError):handle({'action':'capture','output':'QA-1'})
            self.assertEqual(handle({})['items'],[])
            with self.assertRaises(ValueError):handle({'action':'capture','output':''})
            root=Path(tmp)/'.local/share/martin/captures';outside=Path(tmp)/'outside.png';outside.write_bytes(PNG);(root/'capture-link.png').symlink_to(outside)
            self.assertEqual(handle({})['items'],[])
            with self.assertRaises(OSError):handle({'action':'copy','path':str(root/'capture-link.png')})
if __name__=='__main__':unittest.main()
