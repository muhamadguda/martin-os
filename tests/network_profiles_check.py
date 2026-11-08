"""Network trials use server rollback, never change anything at preview time."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch
from martin import network_profiles as N
ROW=dict(id='uuid|/device',uuid='uuid',name='QA network',kind='802-11-wireless',fingerprint='digest',path='/profile',device='/device',interface='qa0',hardware='aa',state=100,current='/old',active=False)
class Checks(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.bus=Mock();self.manager=Mock()
        self.g=dict(owner=':1.1',rows=[copy.deepcopy(ROW)],checkpoints=[])
        self.snap=patch.object(N,'snapshot',side_effect=lambda b:copy.deepcopy(self.g));self.snap.start()
        self.inter=patch.object(N.dbus,'Interface',return_value=self.manager);self.inter.start()
        def checkpoint(*args,**kwargs):self.g['checkpoints']=['/checkpoint'];return '/checkpoint'
        def activate(*args,**kwargs):self.g['rows'][0].update(active=True,current='/profile')
        def destroy(*args,**kwargs):self.g['checkpoints']=[]
        def rollback(*args,**kwargs):self.g['rows'][0].update(active=False,current='/old');return {'/device':0}
        self.manager.CheckpointCreate.side_effect=checkpoint;self.manager.ActivateConnection.side_effect=activate
        self.manager.CheckpointDestroy.side_effect=destroy;self.manager.CheckpointRollback.side_effect=rollback
    def tearDown(self):self.inter.stop();self.snap.stop();self.tmp.cleanup()
    def call(self,**r):return N.handle(r,self.bus,self.root)
    def preview(self):return self.call(action='preview',id=ROW['id'])
    def start(self):return self.call(action='apply',token=self.preview()['token'])['trial']
    def test_explicit_trial_keep_and_single_use(self):
        p=self.preview();self.manager.CheckpointCreate.assert_not_called();self.manager.ActivateConnection.assert_not_called()
        trial=self.call(action='apply',token=p['token'])['trial']
        self.assertEqual(self.manager.CheckpointCreate.call_args.args,( ['/device'],30,0))
        self.assertEqual(self.manager.ActivateConnection.call_args.args,('/profile','/device','/'))
        self.assertTrue((self.root/'trial.json').exists())
        self.call(action='keep',checkpoint=trial['checkpoint']);self.manager.CheckpointDestroy.assert_called_with('/checkpoint',timeout=5)
        self.assertFalse((self.root/'trial.json').exists())
        with self.assertRaises(FileNotFoundError):self.call(action='apply',token=p['token'])
    def test_explicit_return_and_service_expiry(self):
        trial=self.start();self.call(action='rollback',checkpoint=trial['checkpoint']);self.assertFalse(self.g['rows'][0]['active'])
        trial=self.start();self.g['checkpoints']=[];self.g['rows'][0].update(active=False,current='/old')
        self.assertIsNone(self.call(action='list')['trial'])
        with self.assertRaises(ValueError):self.call(action='keep',checkpoint=trial['checkpoint'])
    def test_stale_preview_expiry_and_service_restart(self):
        for change in ('fingerprint','hardware','owner','expiry'):
            with self.subTest(change=change):
                self.g=dict(owner=':1.1',rows=[copy.deepcopy(ROW)],checkpoints=[]);p=self.preview()
                if change=='owner':self.g['owner']=':1.2'
                elif change!='expiry':self.g['rows'][0][change]='changed'
                with patch.object(N.time,'time',return_value=p['review']['created']+(121 if change=='expiry' else 1)):
                    with self.assertRaises(ValueError):self.call(action='apply',token=p['token'])
                self.manager.ActivateConnection.assert_not_called()
    def test_activation_failure_rolls_back_and_unconnected_cannot_keep(self):
        self.manager.ActivateConnection.side_effect=RuntimeError('fixture failed')
        with self.assertRaises(RuntimeError):self.start()
        self.manager.CheckpointRollback.assert_called();self.assertFalse((self.root/'trial.json').exists())
        self.manager.ActivateConnection.side_effect=lambda *a,**kw:None
        trial=self.start()
        with self.assertRaises(ValueError):self.call(action='keep',checkpoint=trial['checkpoint'])
        self.assertTrue((self.root/'trial.json').exists())
    def test_concurrent_trial_and_wrong_checkpoint_refused(self):
        trial=self.start()
        with self.assertRaises(ValueError):self.preview()
        with self.assertRaises(ValueError):self.call(action='rollback',checkpoint='/unrelated')
        self.manager.CheckpointRollback.assert_not_called()
if __name__=='__main__':unittest.main()
