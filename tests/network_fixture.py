"""Private NetworkManager service; protocol and timed rollback, no network access."""
import json
import os
from pathlib import Path
import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib
runtime=Path(os.environ['XDG_RUNTIME_DIR']);assert runtime.name=='run' and runtime.parent.name.startswith('mqa-')
DBusGMainLoop(set_as_default=True);bus=dbus.bus.BusConnection(os.environ['DBUS_SYSTEM_BUS_ADDRESS'])
S='org.freedesktop.NetworkManager';B='/org/freedesktop/NetworkManager';name=dbus.service.BusName(S,bus)
state={'current':B+'/Settings/1','checkpoints':{},'calls':[]};counter=0
p1=B+'/Settings/1';p2=B+'/Settings/2';dev=B+'/Devices/1';active=B+'/ActiveConnection/1'
def record(action):state['calls'].append(action);(runtime.parent/'network-fixture-effects.json').write_text(json.dumps(state))
class Properties(dbus.service.Object):
    @dbus.service.method('org.freedesktop.DBus.Properties',in_signature='s',out_signature='a{sv}')
    def GetAll(self,interface):
        if self.__dbus_object_path__==B:return {'Checkpoints':dbus.Array(list(state['checkpoints']),signature='o')}
        if self.__dbus_object_path__==dev:return {'DeviceType':dbus.UInt32(1),'Managed':dbus.Boolean(True),'Interface':'qa0','HwAddress':'00:00:00:00:00:01','State':dbus.UInt32(100),'ActiveConnection':dbus.ObjectPath(active),'AvailableConnections':dbus.Array([p1,p2],signature='o')}
        if self.__dbus_object_path__==active:return {'Connection':dbus.ObjectPath(state['current'])}
        return {}
class Manager(Properties):
    @dbus.service.method(S,out_signature='ao')
    def GetDevices(self):return [dev]
    @dbus.service.method(S,in_signature='aouu',out_signature='o')
    def CheckpointCreate(self,devices,timeout,flags):
        global counter
        assert list(devices)==[dev] and int(timeout)==30 and not flags and not state['checkpoints']
        counter+=1;cp=B+'/Checkpoint/'+str(counter);state['checkpoints'][cp]=state['current'];record('checkpoint')
        def expire():
            if cp in state['checkpoints']:state['current']=state['checkpoints'].pop(cp);record('timeout-rollback')
            return False
        GLib.timeout_add_seconds(int(timeout),expire);return cp
    @dbus.service.method(S,in_signature='ooo',out_signature='o')
    def ActivateConnection(self,profile,device,specific):
        assert profile in (p1,p2) and device==dev and specific=='/' and state['checkpoints']
        state['current']=str(profile);record('activate');return active
    @dbus.service.method(S,in_signature='o',out_signature='a{su}')
    def CheckpointRollback(self,checkpoint):
        state['current']=state['checkpoints'][str(checkpoint)];record('rollback');return {dev:dbus.UInt32(0)}
    @dbus.service.method(S,in_signature='o',out_signature='')
    def CheckpointDestroy(self,checkpoint):state['checkpoints'].pop(str(checkpoint));record('destroy')
class Settings(dbus.service.Object):
    @dbus.service.method(S+'.Settings',out_signature='ao')
    def ListConnections(self):return [p1,p2]
class Connection(dbus.service.Object):
    @dbus.service.method(S+'.Settings.Connection',out_signature='a{sa{sv}}')
    def GetSettings(self):
        n=1 if self.__dbus_object_path__==p1 else 2
        return {'connection':{'id':'QA network '+str(n),'type':'802-3-ethernet','uuid':'00000000-0000-0000-0000-00000000000'+str(n)}}
objects=[Manager(bus,B),Properties(bus,dev),Properties(bus,active),Settings(bus,B+'/Settings'),Connection(bus,p1),Connection(bus,p2)]
record('ready');print('READY',flush=True);GLib.MainLoop().run()
