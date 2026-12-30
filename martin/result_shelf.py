"""Bounded offline result reader and explicit mission filing."""
import copy
import hashlib
import json
import math
import os
import re
from pathlib import Path
import tempfile
from martin.host import file_path, private
from urllib.parse import urlsplit
from martin import resource_search as R

TYPES=set('text image gallery chart table options sources stats callout steps checklist list timeline code quote keyvalue hero progress timer media profile'.split())

def fingerprint(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def preview(artifact):
    limited=False
    def clean(value,key='',depth=0):
        nonlocal limited
        if depth>7:limited=True;return None
        if isinstance(value,str):
            if key in ('src','image'):
                url=urlsplit(value)
                raw=file_path(url.path) if url.scheme=='file' and url.netloc in ('','localhost') else value if not url.scheme else ''
                path=R.safe_file(raw) if raw else None
                return path.as_uri() if path and path.stat().st_size<=20_000_000 else ''
            cap=50000 if key in ('text','code') else 1000
            if len(value)>cap:limited=True
            text=value[:cap]
            if key in ('text','subtitle','caption'):
                text=text.replace('![','[')
                text=re.sub(r'<\s*img\b[^>]*>', '[Image in source file]', text, flags=re.I|re.S)
            return text
        if isinstance(value,list):
            cap={'blocks':80,'images':12,'rows':200,'headers':12,'columns':12,'cells':12,'data':100,'labels':100,'values':100,'tags':8}.get(key,30)
            if len(value)>cap:limited=True
            return [clean(v,'cells' if key=='rows' else '',depth+1) for v in value[:cap]]
        if isinstance(value,dict):return {str(k):clean(v,str(k),depth+1) for k,v in list(value.items())[:40]}
        if isinstance(value,float) and not math.isfinite(value):return 0
        return value if value is None or isinstance(value,(int,bool)) else str(value)[:1000]
    value=clean(copy.deepcopy(artifact))
    blocks=[]
    for block in value.get('blocks',[]):
        if not isinstance(block,dict):limited=True;continue
        if block.get('type') not in TYPES:
            blocks.append({'type':'callout','text':'This block requires opening the source file.','title':'Unsupported saved content'});limited=True;continue
        if block['type']=='stats' and isinstance(block.get('items'),list) and len(block['items'])>4:
            block['items']=block['items'][:4];limited=True
        if block['type']=='chart' and isinstance(block.get('series'),list) and len(block['series'])>4:
            block['series']=block['series'][:4];limited=True
        blocks.append(block)
    value['blocks']=blocks;value['live']=False;value['status']=''
    # Relative countdowns describe the saved result; reopening must not restart a timer.
    for block in blocks:
        if block['type']=='timer' and not block.get('until'):
            block['type']='callout';block['text']='Saved timer: '+str(block.get('seconds',0))+' seconds. Reopening does not restart it.'
    return value,limited

def listing():
    root=R.home()/'Martin/artifacts';candidates=[];rows=[]
    if root.is_symlink():raise ValueError('Invalid result folder.')
    for path in root.glob('*.json'):
        try:
            if path.is_symlink() or path.stat().st_size>R.MAX_FILE_BYTES:continue
            candidates.append((path.stat().st_mtime,path))
        except OSError:continue
    for stamp,path in sorted(candidates,reverse=True)[:100]:
        try:
            artifact=json.loads(path.read_text())
            if not isinstance(artifact,dict) or artifact.get('id')!=path.stem or not isinstance(artifact.get('blocks'),list):continue
            if '\n'.join(str(b.get('text','')) for b in artifact['blocks'] if isinstance(b,dict)).strip()=='NOTHING':continue
            mission=str(artifact.get('mission') or '')[:100]
            rows.append({'kind':'output','id':'output:'+path.stem,'artifactId':path.stem,'path':str(path),'title':str(artifact.get('title') or 'Saved result')[:400],'sub':str(artifact.get('subtitle') or '')[:500],'mission':mission,'created':str(artifact.get('created') or ''),'modified':stamp,'version':fingerprint(path)})
        except (OSError,ValueError,TypeError):continue
    return {'ok':True,'items':rows,'status':'Latest 100 saved files · available offline' if len(candidates)>100 else 'Saved locally · available offline'}

def file_result(value):
    path,artifact=R.resolve(value)
    if artifact is None:raise ValueError('Choose a saved result.')
    previous=str(artifact.get('mission') or '')
    mission=value.get('mission')
    if not isinstance(mission,str) or (not mission.strip() and value.get('unassign') is not True) or len(mission)>100:raise ValueError('Choose a mission.')
    if value.get('version')!=fingerprint(path):raise ValueError('This result changed. Refresh before filing it.')
    artifact['mission']=mission.strip()
    fd,name=tempfile.mkstemp(prefix='.result-',dir=path.parent)
    try:
        with os.fdopen(fd,'w') as stream:
            private(stream.fileno());json.dump(artifact,stream,ensure_ascii=False,indent=2);stream.flush();os.fsync(stream.fileno())
        if value['version']!=fingerprint(path):raise ValueError('This result changed. Refresh before filing it.')
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)
    return {'ok':True,'text':('Saved in '+mission.strip()+'.' if mission.strip() else 'Removed from its mission.')+' Content is preserved.','previousMission':previous}

def main():
    import sys
    try:
        result=listing() if sys.argv[1]=='list' else file_result(json.loads(sys.stdin.read(10001))) if sys.argv[1]=='file' else {'ok':False,'text':'Unknown result action.'}
    except (OSError,ValueError,TypeError,IndexError) as error:result={'ok':False,'text':str(error)}
    print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
