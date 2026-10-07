"""Actual native plan edits with real isolated Jobs APIs, persistence and live steering."""
import asyncio,json,time,tempfile,sys
from pathlib import Path
from unittest.mock import patch
import websockets
from martin import jobs as J
from os_intent_continuity_check import ipc,key,realm,run
class Daemon:
 cfg={'jobs_speak':False}
 def push(self,*a,**k):pass
 def log(self,*a,**k):pass
async def main():
 async def state():return json.loads(await ipc('planForm'))
 async def until(predicate):
  end=time.monotonic()+8
  while True:
   s=await state()
   if s.get('open') and s.get('plan') and predicate(s):return s
   assert time.monotonic()<end,s
   await asyncio.sleep(.1)
 m=json.loads(run(['hyprctl','monitors','-j']))[0]
 async def click(p):run(['/tmp/martin-qa-pointer','click',str(round(p['x'])),str(round(p['y'])),str(m['width']),str(m['height'])]);await asyncio.sleep(.15)
 with tempfile.TemporaryDirectory(prefix='job-plan-qa-') as temp,patch.object(J,'ROOT',Path(temp)/'jobs'):
  jobs=J.Jobs(Daemon());jobs._pump=lambda:None
  j=J.Job(dict(id='qa-plan',title='Build a premium workflow',instructions='1. Inspect current behavior\n2. Improve the details\n3. Verify the result',status='queued',created=time.time(),started=None,finished=None,brain='',kind='job',activity='Waiting to start',steps=0,observed_plan=[dict(text='Inspect current behavior',status='in_progress')],summary='',artifact=None,error=''));j.save();jobs.jobs[j.id]=j
  received=[]
  async def handler(socket):
   await socket.send(json.dumps(dict(type='state',state='idle',jobs=jobs.list())))
   async for raw in socket:
    cmd=json.loads(raw);received.append(cmd)
    if cmd.get('cmd')=='job':await socket.send(json.dumps(jobs.request(cmd)))
    await socket.send(json.dumps(dict(type='jobs',jobs=jobs.list())))
  async with websockets.serve(handler,'127.0.0.1',0) as server:
   endpoint=f'ws://127.0.0.1:{server.sockets[0].getsockname()[1]}'
   try:
    for name in (sys.argv[2:] or ['halo','monolith','solace','vanguard','atlas','tide','observatory']):
     j.status='queued';j.brain='';j.save();await realm(name);await ipc('previewAgentEndpoint',endpoint);await asyncio.sleep(.3);await ipc('work');await asyncio.sleep(.3);work=json.loads(await ipc('workForm'));await click(work['plan']);s=await until(lambda s:s['queued'] and not s['busy']);assert s['plan']['steps'][0]['status']=='in_progress'
     if 'changed' in s['receipt']:
      await click(s['reload']);s=await until(lambda s:not s['busy'] and s['plan']['instructions']==j.instructions)
     await click(s['input']);edited=f'1. Inspect {name}\n2. Preserve its identity\n3. Verify every action'
     await key('-M','ctrl','-k','a','-m','ctrl',edited);s=await until(lambda s:s['draft']==edited);await click(s['apply']);await until(lambda s:not s['busy'] and s['plan']['instructions']==edited);assert j.instructions==edited and json.loads((j.dir/'job.json').read_text())['instructions']==edited
     # Closing and reopening retains a new unsaved draft.
     await click((await state())['input']);await key('-M','ctrl','-k','a','-m','ctrl','Keep this unsent plan');await key('-k','Escape');await asyncio.sleep(.2);work=json.loads(await ipc('workForm'));await click(work['plan']);await until(lambda s:s['draft']=='Keep this unsent plan')
     # The same editor observes transition to a running Claude job; send is steering.
     j.status='running';j.brain='claude';await ipc('previewAgentEndpoint','ws://127.0.0.1:1');await ipc('previewAgentEndpoint',endpoint);s=await until(lambda s:s['steerable']);await click(s['apply']);await until(lambda s:not s['busy'] and 'Queued for' in s['receipt']);assert jobs.inbox[j.id][-1]=='Revised task plan from the user:\nKeep this unsent plan'
     j.brain='codex';await ipc('previewAgentEndpoint','ws://127.0.0.1:1');await ipc('previewAgentEndpoint',endpoint);s=await until(lambda s:not s['steerable']);assert not s['apply']['enabled'];await asyncio.sleep(.5);run(['grim','/home/guda/diagnostics/martin-ux-release/19-'+name+'-plan.png']);await ipc('dismiss');print('PASS',name,'native saved brief, agent-reported steps, retained draft, queued-to-running steering and Codex boundary',flush=True)
   finally:await ipc('dismiss');await ipc('previewAgentEndpoint','ws://127.0.0.1:1')
asyncio.run(main())
