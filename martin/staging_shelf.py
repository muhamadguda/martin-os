"""Persistent local-file references for the desktop staging shelf."""
from martin import host
from martin.host import fcntl
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import uuid
from urllib.parse import urlsplit
from martin import window_bundles as W


def file_path(value):
    if not isinstance(value,str) or len(value)>16000:raise ValueError('Invalid file reference.')
    url=urlsplit(value)
    if url.scheme!='file' or url.netloc not in ('','localhost') or url.query or url.fragment:
        raise ValueError('The shelf accepts local files and folders.')
    path=Path(host.file_path(url.path))
    if not path.is_absolute() or '\0' in str(path):raise ValueError('Invalid local file path.')
    # Preserve symlink references and do not recursively inspect folders.
    path=Path(os.path.normpath(path))
    mode=path.stat().st_mode
    if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):raise ValueError('Choose a regular file or folder.')
    return str(path)


def metadata(item):
    path=Path(item['path']);value=dict(item,name=path.name or str(path),uri=path.as_uri(),available=False,kind='missing',size=0)
    try:
        info=path.stat();value.update(available=stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode),kind='folder' if stat.S_ISDIR(info.st_mode) else 'file',size=info.st_size,modified=info.st_mtime)
    except OSError:pass
    return value


def validate(state):
    if not isinstance(state,dict) or state.get('schema')!=1 or type(state.get('rail')) is not bool or not isinstance(state.get('groups'),list) or not isinstance(state.get('items'),list) or len(state['groups'])>20 or len(state['items'])>500:
        raise ValueError('The staging shelf could not be read.')
    groups={g['id'] for g in state['groups'] if isinstance(g,dict) and isinstance(g.get('name'),str) and re.fullmatch(r'(inbox|[a-f0-9]{32})',str(g.get('id','')))}
    if len(groups)!=len(state['groups']) or 'inbox' not in groups:raise ValueError('Invalid shelf collections.')
    for item in state['items']:
        if not isinstance(item,dict) or not re.fullmatch(r'[a-f0-9]{32}',str(item.get('id',''))) or item.get('group') not in groups or not isinstance(item.get('path'),str) or not Path(item['path']).is_absolute() or '\0' in item['path']:
            raise ValueError('Invalid staged file reference.')


def handle(request):
    root=W.directory();root.mkdir(parents=True,exist_ok=True)
    lockpath=root/'shelf.lock'
    if root.is_symlink() or lockpath.is_symlink():raise ValueError('Shelf storage is unavailable.')
    with lockpath.open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        path=root/'shelf.json'
        state=W.read(path,dict(schema=1,version='missing',rail=True,groups=[dict(id='inbox',name='Inbox')],items=[]));validate(state)
        action=request.get('action','list');text=''
        if action!='list':
            if request.get('version')!=state['version']:raise ValueError('The shelf changed. Review it and try again.')
            group=next((g for g in state['groups'] if g['id']==request.get('group','inbox')),None)
            if action in ('stage','paste'):
                if not group:raise ValueError('Choose a shelf collection.')
                urls=request.get('urls')
                if action=='paste':
                    value=subprocess.check_output(['wl-paste','--type','text/uri-list','--no-newline'],text=True,timeout=3)
                    if len(value)>64000:raise ValueError('Clipboard file list is too large.')
                    urls=[line for line in value.splitlines() if line and not line.startswith('#')]
                if not isinstance(urls,list) or not 1<=len(urls)<=100:raise ValueError('Drop or copy 1–100 files at a time.')
                paths=list(dict.fromkeys(file_path(url) for url in urls))
                additions=[p for p in paths if not any(i['path']==p and i['group']==group['id'] for i in state['items'])]
                if len(state['items'])+len(additions)>500:raise ValueError('The shelf holds 500 references. Remove some before adding more.')
                state['items'].extend(dict(id=uuid.uuid4().hex,path=p,group=group['id']) for p in additions)
                text=f'Staged {len(additions)} file references.'
            elif action in ('create','rename'):
                name=request.get('name')
                if not isinstance(name,str) or not 1<=len(name.strip())<=60:raise ValueError('Name the collection with 1–60 characters.')
                if any(g['name'].casefold()==name.strip().casefold() and (action=='create' or g is not group) for g in state['groups']):raise ValueError('That collection name is already used.')
                if action=='create':
                    if len(state['groups'])>=20:raise ValueError('The shelf supports 20 collections.')
                    group=dict(id=uuid.uuid4().hex,name=name.strip());state['groups'].append(group)
                else:
                    if not group:raise ValueError('Choose a collection.')
                    group['name']=name.strip()
                text='Collection saved.'
            elif action=='deleteGroup':
                if not group or group['id']=='inbox':raise ValueError('Inbox remains available.')
                # Return references to Inbox, deduplicating without touching files.
                existing={i['path'] for i in state['items'] if i['group']=='inbox'}
                for i in list(state['items']):
                    if i['group']==group['id']:
                        if i['path'] in existing:state['items'].remove(i)
                        else:i['group']='inbox';existing.add(i['path'])
                state['groups'].remove(group);text='Collection removed; its references returned to Inbox.'
            elif action=='rail':
                if type(request.get('enabled')) is not bool:raise ValueError('Choose shelf edge visibility.')
                state['rail']=request['enabled'];text='Shelf edge updated.'
            elif action in ('remove','move','copy','open'):
                ids=request.get('ids')
                if not isinstance(ids,list) or not 1<=len(ids)<=500 or any(not isinstance(i,str) for i in ids):raise ValueError('Select staged files.')
                chosen=[i for i in state['items'] if i['id'] in ids]
                if len(chosen)!=len(set(ids)):raise ValueError('The selected references are no longer available.')
                if action=='remove':state['items']=[i for i in state['items'] if i not in chosen];text='References removed from the shelf.'
                elif action=='move':
                    if not group:raise ValueError('Choose a destination collection.')
                    for i in chosen:
                        if any(other is not i and other['group']==group['id'] and other['path']==i['path'] for other in state['items']):state['items'].remove(i)
                        else:i['group']=group['id']
                    text='References moved to '+group['name']+'.'
                else:
                    if any(not metadata(i)['available'] for i in chosen):raise ValueError('A staged file is missing. Reconnect its storage or remove the reference.')
                    if action=='open':
                        if len(chosen)!=1:raise ValueError('Open one staged item at a time.')
                        subprocess.Popen(['xdg-open',Path(chosen[0]['path']).as_uri()],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
                        text='Opening staged item.'
                    else:
                        content='\r\n'.join(Path(i['path']).as_uri() for i in chosen)+'\r\n'
                        subprocess.run(['wl-copy','--type','text/uri-list'],input=content,text=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=3)
                        text='Copied file references. Paste them in another app.'
            else:raise ValueError('Unknown shelf action.')
            state['version']=uuid.uuid4().hex;W.write(path,state)
        return dict(ok=True,version=state['version'],groups=state['groups'],rail=state['rail'],items=[metadata(i) for i in state['items']],text=text)


def main():
    try:
        raw=sys.stdin.read(64001)
        if len(raw)>64000:raise ValueError('Shelf request is too large.')
        request=json.loads(raw or '{}')
        if not isinstance(request,dict):raise ValueError('Invalid shelf request.')
        reply=handle(request)
    except (ValueError,OSError,KeyError,TypeError,UnicodeError,subprocess.SubprocessError) as error:reply=dict(ok=False,text=str(error))
    print(json.dumps(reply,ensure_ascii=False))


if __name__=='__main__':main()
