"""One-use audio reviews expire on server/port/link changes and never auto-apply."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from martin.audio_patchbay import handle
OUT=dict(id=10,serial='20',nodeSerial='30',direction='out',name='output',device='Source',channel='MONO')
IN=dict(id=11,serial='21',nodeSerial='31',direction='in',name='input',device='Sink',channel='MONO')
LINK=dict(id=12,serial='22',output=10,input=11,state='paused')
def graph(links=None,server=1,ports=None):return dict(ports=ports or [OUT,IN],links=links or [],server=server)
class Patchbay(unittest.TestCase):
    def test_review_apply_disconnect(self):
        with tempfile.TemporaryDirectory() as tmp,patch('pathlib.Path.home',return_value=Path(tmp)),patch('martin.audio_patchbay.graph',return_value=graph()) as snapshot,patch('martin.audio_patchbay.subprocess.run',return_value=SimpleNamespace(returncode=0)) as execute:
            plan=handle({'action':'preview','output':'20','input':'21'});execute.assert_not_called()
            snapshot.side_effect=[graph(),graph([LINK])]
            self.assertTrue(handle({'action':'apply','token':plan['token']})['ok']);self.assertEqual(execute.call_args.args[0],['pw-link','10','11'])
            snapshot.side_effect=None;snapshot.return_value=graph([LINK]);plan=handle({'action':'preview','mode':'disconnect','link':'22'})
            snapshot.side_effect=[graph([LINK]),graph()];self.assertTrue(handle({'action':'apply','token':plan['token']})['ok']);self.assertEqual(execute.call_args.args[0],['pw-link','-d','12'])
            snapshot.side_effect=None;snapshot.return_value=graph()
            with self.assertRaises(FileNotFoundError):handle({'action':'apply','token':plan['token']})
    def test_stale_restarted_expired_and_duplicate(self):
        for change in ['server','port','expiry','duplicate']:
            with self.subTest(change=change),tempfile.TemporaryDirectory() as tmp,patch('pathlib.Path.home',return_value=Path(tmp)),patch('martin.audio_patchbay.graph',return_value=graph()) as snapshot,patch('martin.audio_patchbay.subprocess.run') as execute:
                plan=handle({'action':'preview','output':'20','input':'21'})
                if change=='server':snapshot.return_value=graph(server=2)
                if change=='port':snapshot.return_value=graph(ports=[dict(OUT,nodeSerial='changed'),IN])
                if change=='duplicate':snapshot.return_value=graph([LINK])
                with patch('martin.audio_patchbay.time.time',return_value=plan['review']['created']+(121 if change=='expiry' else 1)):
                    with self.assertRaises(ValueError):handle({'action':'apply','token':plan['token']})
                execute.assert_not_called()
    def test_invalid_selection_and_link(self):
        with tempfile.TemporaryDirectory() as tmp,patch('pathlib.Path.home',return_value=Path(tmp)),patch('martin.audio_patchbay.graph',return_value=graph()):
            with self.assertRaises(ValueError):handle({'action':'preview','output':'21','input':'20'})
            with self.assertRaises(ValueError):handle({'action':'preview','mode':'disconnect','link':'missing'})
if __name__=='__main__':unittest.main()
