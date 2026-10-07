"""Click arrangement/undo in all realms against real disposable windows."""
import asyncio
import json
from pathlib import Path
import subprocess
import time
import sys
from os_intent_continuity_check import home,env,ipc,realm,run,key,replace,wait

async def main():
    async def state():return json.loads(await ipc('arrangementForm'))
    async def until(predicate):
        end=time.monotonic()+6
        while True:
            value=await state()
            if predicate(value):return value
            assert time.monotonic()<end,value
            await asyncio.sleep(.1)
    async def click(point):
        monitor=json.loads(run(['hyprctl','monitors','-j']))[0]
        run(['/tmp/martin-qa-pointer','click',str(round(point['x'])),str(round(point['y'])),str(monitor['width']),str(monitor['height'])]);await asyncio.sleep(.4)
    def clients():return [c for c in json.loads(run(['hyprctl','clients','-j'])) if c['class']=='martin-arrange-qa']
    missions=home/'.config/martin/missions.json';original=missions.read_bytes();procs=[]
    try:
        for name in (sys.argv[2:] or ['halo','monolith','solace','vanguard','atlas','tide','observatory']):
            await realm(name);run(['hyprctl','keyword','input:follow_mouse','0']);run(['hyprctl','dispatch','workspace','name:QA Arrange'])
            for i in range(3):procs.append(subprocess.Popen(['foot','--app-id=martin-arrange-qa','--title=Arrangement '+str(i),'-e','sleep','180'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
            end=time.monotonic()+8
            while len(clients())!=3:
                assert time.monotonic()<end;await asyncio.sleep(.1)
            await asyncio.sleep(1)
            # Use actual floating positions as the prior arrangement.
            before={}
            for i,c in enumerate(clients()):
                run(['hyprctl','dispatch','setfloating','address:'+c['address']]);run(['hyprctl','dispatch','resizewindowpixel',f'exact 520 300,address:{c["address"]}']);run(['hyprctl','dispatch','movewindowpixel',f'exact {80+i*30} {80+i*40},address:{c["address"]}'])
            await asyncio.sleep(1);before={c['address']:c for c in clients()}
            await ipc('windows');await asyncio.sleep(1)
            s=await state();await click(s['geometry']['arrange']);await until(lambda s:s['undo'])
            arranged=clients();assert len(arranged)==3
            assert len({tuple(c['at']) for c in arranged})==3,arranged
            assert all(c['floating'] for c in arranged)
            shots=Path('/home/guda/diagnostics/martin-ux-release/10-arrangement');shots.mkdir(parents=True,exist_ok=True)
            run(['grim',str(shots/(name+'.png'))])
            await click((await state())['geometry']['undo']);await until(lambda s:'restored' in s['message'])
            await asyncio.sleep(.7)
            for c in clients():assert all(abs(a-b)<=2 for field in ['at','size'] for a,b in zip(c[field],before[c['address']][field])),(name,c,before[c['address']])
            # A user adjustment invalidates undo instead of overwriting it.
            await click((await state())['geometry']['arrange']);await until(lambda s:s['undo']);await asyncio.sleep(.4)
            first=clients()[0];run(['hyprctl','dispatch','movewindowpixel',f'exact 37 63,address:{first["address"]}']);await asyncio.sleep(.05)
            await click((await state())['geometry']['undo']);await until(lambda s:'changed since' in s['message'])
            assert next(c for c in clients() if c['address']==first['address'])['at']==[37,63]
            # External edits refresh without an explicit shell reload; malformed writes retain last goal.
            data=json.loads(missions.read_text());data['QA Arrange']=dict(goal='External goal '+name,created=1)
            stage=missions.with_suffix('.tmp');stage.write_text(json.dumps(data));stage.replace(missions)
            await until(lambda s:s['goal']=='External goal '+name)
            missions.write_text('{incomplete');await until(lambda s:bool(s['missionError']))
            assert (await state())['goal']=='External goal '+name
            stage.write_text(json.dumps(data));stage.replace(missions);await until(lambda s:not s['missionError'])
            # Return through the search route restores the last surviving focused app.
            await ipc('dismiss');await asyncio.sleep(.4);monitor=json.loads(run(['hyprctl','monitors','-j']))[0]
            run(['/tmp/martin-qa-pointer','move','1','1',str(monitor['width']),str(monitor['height'])])
            run(['hyprctl','dispatch','focuswindow','address:'+first['address']]);await asyncio.sleep(.9)
            assert json.loads(run(['hyprctl','activewindow','-j']))['address']==first['address'],('fixture focus failed',name,json.loads(run(['hyprctl','activewindow','-j'])),first)
            run(['hyprctl','dispatch','workspace','1']);await asyncio.sleep(.8)
            run(['/tmp/martin-qa-pointer','move','1','1',str(monitor['width']),str(monitor['height'])]);await ipc('intent');await asyncio.sleep(.3);await replace('QA Arrange');await key('-k','Return');await wait(lambda s:not s['open']);await asyncio.sleep(.5)
            active=json.loads(run(['hyprctl','activewindow','-j']));assert active['address']==first['address'],(name,'focus continuity',active,first)
            # Arranging this mission leaves minimized and fullscreen windows untouched.
            await ipc('dismiss');current=clients();hidden=current[0];full=current[1]
            run(['hyprctl','dispatch','movetoworkspacesilent','special:martin-hidden,address:'+hidden['address']])
            run(['hyprctl','dispatch','focuswindow','address:'+full['address']]);run(['hyprctl','dispatch','fullscreenstate','2 2']);await asyncio.sleep(.8)
            before_special={c['address']:c for c in clients() if c['address'] in [hidden['address'],full['address']]}
            assert before_special[full['address']]['fullscreen'],before_special
            await ipc('windows');await asyncio.sleep(.8);await click((await state())['geometry']['arrange']);await asyncio.sleep(1.1)
            for c in clients():
                if c['address'] in before_special:
                    old=before_special[c['address']];assert c['workspace']==old['workspace'] and c['at']==old['at'] and c['size']==old['size'] and c['fullscreen']==old['fullscreen'],(name,'protected window changed',c,old)
            await ipc('dismiss')
            await asyncio.sleep(.5)
            for proc in procs:proc.terminate()
            for proc in procs:proc.wait(timeout=5)
            procs=[];await asyncio.sleep(.4)
            print('PASS',name,'arrangement/undo, moved-window guard, focus continuity, fullscreen/minimized protection and live/invalid mission updates',flush=True)
    finally:
        for proc in procs:
            if proc.poll() is None:proc.terminate()
        missions.write_bytes(original);await ipc('dismiss');run(['hyprctl','keyword','input:follow_mouse','1']);run(['hyprctl','dispatch','workspace','1'])
asyncio.run(main())
