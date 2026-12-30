"""Local companion controls; reuses existing HTTPS pairing and token store."""
import base64
from martin.host import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid
from urllib.parse import urlsplit
from martin import remote
from martin.file_operations import directory, write


def service(action=None):
    if action:
        result=subprocess.run(['systemctl','--user',action,'martin-remote.service'],capture_output=True,text=True,timeout=15)
        if result.returncode:raise ValueError('Companion service could not '+action+'. Inspect its service status.')
    result=subprocess.run(['systemctl','--user','show','--property=ActiveState','--value','martin-remote.service'],capture_output=True,text=True,timeout=5)
    return result.stdout.strip() if result.returncode==0 else 'unavailable'


def public(store):
    with store.transaction() as data:
        return [dict(name=name,paired=device['paired']) for name,device in sorted(data['devices'].items())]


def origin():
    addrs=remote.addresses();url=os.environ.get('MARTIN_REMOTE_URL') or 'https://'+next((a for a in addrs if a!='127.0.0.1'),'127.0.0.1')+':'+str(int(os.environ.get('MARTIN_REMOTE_PORT','47801')))
    p=urlsplit(url)
    if p.scheme!='https' or not p.hostname or p.path not in ('','/') or p.query or p.fragment or p.username or p.password:
        raise ValueError('Configure MARTIN_REMOTE_URL as an HTTPS origin.')
    return url.rstrip('/')


def handle(request,root=None,store=None):
    root=root or Path.home()/'.config/martin/os/phone-reviews';root.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=directory(root);os.fchmod(fd,0o700);os.close(fd)
    store=store or remote.Store(remote.home_path())
    fd=os.open(root/'lock',os.O_CREAT|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX);state=service();action=request.get('action','list')
        if action=='list':return dict(ok=True,state=state,devices=public(store),text='Paired devices can use the existing HTTPS companion while it is running.')
        if action=='pair':
            if state!='active':raise ValueError('Start the companion before creating a pairing link.')
            url=origin();code=store.pair_code()
            link=url+'/#pair='+code;qr=''
            try:
                image=subprocess.run(['qrencode','-t','SVG','-o','-'],input=link,capture_output=True,text=True,timeout=5)
                if image.returncode==0 and len(image.stdout)<131072:qr='data:image/svg+xml;base64,'+base64.b64encode(image.stdout.encode()).decode()
            except OSError:pass
            return dict(ok=True,state=state,devices=public(store),url=link,qr=qr,expires=time.time()+300,text='One-use link, valid for five minutes. Open it on your phone and trust this laptop certificate. Share it only with your device.')
        if action=='copyLink':
            link=request.get('url','');prefix=origin()+'/#pair='
            if not isinstance(link,str) or not link.startswith(prefix):raise ValueError('Create a pairing link first.')
            with store.transaction() as data:
                if data['pairs'].get(remote.digest(link[len(prefix):]),0)<time.time():raise ValueError('That pairing link expired. Create a new link.')
            child=subprocess.Popen(['wl-copy','--type','text/plain'],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            child.communicate(link.encode(),timeout=5)
            if child.returncode:raise ValueError('Clipboard unavailable. Select and copy the link instead.')
            return dict(ok=True,state=state,devices=public(store),text='Pairing link copied. It remains one-use.')
        if action=='cancelPairs':
            with store.transaction() as data:data['pairs']={}
            return dict(ok=True,state=state,devices=public(store),text='Unused pairing links cancelled.')
        if action=='preview':
            mode=request.get('mode');name=request.get('name');target=None
            if mode=='revoke':
                with store.transaction() as data:target=data['devices'].get(name)
                if not target:raise ValueError('That paired device changed. Refresh.')
            elif mode not in ('start','stop'):raise ValueError('Choose start, stop or revoke.')
            if mode=='start' and state=='active' or mode=='stop' and state!='active':raise ValueError('The service state changed. Refresh.')
            plan=dict(mode=mode,name=name,target=target,state=state,created=time.time());token=uuid.uuid4().hex;write(root/(token+'.json'),plan)
            for old in root.glob('*.json'):
                if old.stat().st_mtime<time.time()-120:old.unlink()
            return dict(ok=True,state=state,devices=public(store),token=token,review=dict(mode=mode,name=name),text={'start':'Start the HTTPS phone companion on its configured interfaces?','stop':'Stop the companion and disconnect all phones?','revoke':'Revoke access for '+str(name)+'?'}[mode])
        if action!='apply':raise ValueError('Unknown companion action.')
        token=request.get('token','')
        if not isinstance(token,str) or not re.fullmatch('[a-f0-9]{32}',token):raise ValueError('Review a companion change first.')
        path=root/(token+'.json');planfd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        try:plan=json.loads(os.read(planfd,16384))
        finally:os.close(planfd)
        path.unlink();fd2=directory(root);os.fsync(fd2);os.close(fd2)
        if time.time()-plan['created']>120:raise ValueError('This review expired. Review again.')
        if plan['mode']=='revoke':
            with store.transaction() as data:
                if data['devices'].get(plan['name'])!=plan['target']:raise ValueError('The paired device changed. Review again.')
                del data['devices'][plan['name']]
            text='Device access revoked. Existing event streams close within one second.'
        else:
            if state!=plan['state']:raise ValueError('The companion state changed. Review again.')
            state=service(plan['mode']);text='Companion '+('started.' if state=='active' else 'stopped.' if state=='inactive' else 'state: '+state+'.')
        return dict(ok=True,state=state,devices=public(store),text=text)
    finally:os.close(fd)


def main():
    try:
        raw=sys.stdin.read(16385)
        if len(raw)>16384:raise ValueError('Companion request is too large.')
        reply=handle(json.loads(raw))
    except ValueError as error:reply=dict(ok=False,text=str(error))
    except (OSError,TypeError,KeyError,subprocess.SubprocessError):reply=dict(ok=False,text='Companion settings or service are unavailable. Refresh to inspect them.')
    print(json.dumps(reply,ensure_ascii=False))
if __name__=='__main__':main()
