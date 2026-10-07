"""Exercise bundle identity, persistence and geometry without a desktop."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from martin import window_bundles as B


def client(address='0xcafe', pid=123, at=None, size=None):
    return dict(address=address, pid=pid, initialClass='test', title='Example',
                workspace=dict(id=1, name='1'), monitor=0, at=at or [50, 80],
                size=size or [400, 250], floating=True, fullscreen=0)


class Bundles(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.clients = [client(), client('0xbeef', 124, [470, 80])]
        self.monitors = [dict(id=0, name='QA', width=1280, height=720, x=0, y=0, scale=1, activeWorkspace=dict(id=1, name='1'))]
        self.commands = []
        self.env = patch.dict('os.environ', {'HYPRLAND_INSTANCE_SIGNATURE': 'test-session'})
        self.env.start()
        self.calls = patch.object(B, 'call', self.call)
        self.calls.start()

    def tearDown(self):
        self.calls.stop(); self.env.stop(); self.temp.cleanup()

    def call(self, *args):
        if args[0] == 'clients': return json.dumps(self.clients)
        if args[0] == 'monitors': return json.dumps(self.monitors)
        self.commands.append(args)
        return 'ok\n'

    def request(self, action='list', **kw):
        listing = B.locked({'action': 'list'}, self.folder)
        return B.locked(dict(action=action, version=listing['version'], **kw), self.folder)

    def create(self):
        return self.request('save', name='Build', members=[B.identity(c) for c in self.clients])['items'][0]

    def test_identity_rejects_recycled_address(self):
        member = B.identity(self.clients[0])
        self.assertFalse(B.matches(member, dict(self.clients[0], pid=999)))
        self.assertFalse(B.matches(member, dict(self.clients[0], initialClass='other')))
        self.assertFalse(B.matches(B.identity(dict(self.clients[0], address='0xcafe;exit')), dict(self.clients[0], address='0xcafe;exit')))

    def test_session_change_expires_membership(self):
        self.create()
        with patch.dict('os.environ', {'HYPRLAND_INSTANCE_SIGNATURE': 'new-session'}):
            reply = self.request()
        self.assertEqual(reply['items'][0]['count'], 0)
        self.assertEqual(reply['items'][0]['name'], 'Build')

    def test_closed_window_pruned_and_stale_request_rejected(self):
        item = self.create()
        old = self.request()['version']
        self.clients.pop()
        reply = B.locked(dict(action='hide', id=item['id'], version=old), self.folder)
        self.assertFalse(reply['ok'])
        self.assertEqual(reply['items'][0]['count'], 1)
        self.assertEqual(self.commands, [])

    def test_duplicate_membership_rejected(self):
        self.create()
        with self.assertRaises(ValueError):
            self.request('save', name='Other', members=[B.identity(self.clients[0])])

    def test_fullscreen_hide_is_atomic(self):
        item = self.create()
        self.clients[1]['fullscreen'] = 1
        with self.assertRaises(ValueError): self.request('hide', id=item['id'])
        self.assertEqual(self.commands, [])
        self.assertEqual(self.request()['items'][0]['hidden'], {})

    def test_hide_records_each_return_workspace(self):
        self.clients[1]['workspace'] = dict(id=2, name='2')
        item = self.create()
        reply = self.request('hide', id=item['id'])
        hidden = reply['items'][0]['hidden']
        self.assertEqual(hidden['0xcafe']['workspace'], '1')
        self.assertEqual(hidden['0xbeef']['workspace'], '2')
        self.assertEqual(reply['windowSettings']['minimized']['address:0xbeef'], '2')

    def test_scaled_display_preserves_proportions(self):
        screen = dict(self.monitors[0], width=2560, height=1440, scale=2, x=1280)
        positions = B.translated(self.clients, screen)
        self.assertEqual(positions[1][1][0] - positions[0][1][0], 420)
        self.assertEqual(positions[0][2], [400, 250])
        for _, at, size in positions:
            self.assertGreaterEqual(at[0], 1280)
            self.assertLessEqual(at[0] + size[0], 2560)

    def test_selector_rejects_batch_injection(self):
        for name in ('1;exit', 'a,b', 'a\nb', 'special:hidden', ''):
            with self.assertRaises(ValueError): B.selector({'name': name})

    def test_dissolve_does_not_touch_windows(self):
        item = self.create()
        reply = self.request('delete', id=item['id'])
        self.assertEqual(reply['items'], [])
        self.assertEqual(self.commands, [])


if __name__ == '__main__':
    unittest.main()
