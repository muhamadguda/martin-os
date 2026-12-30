"""Trial saved wired/Wi-Fi profiles with NetworkManager-owned timed rollback."""
from martin.host import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import uuid
import dbus
from martin.file_operations import directory, write

SERVICE='org.freedesktop.NetworkManager'
BASE='/org/freedesktop/NetworkManager'
PROPERTIES='org.freedesktop.DBus.Properties'


def props(bus, owner, path, interface):
    return dbus.Interface(bus.get_object(owner,path),PROPERTIES).GetAll(interface,timeout=5)


def plain(value):
    if isinstance(value, dict):return {str(k):plain(v) for k,v in value.items()}
    if isinstance(value, (list,tuple,bytes,bytearray)):return [plain(v) for v in value]
    return value


def snapshot(bus):
    owner=str(bus.get_name_owner(SERVICE))
    manager=dbus.Interface(bus.get_object(owner,BASE),SERVICE)
    settings=dbus.Interface(bus.get_object(owner,BASE+'/Settings'),SERVICE+'.Settings')
    profiles={}
    for path in settings.ListConnections(timeout=5):
        raw=dbus.Interface(bus.get_object(owner,path),SERVICE+'.Settings.Connection').GetSettings(timeout=5)
        c=raw.get('connection',{});kind=str(c.get('type',''));uid=str(c.get('uuid',''))
        if kind not in ('802-3-ethernet','802-11-wireless') or not re.fullmatch('[a-fA-F0-9-]{36}',uid):continue
        # GetSettings excludes secrets; only a digest is persisted, never its contents.
        digest=hashlib.sha256(json.dumps(plain(raw),sort_keys=True).encode()).hexdigest()
        profiles[str(path)]=dict(uuid=uid,name=str(c.get('id','Saved connection')),kind=kind,fingerprint=digest,path=str(path))
        if len(profiles)>300:raise ValueError('Too many saved profiles to review.')
    rows=[]
    for device in manager.GetDevices(timeout=5):
        d=props(bus,owner,device,SERVICE+'.Device');kind=int(d.get('DeviceType',0))
        if kind not in (1,2) or not d.get('Managed'):continue
        active=str(d.get('ActiveConnection','/'));current=''
        if active!='/':current=str(props(bus,owner,active,SERVICE+'.Connection.Active').get('Connection',''))
        for path in d.get('AvailableConnections',[]):
            p=profiles.get(str(path))
            if not p:continue
            rows.append(dict(p,id=p['uuid']+'|'+str(device),device=str(device),interface=str(d.get('Interface','')),hardware=str(d.get('HwAddress','')),state=int(d.get('State',0)),current=current,active=current==str(path)))
    checkpoints=[str(p) for p in props(bus,owner,BASE,SERVICE).get('Checkpoints',[])]
    return dict(owner=owner,rows=sorted(rows,key=lambda r:(r['interface'],r['name'].casefold())),checkpoints=checkpoints)


def find(rows, identifier):
    row=next((r for r in rows if r['id']==identifier),None)
    if not row:raise ValueError('That profile or interface changed. Refresh.')
    return row


def read(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:return json.loads(os.read(fd,65536))
    finally:os.close(fd)


def handle(request,bus=None,root=None):
    bus=bus if bus is not None else dbus.SystemBus();root=root or Path.home()/'.config/martin/os/network-reviews'
    root.mkdir(parents=True,exist_ok=True,mode=0o700);fd=directory(root);os.fchmod(fd,0o700);os.close(fd)
    lock=os.open(root/'lock',os.O_WRONLY|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(lock,fcntl.LOCK_EX);g=snapshot(bus);action=request.get('action','list');trialpath=root/'trial.json'
        try:trial=read(trialpath)
        except FileNotFoundError:trial=None
        if trial and (trial['owner']!=g['owner'] or trial['checkpoint'] not in g['checkpoints']):
            trialpath.unlink();trial=None
        manager=dbus.Interface(bus.get_object(g['owner'],BASE),SERVICE)
        if action=='list':return dict(ok=True,rows=g['rows'],trial=trial,text='Confirm this network trial before the 30-second rollback.' if trial else 'Choose a saved wired or Wi-Fi connection. Unconfirmed trials return automatically.')
        if action in ('keep','rollback'):
            if not trial or request.get('checkpoint')!=trial['checkpoint']:raise ValueError('That network trial ended. Refresh to inspect the current connection.')
            if action=='keep':
                row=find(g['rows'],trial['profile']['id'])
                if row['fingerprint']!=trial['profile']['fingerprint'] or row['hardware']!=trial['profile']['hardware'] or not row['active'] or row['state']!=100:raise ValueError('The selected profile is not connected yet. Wait, or return to the previous connection.')
                manager.CheckpointDestroy(dbus.ObjectPath(trial['checkpoint']),timeout=5)
                text='Network profile kept.'
            else:
                results=manager.CheckpointRollback(dbus.ObjectPath(trial['checkpoint']),timeout=10)
                if any(int(v)!=0 for v in results.values()):raise ValueError('Some interfaces could not be restored. Inspect network settings.')
                manager.CheckpointDestroy(dbus.ObjectPath(trial['checkpoint']),timeout=5)
                text='Previous network profile restored.'
            trialpath.unlink();return dict(ok=True,rows=snapshot(bus)['rows'],trial=None,text=text)
        if trial:raise ValueError('Keep or return the current trial before starting another.')
        if action=='preview':
            row=find(g['rows'],request.get('id'))
            if row['active']:raise ValueError('That profile is already active.')
            plan=dict(owner=g['owner'],profile=row,created=time.time());token=uuid.uuid4().hex;write(root/(token+'.json'),plan)
            for old in root.glob('*.json'):
                if old.name!='trial.json' and old.stat().st_mtime<time.time()-120:old.unlink()
            return dict(ok=True,rows=g['rows'],token=token,review=plan,trial=None,text='Try '+row['name']+' on '+row['interface']+'? Confirm within 30 seconds to keep it.')
        if action!='apply':raise ValueError('Unknown network action.')
        token=request.get('token','')
        if not isinstance(token,str) or not re.fullmatch('[a-f0-9]{32}',token):raise ValueError('Review a network profile first.')
        plan=read(root/(token+'.json'));(root/(token+'.json')).unlink();fd=directory(root);os.fsync(fd);os.close(fd)
        row=find(g['rows'],plan['profile']['id'])
        if plan['owner']!=g['owner'] or row!=plan['profile'] or time.time()-plan['created']>120:raise ValueError('The profile or interface changed. Review again.')
        checkpoint=str(manager.CheckpointCreate(dbus.Array([dbus.ObjectPath(row['device'])],signature='o'),dbus.UInt32(30),dbus.UInt32(0),timeout=5))
        trial=dict(owner=g['owner'],checkpoint=checkpoint,profile=row,expires=time.time()+30)
        try:
            write(trialpath,trial)
            manager.ActivateConnection(dbus.ObjectPath(row['path']),dbus.ObjectPath(row['device']),dbus.ObjectPath('/'),timeout=10)
        except BaseException:
            # The service timer remains the fallback if immediate rollback fails.
            try:
                manager.CheckpointRollback(dbus.ObjectPath(checkpoint),timeout=5)
                manager.CheckpointDestroy(dbus.ObjectPath(checkpoint),timeout=5)
                trialpath.unlink(missing_ok=True)
            except dbus.DBusException:pass
            raise
        return dict(ok=True,rows=snapshot(bus)['rows'],trial=trial,text='Network trial started. Check connectivity, then Keep within 30 seconds.')
    finally:os.close(lock)


def main():
    try:
        raw=sys.stdin.read(16385)
        if len(raw)>16384:raise ValueError('Network request is too large.')
        result=handle(json.loads(raw))
    except ValueError as error:result=dict(ok=False,text=str(error))
    except (dbus.DBusException,OSError,TypeError,KeyError):result=dict(ok=False,text='Network service could not complete this action. Refresh; an unconfirmed trial still has service-owned rollback.')
    print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
