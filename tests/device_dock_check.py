"""Review integrity, exact UDisks calls and protected-system filtering."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from martin import device_dock as D
ROW=dict(id=D.BASE+'/block_devices/sdb1', device='/dev/sdb1', uuid='qa-uuid', label='USB مرحبا', filesystem='ext4', size=1000000, number=2049, drive=D.BASE+'/drives/qa', serial='qa-serial', detected=100, mediaDetected=100, mounts=[], readOnly=False, free=None)

class Checks(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.bus=Mock();self.bus.get_name_owner.return_value=':1.10';self.rows=[copy.deepcopy(ROW)]
        self.snap=patch.object(D,'snapshot',side_effect=lambda bus:copy.deepcopy(self.rows));self.snap.start()
        self.fs=Mock();self.interface=patch.object(D.dbus,'Interface',return_value=self.fs);self.interface.start()
    def tearDown(self):self.interface.stop();self.snap.stop();self.temp.cleanup()
    def call(self,**r):return D.handle(r,self.bus,self.root)
    def preview(self,mode='mount'):return self.call(action='preview',id=ROW['id'],mode=mode)
    def test_explicit_mount_unmount_and_one_use(self):
        p=self.preview();self.fs.Mount.assert_not_called()
        def mount(options,**kw):self.rows[0]['mounts']=[self.temp.name]
        self.fs.Mount.side_effect=mount
        self.assertTrue(self.call(action='apply',token=p['token'])['ok']);self.fs.Mount.assert_called_once()
        self.assertTrue(self.fs.Mount.call_args.args[0]['auth.no_user_interaction'])
        self.bus.get_object.assert_called_with(':1.10',ROW['id'])
        with self.assertRaises(FileNotFoundError):self.call(action='apply',token=p['token'])
        p=self.preview('unmount');self.fs.Unmount.assert_not_called()
        self.fs.Unmount.side_effect=lambda *a,**kw:self.rows[0].update(mounts=[])
        self.assertTrue(self.call(action='apply',token=p['token'])['ok'])
        self.assertNotIn('force',self.fs.Unmount.call_args.args[0])
    def test_changed_removed_expired_and_restarted_refuse_effects(self):
        for change in ('uuid','serial','number','detected','mounts','owner','removed','expired'):
            with self.subTest(change=change):
                self.rows=[copy.deepcopy(ROW)];self.bus.get_name_owner.return_value=':1.10'
                p=self.preview()
                if change=='owner':self.bus.get_name_owner.return_value=':1.11'
                elif change=='removed':self.rows=[]
                elif change!='expired':self.rows[0][change]=['/tmp/other'] if change=='mounts' else 'changed'
                with patch.object(D.time,'time',return_value=p['review']['created']+(121 if change=='expired' else 1)):
                    with self.assertRaises(ValueError):self.call(action='apply',token=p['token'])
                self.fs.Mount.assert_not_called();self.fs.Unmount.assert_not_called()
    def test_wrong_state_and_unidentified_volume(self):
        with self.assertRaises(ValueError):self.preview('unmount')
        self.rows[0]['uuid']=''
        with self.assertRaises(ValueError):self.preview()
    def test_open_exact_mounted_path_only(self):
        with patch.object(D.subprocess,'Popen') as launch:
            with self.assertRaises(ValueError):self.call(action='open',id=ROW['id'])
            self.rows[0]['mounts']=[self.temp.name+'/USB مرحبا #1']
            self.call(action='open',id=ROW['id']);self.assertEqual(launch.call_args.args[0],['xdg-open',self.rows[0]['mounts'][0]])
    def test_snapshot_omits_internal_system_and_home_volumes(self):
        self.snap.stop();self.interface.stop()
        def byte(v):return list(v.encode()+b'\0')
        drive=D.BASE+'/drives/qa';dev=D.BASE+'/block_devices/qa'
        objects={drive:{D.DRIVE:{'Removable':True,'Serial':'serial','TimeDetected':100}},dev:{D.BLOCK:{'Drive':drive,'Device':byte('/dev/sdb1'),'IdUsage':'filesystem','IdUUID':'uuid','Size':1000},D.FS:{'MountPoints':[]}}}
        manager=Mock();manager.GetManagedObjects.side_effect=lambda **kw:copy.deepcopy(objects)
        with patch.object(D.dbus,'Interface',return_value=manager):
            self.assertEqual(len(D.snapshot(self.bus)),1)
            for mount in ('/','/home',str(Path.home())):
                objects[dev][D.FS]['MountPoints']=[byte(mount)];self.assertEqual(D.snapshot(self.bus),[])
            objects[dev][D.FS]['MountPoints']=[];objects[drive][D.DRIVE]['Removable']=False
            self.assertEqual(D.snapshot(self.bus),[])
        self.snap.start();self.interface.start()
if __name__=='__main__':unittest.main()
