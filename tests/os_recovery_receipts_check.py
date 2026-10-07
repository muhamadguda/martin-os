"""Actual partial recovery, preview retry, completed-file preservation and copied path."""
import asyncio,json,tempfile,time
from pathlib import Path
from unittest.mock import patch
import websockets
from martin import checkpoints as C,checkpoint_review as V
from os_intent_continuity_check import home,ipc,realm,run
async def form():return json.loads(await ipc('workForm'))
async def ready(check):
 end=time.monotonic()+8
 while True:
  s=await form()
  if check(s):return s
  assert time.monotonic()<end,s
  await asyncio.sleep(.1)
async def click(p):
 m=json.loads(run(['hyprctl','monitors','-j']))[0]
 assert p and 0<p['x']<m['width'] and 0<p['y']<m['height'],p
 run(['/tmp/martin-qa-pointer','click',str(round(p['x'])),str(round(p['y'])),str(m['width']),str(m['height'])]);await asyncio.sleep(.25)
async def main():
 with tempfile.TemporaryDirectory(prefix='martin-receipts-') as name,patch.object(C,'ROOT',Path(name)/'checkpoints'),patch.object(C,'HOME',Path(name)):
  first=None;fail=True;connected=asyncio.Event();received=[]
  original=C.shutil.copy2
  def fail_one(source,target,*a,**k):
   if Path(target)==first:raise OSError('Isolated failed restore')
   return original(source,target,*a,**k)
  async def handler(socket):
   nonlocal fail
   await socket.send(json.dumps({'type':'state','state':'idle','jobs':[]}));connected.set()
   async for raw in socket:
    command=json.loads(raw);received.append(command)
    if command.get('cmd')=='checkpoint':
     if command.get('action')=='undo' and fail:
      with patch.object(C.shutil,'copy2',side_effect=fail_one):result=V.request(command)
      fail=False
     else:result=V.request(command)
     await socket.send(json.dumps(result))
  async with websockets.serve(handler,'127.0.0.1',0) as server:
   try:
    await ipc('previewAgentEndpoint','ws://127.0.0.1:'+str(server.sockets[0].getsockname()[1]));await asyncio.wait_for(connected.wait(),8);await ready(lambda s:s.get('online'));await asyncio.sleep(.5)
    for name in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
     await realm(name);base=C.HOME/name;base.mkdir();first=base/'one.txt';second=base/'two.txt'
     first.write_text('before one');second.write_text('before two');turn='qa-recovery-'+name
     C.save([first,second],'Edit',turn);first.write_text('after one');second.write_text('after two');fail=True
     await ipc('work');await asyncio.sleep(.7);await click((await form())['recovery']);await asyncio.sleep(.3);assert (await form())['filesMode'],((await form()),received)
     s=await ready(lambda s:not s.get('waiting') and any(r and r['id']==turn for r in s.get('choices',[])))
     await click(next(r for r in s['choices'] if r and r['id']==turn));s=await ready(lambda s:s.get('review') and not s.get('waiting'))
     await click(s['copyRecovery']);await ready(lambda s:s.get('receipt')=='Recovery folder path copied.');assert run(['wl-paste','--no-newline'])==str(C.ROOT/turn)
     await click((await form())['undo']);s=await ready(lambda s:'Partly recovered:' in s.get('receipt','') and not s.get('waiting'))
     assert first.read_text()=='after one' and second.read_text()=='before two'
     second.write_text('newer independent edit')
     await click(next(r for r in s['choices'] if r and r['id']==turn));s=await ready(lambda s:s.get('review') and not s.get('waiting'))
     assert sum(e['action']=='already recovered' for e in s['review']['files'])==1
     run(['grim',f'/home/guda/diagnostics/martin-ux-release/22-{name}-retry.png'])
     await click(s['undo']);s=await ready(lambda s:s.get('receipt','').startswith('Undone:') and not s.get('waiting'))
     assert first.read_text()=='before one' and second.read_text()=='newer independent edit' and (C.ROOT/turn/'UNDONE').exists()
     print('PASS',name,'partial receipt, copied path, explicit retry and completed-file preservation',flush=True)
   finally:await ipc('dismiss');await ipc('previewAgentEndpoint','ws://127.0.0.1:1')
asyncio.run(main())
