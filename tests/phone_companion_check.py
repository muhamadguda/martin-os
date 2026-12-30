import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from martin import phone_companion as P
from martin import remote
class Checks(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.store=remote.Store(self.root/'store');self.state='active';self.effects=[]
        def service(action=None):
            if action:self.effects.append(action);self.state='active' if action=='start' else 'inactive'
            return self.state
        self.mock=patch.object(P,'service',side_effect=service);self.mock.start()
    def tearDown(self):self.mock.stop();self.tmp.cleanup()
    def call(self,**r):return P.handle(r,self.root/'reviews',self.store)
    def test_pair_redeem_revocation_and_secret_separation(self):
        with patch.object(P,'origin',return_value='https://192.0.2.1:47801'):
            link=self.call(action='pair');code=link['url'].split('#pair=')[1].split('&fp=')[0];token=self.store.redeem(code,'QA phone');self.assertTrue(self.store.valid(token))
            listed=json.dumps(self.call(action='list'));self.assertNotIn(token,listed);self.assertNotIn('hash',listed)
            p=self.call(action='preview',mode='revoke',name='QA phone');self.assertTrue(self.store.valid(token));self.assertNotIn('hash',json.dumps(p))
            self.call(action='apply',token=p['token']);self.assertFalse(self.store.valid(token))
            with self.assertRaises(FileNotFoundError):self.call(action='apply',token=p['token'])
    def test_start_stop_explicit_and_stale_service(self):
        self.state='inactive';p=self.call(action='preview',mode='start');self.assertFalse(self.effects)
        self.call(action='apply',token=p['token']);self.assertEqual(self.effects,['start'])
        p=self.call(action='preview',mode='stop');self.state='failed'
        with self.assertRaises(ValueError):self.call(action='apply',token=p['token'])
        self.assertEqual(self.effects,['start'])
    def test_pair_offline_and_cancel(self):
        self.state='inactive'
        with self.assertRaises(ValueError):self.call(action='pair')
        self.state='active'
        with patch.object(P,'origin',return_value='https://192.0.2.1'):
            p=self.call(action='pair');self.call(action='cancelPairs')
            with self.assertRaises(PermissionError):self.store.redeem(p['url'].split('#pair=')[1].split('&fp=')[0],'Phone')
    def test_expired_and_changed_device_refused(self):
        code=self.store.pair_code();self.store.redeem(code,'Phone');p=self.call(action='preview',mode='revoke',name='Phone')
        with patch.object(P.time,'time',return_value=P.time.time()+121):
            with self.assertRaises(ValueError):self.call(action='apply',token=p['token'])
        p=self.call(action='preview',mode='revoke',name='Phone')
        with self.store.transaction() as data:data['devices']['Phone']['hash']='replacement'
        with self.assertRaises(ValueError):self.call(action='apply',token=p['token'])
if __name__=='__main__':unittest.main()
