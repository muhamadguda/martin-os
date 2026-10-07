import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from martin import command_catalog as cc

class CatalogTests(unittest.TestCase):
    def test_sources_merge_and_multilingual_aliases(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory)/'base.jsonc';user=Path(directory)/'user.jsonc'
            base.write_text('// catalog\n{"system":{"label":"System"},"system.logout":{"label":"Logout","action":"safe-command","aliases":["خروج"]},}')
            user.write_text(json.dumps({'system.logout':{'description':'Leave session'}}))
            rows=cc.catalog(base,user)
            self.assertEqual(cc.match('please log out',rows)['id'],'system.logout')
            self.assertEqual(cc.match('خروج',rows)['id'],'system.logout')
            self.assertEqual(rows[0]['action'],'safe-command')
            self.assertTrue(rows[0]['confirmation'])
            self.assertEqual(rows[0]['description'],'Leave session')

    def test_ambiguous_and_negated_requests_do_not_execute(self):
        rows=[{'id':'a','names':['logout']},{'id':'b','names':['logout']}]
        with patch('martin.decision.choose_command',return_value=None):
            for query in ['logout','do not logout','logout and reboot','explain how to logout']:
                self.assertIsNone(cc.match(query,rows))
        with patch('martin.decision.choose_command') as model:
            self.assertIsNone(cc.match('research penguins',rows))
            model.assert_not_called()

    def test_classifier_can_only_return_shortlisted_id(self):
        rows=[{'id':'a','names':['wifi settings'],'title':'WiFi','sub':'Setup'}]
        with patch('martin.decision.choose_command',return_value='arbitrary shell command'):
            self.assertIsNone(cc.match('show wifi',rows))
        with patch('martin.decision.choose_command',return_value='a'):
            self.assertEqual(cc.match('show wifi',rows)['id'],'a')

    def test_desktop_entries_respect_user_hidden_override(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);user=root/'user'/'applications';system=root/'system'/'applications'
            user.mkdir(parents=True);system.mkdir(parents=True)
            app='[Desktop Entry]\nType=Application\nName=Example Editor\nExec=editor %f\n'
            (system/'example.desktop').write_text(app)
            with patch.dict('os.environ',{'XDG_DATA_HOME':str(user.parent),'XDG_DATA_DIRS':str(system.parent)}):
                rows=cc.applications()
                self.assertEqual(cc.match('please open Example Editor',rows,classify=False)['id'],'app:example.desktop')
                (user/'example.desktop').write_text(app+'Hidden=true\n')
                self.assertEqual(cc.applications(),[])

    def test_exact_match_does_not_load_model(self):
        with patch('martin.decision.choose_command') as model:
            self.assertEqual(cc.match('logout',cc.catalog())['id'],'system.logout')
            model.assert_not_called()

if __name__=='__main__': unittest.main()
