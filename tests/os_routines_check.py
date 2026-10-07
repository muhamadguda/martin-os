"""Actual native builder, stored parameters, real ordered effects and per-step approvals."""
import ast,asyncio,json,os,re,shlex,time
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
import websockets
from os_intent_continuity_check import home,ipc,key,realm,run
from martin import routines as R,command_catalog as C
async def form():return json.loads(await ipc('routineForm'))
async def ready(check):
 end=time.monotonic()+12
 while True:
  s=await form()
  if check(s):return s
  assert time.monotonic()<end,s
  await asyncio.sleep(.12)
async def click(p):
 m=json.loads(run(['hyprctl','monitors','-j']))[0];assert 0<p['x']<m['width'] and 0<p['y']<m['height'],p
 run(['/tmp/martin-qa-pointer','click',str(round(p['x'])),str(round(p['y'])),str(m['width']),str(m['height'])]);await asyncio.sleep(.25)
async def edit(p,text):await click(p);await key('-M','ctrl','-k','a','-m','ctrl',text)
async def add(query,ident):
 await edit((await form())['query'],query);s=await ready(lambda s:any(p['id']==ident for p in s.get('picks',[])));await asyncio.sleep(.35);s=await form();await click(next(p['point'] for p in s['picks'] if p['id']==ident));await ready(lambda s:any(step['id']==ident for step in s.get('steps',[])))
async def main():
 menu=home/'.config/omarchy/extensions/omarchy-menu.jsonc';menu.parent.mkdir(parents=True,exist_ok=True);old=menu.read_bytes() if menu.exists() else None
 effects=home/'routine-effects.txt';script=home/'routine-record.py';script.write_text('import sys\nfrom pathlib import Path\nwith Path(sys.argv[1]).open("a") as f:f.write(sys.argv[2]+"\\n")\n')
 commands={'qa.routine.first':{'label':'QA record first','action':shlex.join(['python3',str(script),str(effects),'first'])},'qa.routine.review':{'label':'QA reviewed action','action':shlex.join(['python3',str(script),str(effects),'git push'])}}
 menu.write_text(json.dumps({'items':commands}))
 source=ast.parse(Path('martin/daemon.py').read_text());owner=next(node for node in source.body if isinstance(node,ast.ClassDef) and node.name=='Martin');methods=[node for node in owner.body if isinstance(node,ast.FunctionDef) and node.name in ('add_reminder','_reminders')]
 module=ast.Module(body=[ast.ClassDef(name='ActualWriter',bases=[],keywords=[],body=methods,decorator_list=[])],type_ignores=[]);ast.fix_missing_locations(module);ns=dict(datetime=datetime,time=time,json=json,re=re,log=lambda _:None);exec(compile(module,'actual-reminders','exec'),ns)
 writer=ns['ActualWriter']();writer.REMINDERS=home/'routine-reminders.json';writer.push=lambda:None
 connected=asyncio.Event()
 with patch.object(Path,'home',return_value=home),patch.object(C,'USER',menu),patch.dict(os.environ,{'MARTIN_OS_TEST':'1'}):
  C._CACHE=None
  async def handler(socket):
   await socket.send(json.dumps({'type':'state','state':'idle','jobs':[]}));connected.set()
   async for raw in socket:
    req=json.loads(raw)
    if req.get('cmd')=='routine':
     try:reply=await asyncio.to_thread(R.run_request,req,writer,C.catalog(user=menu))
     except (OSError,ValueError,TypeError,KeyError) as error:reply={'ok':False,'text':str(error)}
     await socket.send(json.dumps(dict(reply,type='routine_result',requestId=req['requestId'])))
  async with websockets.serve(handler,'127.0.0.1',0) as server:
   try:
    await ipc('previewReloadCommands');await ipc('previewAgentEndpoint','ws://127.0.0.1:'+str(server.sockets[0].getsockname()[1]));await asyncio.wait_for(connected.wait(),8)
    for name in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
     effects.write_text('');writer.REMINDERS.write_text('[]');await realm(name);await ipc('routines');await asyncio.sleep(.6);await click((await form())['new']);await edit((await form())['name'],'QA '+name+' studio')
     await add('set timer','os.timer');s=await ready(lambda s:len(s.get('fields',[]))==2)
     await edit(s['fields'][0],'7');await asyncio.sleep(.3);await key('-k','Tab');await key('-M','ctrl','-k','a','-m','ctrl',name+' tea $(literal)');await ready(lambda s:s['steps'][0]['parameters'].get('label')==name+' tea $(literal)')
     await add('QA record first','qa.routine.first');await add('QA reviewed action','qa.routine.review')
     s=await form();assert s['steps'][0]['parameters']=={'minutes':'7','label':name+' tea $(literal)'},s
     await key('-k','Escape');await asyncio.sleep(.2);await ipc('routines');s=await ready(lambda s:s.get('open') and len(s.get('steps',[]))==3)
     assert not effects.read_text();await click(s['save']);s=await ready(lambda s:not s.get('busy') and s.get('saved') and not s.get('dirty'))
     assert s['saved']['steps'][0]['parameters']['minutes']==7 and not effects.read_text()
     await click(s['run']);s=await ready(lambda s:not s.get('busy') and s.get('currentRun',{}).get('status')=='review')
     assert effects.read_text()=='first\n' and writer._reminders()[0]['text']==name+' tea $(literal)'
     run(['grim',f'/home/guda/diagnostics/martin-ux-release/24-{name}-approval.png'])
     await click(s['next']);s=await ready(lambda s:not s.get('busy') and s.get('currentRun',{}).get('status')=='done')
     assert effects.read_text()=='first\ngit push\n' and len(s['currentRun']['results'])==3
     ident=s['id'];runid=s['currentRun']['id'];assert R.read_run(runid)['status']=='done'
     await click(s['last']);s=await ready(lambda s:not s.get('busy'));assert s['currentRun']['id']==runid and effects.read_text()=='first\ngit push\n'
     await click(s['deleteAction']);await click((await form())['deleteAction']);await ready(lambda s:not s.get('busy') and not s.get('id'));assert all(item['id']!=ident for item in R.load()[0])
     print('PASS',name,'stored parameters/draft, actual reminder writer, ordered effects, explicit approval and durable run receipt',flush=True)
   finally:
    await ipc('dismiss');await ipc('previewAgentEndpoint','ws://127.0.0.1:1')
    if old is None:menu.unlink(missing_ok=True)
    else:menu.write_bytes(old)
    await ipc('previewReloadCommands')
asyncio.run(main())
