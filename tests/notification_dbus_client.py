"""Persistent real notification sender, exclusively on a disposable private test bus."""
import json
import os
import sys
import threading
from gi.repository import Gio,GLib

address=sys.argv[1]
assert os.environ.get('XDG_RUNTIME_DIR','').startswith('/tmp/mqa-')
assert address.startswith('unix:path=/tmp/dbus-') and address!=os.environ.get('DBUS_SESSION_BUS_ADDRESS')
connection=Gio.DBusConnection.new_for_address_sync(address,Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT|Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,None,None)
lock=threading.Lock()
def emit(value):
    with lock:print(json.dumps(value),flush=True)
def signal(conn,sender,path,interface,name,args,data):emit(dict(type='signal',name=name,args=args.unpack()))
connection.signal_subscribe(None,'org.freedesktop.Notifications',None,'/org/freedesktop/Notifications',None,Gio.DBusSignalFlags.NONE,signal,None)
loop=GLib.MainLoop();threading.Thread(target=loop.run,daemon=True).start()
for line in sys.stdin:
    try:
        request=json.loads(line)
        if request['cmd']=='notify':
            hints={}
            if request.get('transient'):hints['transient']=GLib.Variant('b',True)
            parameters=GLib.Variant('(susssasa{sv}i)',(request.get('app','QA Mail'),request.get('replace',0),'',request['title'],request.get('body',''),request.get('actions',[]),hints,request.get('timeout',0)))
            response=connection.call_sync('org.freedesktop.Notifications','/org/freedesktop/Notifications','org.freedesktop.Notifications','Notify',parameters,GLib.VariantType.new('(u)'),Gio.DBusCallFlags.NONE,5000,None)
            emit(dict(type='response',request=request['request'],id=response.unpack()[0]))
        elif request['cmd']=='close':
            connection.call_sync('org.freedesktop.Notifications','/org/freedesktop/Notifications','org.freedesktop.Notifications','CloseNotification',GLib.Variant('(u)',(request['id'],)),None,Gio.DBusCallFlags.NONE,5000,None)
            emit(dict(type='response',request=request['request'],ok=True))
    except Exception as error:emit(dict(type='error',error=str(error)))
loop.quit();connection.close_sync(None)
