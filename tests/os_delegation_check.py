"""Actual reviewed delegation UI with real isolated job storage and policy gates."""
import asyncio,json,time,tempfile,sys
from pathlib import Path
from unittest.mock import patch
import websockets
from martin import jobs as J,job_boundaries as B
from os_intent_continuity_check import home,ipc,key,realm,run
class Daemon:
 cfg={'jobs_speak':False}
 def push(self,*a,**k):pass
 def log(self,*a,**k):pass
 def cue(self,*a,**k):pass
async def main():
 async def state():return json.loads(await ipc('delegationForm'))
 async def until(predicate):
  end=time.monotonic()+8
  while True:
   s=await state()
   if s.get('open') and s.get('titleInput') and predicate(s):return s
   assert time.monotonic()<end,s
   await asyncio.sleep(.1)
 m=json.loads(run(['hyprctl','monitors','-j']))[0]
 async def click(p):run(['/tmp/martin-qa-pointer','click',str(round(p['x'])),str(round(p['y'])),str(m['width']),str(m['height'])]);await asyncio.sleep(.15)
 with tempfile.TemporaryDirectory(prefix='delegate-qa-') as temp,patch.object(J,'ROOT',Path(temp)/'jobs'),patch.object(J,'HOME',home):
  jobs=J.Jobs(Daemon());jobs._pump=lambda:None;received=[]
  async def handler(socket):
   await socket.send(json.dumps(dict(type='state',state='idle',jobs=jobs.list())))
   async for raw in socket:
    cmd=json.loads(raw);received.append(cmd)
    if cmd.get('cmd')=='delegate':
     try:spec=B.delegation(cmd,home);job=jobs.start(**spec);reply=dict(ok=True,job=job,text='Task created with reviewed scope.')
     except ValueError as error:reply=dict(ok=False,text=str(error))
     await socket.send(json.dumps(dict(type='delegation_result',requestId=cmd['requestId'],**reply)))
    await socket.send(json.dumps(dict(type='jobs',jobs=jobs.list())))
  async with websockets.serve(handler,'127.0.0.1',0) as server:
   endpoint=f'ws://127.0.0.1:{server.sockets[0].getsockname()[1]}'
   try:
    for name in (sys.argv[2:] or ['halo','monolith','solace','vanguard','atlas','tide','observatory']):
     await realm(name);await ipc('previewAgentEndpoint',endpoint);await asyncio.sleep(.3);await ipc('work');await asyncio.sleep(.3);work=json.loads(await ipc('workForm'));await click(work['delegate']);s=await until(lambda s:not s['busy'])
     await click(s['titleInput']);await key('-M','ctrl','-k','a','-m','ctrl','Inspect '+name);await click((await state())['briefInput']);await key('-M','ctrl','-k','a','-m','ctrl','Read the current files and report three improvements.');s=await until(lambda s:s['brief'].startswith('Read the current'))
     await click(s['review']);s=await until(lambda s:s['policy']=='review_changes');
     if not s['connectors']:await click(s['connections'])
     s=await until(lambda s:s['connectors']);await click(s['readOnly']);s=await until(lambda s:s['policy']=='read_only')
     await key('-k','Escape');await asyncio.sleep(.2);work=json.loads(await ipc('workForm'));await click(work['delegate']);s=await until(lambda s:s['title']=='Inspect '+name and s['brief'].startswith('Read the current'))
     await ipc('previewAgentEndpoint','ws://127.0.0.1:1');s=await until(lambda s:not s['start']['enabled']);assert s['title']=='Inspect '+name
     await ipc('previewAgentEndpoint',endpoint);s=await until(lambda s:s['start']['enabled']);before=len(jobs.jobs);await asyncio.sleep(.2);assert len(jobs.jobs)==before
     await click(s['start']);s=await until(lambda s:s['receipt']=='Task created with reviewed scope.');assert len(jobs.jobs)==before+1
     j=next(reversed(jobs.jobs.values()));saved=json.loads((j.dir/'job.json').read_text());assert saved['title']=='Inspect '+name and saved['policy']=='read_only' and saved['connectors'] and saved['mission']==s['mission']
     assert not s['title'] and not s['brief'];await asyncio.sleep(.5);run(['grim','/home/guda/diagnostics/martin-ux-release/20-'+name+'-delegation.png']);await ipc('dismiss');print('PASS',name,'reviewed scopes/services, Escape/offline draft, explicit creation and real saved policy/mission',flush=True)
   finally:await ipc('dismiss');await ipc('previewAgentEndpoint','ws://127.0.0.1:1')
asyncio.run(main())
