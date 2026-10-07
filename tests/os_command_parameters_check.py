"""Real search parameter forms, validation, retained edits, hardware failure and timer ack."""
import asyncio,json,time,sys
import websockets
from os_intent_continuity_check import ipc,key,realm,run,form,replace,wait
async def main():
 async def state():return json.loads(await ipc('parameterForm'))
 async def until(predicate):
  end=time.monotonic()+8
  while True:
   s=await state()
   if s.get('open') and s.get('fields') and predicate(s):return s
   assert time.monotonic()<end,s
   await asyncio.sleep(.1)
 m=json.loads(run(['hyprctl','monitors','-j']))[0]
 async def click(p):run(['/tmp/martin-qa-pointer','click',str(round(p['x'])),str(round(p['y'])),str(m['width']),str(m['height'])]);await asyncio.sleep(.15)
 received=[]
 async def handler(socket):
  await socket.send(json.dumps(dict(type='state',state='idle',jobs=[])))
  async for raw in socket:
   cmd=json.loads(raw);received.append(cmd)
   if cmd.get('cmd')=='parameter_command':
    assert cmd['id']=='os.timer' and cmd['parameters']=={'minutes':'7','label':'Tea time'}
    await socket.send(json.dumps(dict(type='parameter_command_result',requestId=cmd['requestId'],ok=True,state='completed',text='Reminder saved for the test time.')))
 try:
  await ipc('previewReloadCommands');await asyncio.sleep(.6)
  for name in (sys.argv[2:] or ['halo','monolith','solace','vanguard','atlas','tide','observatory']):
   await realm(name);await ipc('intent');await asyncio.sleep(.3);await replace('volume 35');s=await wait(lambda s:s['items'][0]['title']=='Set volume');await key('-k','Return');s=await until(lambda s:s['id']=='os.volume');assert s['values']=={'percent':'35'},s;await asyncio.sleep(.6);run(['grim','/home/guda/diagnostics/martin-ux-release/18-'+name+'-parameters.png'])
   await click(s['fields'][0]);await key('-M','ctrl','-k','a','-m','ctrl','101');s=await until(lambda s:s['values']=={'percent':'101'});assert not s['run']['enabled'],s
   await key('-M','ctrl','-k','a','-m','ctrl','42');s=await until(lambda s:s['run']['enabled']);await click(s['run']);s=await until(lambda s:s['failed']);assert 'disabled' in s['receipt'] and s['values']=={'percent':'42'},s
   await key('-k','Escape');await ipc('intent');await asyncio.sleep(.3);await replace('Set volume');await key('-k','Return');s=await until(lambda s:s['id']=='os.volume');assert s['values']=={'percent':'42'},s
   await key('-k','Escape');await ipc('intent');await asyncio.sleep(.3);await replace('timer 7 Tea time');await key('-k','Return');s=await until(lambda s:s['id']=='os.timer');assert s['values']=={'minutes':'7','label':'Tea time'},s
   await ipc('previewAgentEndpoint','ws://127.0.0.1:1');s=await until(lambda s:not s['run']['enabled'])
   received.clear()
   async with websockets.serve(handler,'127.0.0.1',0) as server:
    await ipc('previewAgentEndpoint',f'ws://127.0.0.1:{server.sockets[0].getsockname()[1]}');s=await until(lambda s:s['run']['enabled']);assert not any(c.get('cmd')=='parameter_command' for c in received);await click(s['run']);s=await until(lambda s:s['receipt']=='Reminder saved for the test time.');assert len([c for c in received if c.get('cmd')=='parameter_command'])==1
   await key('-k','Escape');print('PASS',name,'typed values, range validation, truthful hardware outcome, retained edits, offline timer and exact ack',flush=True)
 finally:await ipc('dismiss');await ipc('previewAgentEndpoint','ws://127.0.0.1:1')
asyncio.run(main())
