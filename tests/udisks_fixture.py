"""Private D-Bus UDisks fixture; never mounts or accesses a block device."""
import json
import os
from pathlib import Path
import sys
import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib
runtime=Path(os.environ['XDG_RUNTIME_DIR'])
assert runtime.name=='run' and runtime.parent.name.startswith('mqa-')
DBusGMainLoop(set_as_default=True)
bus=dbus.bus.BusConnection(os.environ['DBUS_SYSTEM_BUS_ADDRESS'])
name=dbus.service.BusName('org.freedesktop.UDisks2',bus)
BASE='/org/freedesktop/UDisks2';SERVICE='org.freedesktop.UDisks2'
mount=runtime.parent/'device-fixture-volume';mount.mkdir(exist_ok=True)
(mount/'مرحبا #1.txt').write_text('unchanged storage fixture')
state={'mounted':False,'calls':[]}
def record(action):
    state['calls'].append(action);(runtime.parent/'device-fixture-effects.json').write_text(json.dumps(state))
def raw(v):return dbus.ByteArray(v.encode()+b'\0')
class Manager(dbus.service.Object):
    @dbus.service.method('org.freedesktop.DBus.ObjectManager',out_signature='a{oa{sa{sv}}}')
    def GetManagedObjects(self):
        return {BASE+'/drives/qa':{SERVICE+'.Drive':{'Removable':dbus.Boolean(True),'Serial':'qa-serial','TimeDetected':dbus.UInt64(100),'TimeMediaDetected':dbus.UInt64(100),'Model':'QA USB'}},BASE+'/block_devices/qa':{SERVICE+'.Block':{'Drive':dbus.ObjectPath(BASE+'/drives/qa'),'Device':raw('/dev/qa-usb'),'IdUsage':'filesystem','IdType':'ext4','IdUUID':'qa-uuid','IdLabel':'USB مرحبا #1','Size':dbus.UInt64(8000000000),'DeviceNumber':dbus.UInt64(100),'ReadOnly':dbus.Boolean(False)},SERVICE+'.Filesystem':{'MountPoints':dbus.Array([raw(str(mount))] if state['mounted'] else [],signature='ay')}}}
class Volume(dbus.service.Object):
    @dbus.service.method(SERVICE+'.Filesystem',in_signature='a{sv}',out_signature='s')
    def Mount(self,options):
        assert options['auth.no_user_interaction'];assert not state['mounted']
        state['mounted']=True;record('mount');return str(mount)
    @dbus.service.method(SERVICE+'.Filesystem',in_signature='a{sv}',out_signature='')
    def Unmount(self,options):
        assert options['auth.no_user_interaction'];assert 'force' not in options;assert state['mounted']
        state['mounted']=False;record('unmount')
a=Manager(bus,BASE);b=Volume(bus,BASE+'/block_devices/qa')
record('ready');print('READY',flush=True);GLib.MainLoop().run()
