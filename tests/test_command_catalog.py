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

    def test_startup_reports_real_exit_and_unavailability(self):
        success = dict(id='qa.success', title='Success', action='true')
        failure = dict(id='qa.failure', title='Failure', action='false')
        unavailable = dict(id='qa.unavailable', title='Unavailable', action='true', when='false')
        self.assertEqual(cc.run_report(success['id'], [success])['state'], 'completed')
        failed = cc.run_report(failure['id'], [failure])
        self.assertFalse(failed['ok'])
        self.assertEqual(failed['exitCode'], 1)
        self.assertEqual(cc.run_report(unavailable['id'], [unavailable])['state'], 'unavailable')
        self.assertFalse(cc.run_report('arbitrary shell text', [success])['ok'])
        with patch.dict('os.environ', {'MARTIN_OS_TEST':'1'}):
            self.assertFalse(cc.run_report('system.logout', [dict(id='system.logout',title='Logout',action='false')])['ok'])

    def test_exact_match_does_not_load_model(self):
        with patch('martin.decision.choose_command') as model:
            self.assertEqual(cc.match('logout',cc.catalog())['id'],'system.logout')
            model.assert_not_called()

class LaunchTests(unittest.TestCase):
    def test_windows_names(self):
        from martin import host
        apps=[{'title':t,'action':'menu:'+t} for t in ('Google Chrome','Chrome Remote Desktop','Windows FireWall Off','Windows FireWall On','Mystify','Mystify for YouTube Music')]
        short=lambda n: r'C:\chrome.exe' if n=='chrome' else None
        def run(*argv):
            with patch.object(host,'WINDOWS',True),patch.object(host.shutil,'which',return_value=None),patch.object(host,'_short_name',short),\
                 patch.object(cc,'applications',return_value=apps),patch.object(host.subprocess,'Popen') as popen,patch.object(host.os,'startfile',create=True) as menu:
                host.launch(list(argv))
                return popen.call_args[0][0] if popen.called else menu.call_args[0][0]
        self.assertEqual(run('chrome'),[r'C:\chrome.exe'])
        self.assertEqual(run('chrome','https://example.com'),[r'C:\chrome.exe','https://example.com'])
        self.assertEqual(run('google'),'menu:Google Chrome')
        self.assertEqual(run('mystify'),'menu:Mystify')
        with self.assertRaisesRegex(FileNotFoundError,'FireWall Off, Windows FireWall On'): run('windows','firewall')
        for nothing in ('nonsense','?'):
            with self.assertRaisesRegex(FileNotFoundError,'no program'): run(nothing)


if __name__=='__main__': unittest.main()
