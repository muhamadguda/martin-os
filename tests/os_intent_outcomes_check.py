"""Actual search submissions: offline retention, failures, unavailable actions and mode ACKs."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import websockets

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('runtime',type=Path)
args=parser.parse_args()
runtime=args.runtime.resolve()
assert runtime.parent.parent==Path('/tmp') and runtime.parent.name.startswith('mqa-')
home=runtime.parent/'home'
env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'),XDG_RUNTIME_DIR=str(runtime),MARTIN_OS_TEST='1')
env.pop('HYPRLAND_INSTANCE_SIGNATURE',None)
def run(command):return subprocess.check_output(command,env=env,text=True,timeout=10).strip()
instance=json.loads(run(['hyprctl','instances','-j']))[0]
env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'],WAYLAND_DISPLAY=instance['wl_socket'])
def ipc(verb,*arguments):return run(['quickshell','-p',str(ROOT/'os/shell'),'ipc','call','shell',verb,*arguments])
async def call(verb,*arguments):return await asyncio.to_thread(ipc,verb,*arguments)
async def form():return json.loads(await call('intentForm'))
async def wait_for(predicate,timeout=8):
 end=time.monotonic()+timeout
 while True:
  state=await form()
  if predicate(state):return state
  assert time.monotonic()<end,state
  await asyncio.sleep(.05)
async def type_query(query):
 await call('dismiss');await call('intent');await asyncio.sleep(.3)
 await asyncio.to_thread(run,['wtype','-M','ctrl','-k','a','-m','ctrl','-k','BackSpace',query])
 return await wait_for(lambda state:state.get('text')==query and state.get('items'))
async def enter():await asyncio.to_thread(run,['wtype','-k','Return'])

async def main():
 output=Path.home()/'diagnostics/martin-ux-release/03-intent-outcomes';output.mkdir(parents=True,exist_ok=True)
 fixture=home/'.config/omarchy/extensions/omarchy-menu.jsonc';fixture.parent.mkdir(parents=True,exist_ok=True)
 original=fixture.read_bytes() if fixture.exists() else None
 fixture.write_text(json.dumps({
  'qa.failed':{'label':'QA failed command','action':'false'},
  'qa.unavailable':{'label':'QA unavailable command','action':'true','when':'false'},
  'qa.success':{'label':'QA successful command','action':'true'}}))
 received=[];mode='auto'
 async def handler(socket):
  nonlocal mode
  def state():return dict(type='state',state='idle',attention=dict(mode=mode),jobs=[])
  await socket.send(json.dumps(state()))
  async for raw in socket:
   command=json.loads(raw);received.append(command)
   if command.get('cmd')=='attention':mode=command['mode']
   await socket.send(json.dumps(state()))
 try:
  await asyncio.sleep(2)
  await call('previewReloadCommands');await asyncio.sleep(1)
  # Keep the virtual pointer outside result rows so incidental hover cannot select a row.
  monitor=json.loads(await asyncio.to_thread(run,['hyprctl','monitors','-j']))[0]
  await asyncio.to_thread(run,['/tmp/martin-qa-pointer','move','1','1',str(monitor['width']),str(monitor['height'])])
  for realm in ('halo','monolith','solace','vanguard','atlas','tide','observatory'):
   config=home/'.config/martin/os'
   for source,target in (('shell/theme.json','theme.json'),('hypr/theme.conf','hypr-theme.conf')):
    staging=config/(target+'.tmp');shutil.copy2(ROOT/'identity/themes'/realm/source,staging);staging.replace(config/target)
   await asyncio.to_thread(run,['hyprctl','reload']);await asyncio.sleep(.8)
   await call('previewAgentEndpoint','ws://127.0.0.1:1')
   end=time.monotonic()+6
   while json.loads(await call('status'))['brainOnline']:
    assert time.monotonic()<end;await asyncio.sleep(.05)
   question='What does blue feel like?'
   state=await type_query(question)
   assert state['items'][0]['kind']=='ask',state
   await enter();state=await wait_for(lambda s:s.get('failed'))
   assert state['open'] and state['text']==question and 'not been sent' in state['message'],state
   await asyncio.to_thread(run,['grim',str(output/(realm+'-offline.png'))])
   state=await type_query('QA failed command')
   assert state['items'][0]['effect'].startswith('Run installed command'),state
   await enter();state=await wait_for(lambda s:s.get('failed') and not s.get('busy'))
   assert state['open'] and state['text']=='QA failed command' and 'Could not run' in state['message'],state
   await asyncio.to_thread(run,['grim',str(output/(realm+'-failed-command.png'))])
   await type_query('QA unavailable command');await enter()
   state=await wait_for(lambda s:s.get('failed') and not s.get('busy'))
   assert state['open'] and 'unavailable' in state['message'],state
   await type_query('QA successful command');await enter()
   state=await wait_for(lambda s:'Command finished:' in s.get('message',''))
   assert not state['failed'],state
   await wait_for(lambda s:not s.get('open'),timeout=4)
   # A real WebSocket state update must confirm the mode before dismissal.
   async with websockets.serve(handler,'127.0.0.1',0) as server:
    port=server.sockets[0].getsockname()[1]
    await call('previewAgentEndpoint',f'ws://127.0.0.1:{port}')
    end=time.monotonic()+8
    while not json.loads(await call('status'))['brainOnline']:
     assert time.monotonic()<end;await asyncio.sleep(.05)
    query='Quiet mode' if mode!='quiet' else 'Listening mode'
    expected='quiet' if query=='Quiet mode' else 'engaged'
    await type_query(query);await enter()
    state=await wait_for(lambda s:'mode updated' in s.get('message',''))
    assert not state['failed'] and mode==expected,state
    await wait_for(lambda s:not s.get('open'),timeout=4)
   print('PASS',realm,'action meanings, offline query retention, failure/unavailable feedback, success dismissal and confirmed listening mode',flush=True)
 finally:
  await call('dismiss');await call('previewAgentEndpoint','ws://127.0.0.1:1')
  if original is None:fixture.unlink()
  else:fixture.write_bytes(original)
  await call('previewReloadCommands')
 assert len([command for command in received if command.get('cmd')=='attention'])==7,received

asyncio.run(main())
