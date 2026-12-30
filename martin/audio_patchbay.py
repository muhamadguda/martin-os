"""Explicit single-channel PipeWire links, reviewed against stable object serials."""
from martin.host import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid
from martin.file_operations import directory, write


def graph():
    result=subprocess.run(['pw-dump'],capture_output=True,text=True,timeout=5)
    if result.returncode:raise ValueError('PipeWire is unavailable. Refresh after audio reconnects.')
    if len(result.stdout)>16*1024*1024:raise ValueError('The audio graph is too large to review here.')
    objects=json.loads(result.stdout);nodes={o['id']:o['info'].get('props',{}) for o in objects if o['type'].endswith(':Node') and o.get('info')}
    ports=[]
    for obj in objects:
        if not obj['type'].endswith(':Port') or not obj.get('info'):continue
        p=obj['info'].get('props',{});node=nodes.get(p.get('node.id'),{})
        if 'audio' not in str(p.get('format.dsp','')).lower():continue
        ports.append(dict(id=obj['id'],serial=str(p.get('object.serial','')),nodeSerial=str(node.get('object.serial','')),direction=p.get('port.direction'),name=str(p.get('port.name','')),device=str(node.get('node.description') or node.get('application.name') or node.get('node.name') or 'Audio'),channel=str(p.get('audio.channel',''))))
    if len(ports)>1000:raise ValueError('The audio graph has too many ports.')
    ids={p['id'] for p in ports};links=[]
    for obj in objects:
        if not obj['type'].endswith(':Link') or not obj.get('info'):continue
        i=obj['info'];p=i.get('props',{})
        if i.get('output-port-id') in ids and i.get('input-port-id') in ids:links.append(dict(id=obj['id'],serial=str(p.get('object.serial','')),output=i['output-port-id'],input=i['input-port-id'],state=i.get('state','unknown')))
    core=next((o.get('info',{}) for o in objects if o['type'].endswith(':Core')),{});server=core.get('cookie')
    if server is None:raise ValueError('Audio server identity is unavailable.')
    return dict(ports=ports,links=links,server=server)


def port(g,serial,direction):
    matches=[p for p in g['ports'] if p['serial']==str(serial) and p['direction']==direction]
    if len(matches)!=1 or not matches[0]['serial'] or not matches[0]['nodeSerial']:raise ValueError('That audio port changed. Refresh and select it again.')
    return matches[0]


def handle(request):
    root=Path.home()/'.config/martin/os/audio-patchbay';root.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=directory(root);os.fchmod(fd,0o700);os.close(fd)
    lockfd=os.open(root/'lock',os.O_WRONLY|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(lockfd,fcntl.LOCK_EX);action=request.get('action','list');g=graph()
        if action=='list':return dict(ok=True,**g,text='Choose one output and one input. Each change is reviewed before applying.')
        if action=='preview':
            mode=request.get('mode','connect')
            if mode=='connect':
                out=port(g,request.get('output'),'out');inp=port(g,request.get('input'),'in')
                if out['id']==inp['id']:raise ValueError('Choose different audio ports.')
                if any(l['output']==out['id'] and l['input']==inp['id'] for l in g['links']):raise ValueError('Those ports are already connected.')
                link=None
            elif mode=='disconnect':
                link=next((l for l in g['links'] if l['serial']==str(request.get('link'))),None)
                if not link:raise ValueError('That link changed. Refresh and review again.')
                out=next(p for p in g['ports'] if p['id']==link['output']);inp=next(p for p in g['ports'] if p['id']==link['input'])
            else:raise ValueError('Choose connect or disconnect.')
            token=uuid.uuid4().hex;plan=dict(created=time.time(),server=g['server'],mode=mode,output=out,input=inp,link=link);write(root/(token+'.json'),plan)
            return dict(ok=True,token=token,review=plan,**g,text='Review this exact channel connection, then apply.')
        if action!='apply':raise ValueError('Unknown patchbay action.')
        token=request.get('token','')
        if not isinstance(token,str) or not re.fullmatch('[a-f0-9]{32}',token):raise ValueError('Preview a connection first.')
        path=root/(token+'.json');planfd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        try:plan=json.loads(os.read(planfd,16384))
        finally:os.close(planfd)
        path.unlink();fd=directory(root);os.fsync(fd);os.close(fd)
        if plan['server']!=g['server']:raise ValueError('The audio server restarted. Review again.')
        if time.time()-plan['created']>120:raise ValueError('This review expired. Preview again.')
        out=port(g,plan['output']['serial'],'out');inp=port(g,plan['input']['serial'],'in')
        if out!=plan['output'] or inp!=plan['input']:raise ValueError('The audio ports changed. Review again.')
        if plan['mode']=='connect':
            if any(l['output']==out['id'] and l['input']==inp['id'] for l in g['links']):raise ValueError('The connection already exists. Refresh.')
            args=['pw-link',str(out['id']),str(inp['id'])]
        else:
            if plan['link'] not in g['links']:raise ValueError('The reviewed link changed. Refresh.')
            args=['pw-link','-d',str(plan['link']['id'])]
        result=subprocess.run(args,capture_output=True,text=True,timeout=5)
        if result.returncode:raise ValueError('PipeWire refused the change. Refresh to inspect current connections.')
        now=graph();exists=any(l['output']==out['id'] and l['input']==inp['id'] for l in now['links'])
        confirmed=exists==(plan['mode']=='connect')
        return dict(ok=confirmed,**now,text='Reviewed channel '+('connected.' if exists else 'disconnected.') if confirmed else 'The current graph has not confirmed this change. Refresh to inspect it.')
    finally:os.close(lockfd)


def main():
    try:
        data=sys.stdin.read(16385)
        if len(data)>16384:raise ValueError('The patchbay request is too large.')
        value=handle(json.loads(data))
    except ValueError as error:value=dict(ok=False,text=str(error))
    except (OSError,KeyError,TypeError,StopIteration,subprocess.SubprocessError):value=dict(ok=False,text='The audio graph or review is unavailable. Refresh and review the current ports again.')
    print(json.dumps(value,ensure_ascii=False))
if __name__=='__main__':main()
