"""Verify actual previews, frozen MRU, close-safe selection and Alt release in every realm."""
import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path
from os_intent_continuity_check import env,ipc,key,realm,run

async def main():
    procs=[]
    async def form():return json.loads(await ipc('windowForm'))
    async def until(predicate):
        end=time.monotonic()+6
        while True:
            s=await form()
            if (not s.get("open") or s.get("ready")) and predicate(s):return s
            assert time.monotonic()<end,s
            await asyncio.sleep(.1)
    def clients():return [c for c in json.loads(run(['hyprctl','clients','-j'])) if c['class']=='martin-switch-qa']
    def active():return json.loads(run(['hyprctl','activewindow','-j'])).get('address')
    async def accepted(address):
        await until(lambda s:not s['open']);await asyncio.sleep(.4);assert active()==address,(address,active())
    try:
        for name in (sys.argv[2:] or ['halo','monolith','solace','vanguard','atlas','tide','observatory']):
            await realm(name);run(['hyprctl','keyword','input:follow_mouse','0']);run(['hyprctl','dispatch','workspace','name:QA Switching'])
            monitor=json.loads(run(['hyprctl','monitors','-j']))[0]
            run(['/tmp/martin-qa-pointer','move','1','1',str(monitor['width']),str(monitor['height'])])
            for i in range(4):procs.append(subprocess.Popen(['foot','--app-id=martin-switch-qa','--title=Switch '+str(i),'-e','sleep','180'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
            end=time.monotonic()+8
            while len(clients())<4:
                assert time.monotonic()<end;await asyncio.sleep(.1)
            await asyncio.sleep(1)
            addresses=[c['address'] for c in clients()]
            for address in addresses:run(['hyprctl','dispatch','focuswindow','address:'+address]);await asyncio.sleep(.2)
            await asyncio.sleep(.8);original=active()
            await ipc('cycle');s=await until(lambda s:s['open'] and len(s.get('order',[]))==4)
            selected=s['order'][s['selected']];assert s['selected']==1 and selected!='address:'+original,s
            if name=='observatory':await until(lambda s:s.get('preview'))
            else:await until(lambda s:any(row.get('preview') for row in s['rows']))
            shots=Path('/home/guda/diagnostics/martin-ux-release/11-switching');shots.mkdir(parents=True,exist_ok=True);run(['grim',str(shots/(name+'-'+str(monitor['width'])+'.png'))])
            # Repeated Alt+Tab keeps the order and releasing Alt accepts the shown selection.
            order=s['order'];expected=(s['selected']+1)%len(order)
            typing=asyncio.create_task(key('-M','alt','-P','Alt_L','-k','Tab','-s','900','-p','Alt_L','-m','alt'))
            await asyncio.sleep(.35);s=await form()
            assert s['open'] and s['order']==order and s['selected']==expected,(name,'Alt+Tab must advance once',s,expected)
            chosen=s['order'][s['selected']].removeprefix('address:');await typing;await accepted(chosen)
            # The reverse shortcut advances once and returns to the shown app on Alt release.
            await ipc('cycle');s=await until(lambda s:s['open'] and len(s.get('order',[]))==4)
            order=s['order'];expected=(s['selected']-1)%len(order)
            typing=asyncio.create_task(key('-M','alt','-M','shift','-P','Alt_L','-k','Tab','-s','900','-p','Alt_L','-m','shift','-m','alt'))
            await asyncio.sleep(.35);s=await form()
            assert s['open'] and s['order']==order and s['selected']==expected,(name,'Reverse must advance once',s,expected)
            chosen=s['order'][s['selected']].removeprefix('address:');await typing;await accepted(chosen)
            # Escape dismisses without committing another selection.
            original=active();await ipc('cycle');await until(lambda s:s['open']);await key('-k','Escape');await accepted(original)
            # Closing an earlier card retains the selected window's identity, even when its index shifts.
            await ipc('windows');await until(lambda s:s['open'] and s['selected']==0);await key('-k','Home','-k','Right','-k','Right');s=await until(lambda s:s['selected']==2)
            target=s['order'][s['selected']];earlier=s['order'][0];assert target!=earlier,s
            run(['hyprctl','dispatch','closewindow',earlier]);await until(lambda s:len(s['order'])==3)
            s=await form();assert s['selectedAddress']==target and s['order'][s['selected']]==target,(name,'selection changed after close',s,target)
            await key('-k','Return');await accepted(target.removeprefix('address:'))
            # A minimized app participates in cycling and returns with one Enter.
            hidden=next(c for c in clients() if c['address']!=active());run(['hyprctl','dispatch','movetoworkspacesilent','special:martin-hidden,address:'+hidden['address']]);await asyncio.sleep(.5)
            await ipc('cycle');s=await until(lambda s:s['open']);end=time.monotonic()+5
            while s['order'][s['selected']]!='address:'+hidden['address']:
                await ipc('cycle');await asyncio.sleep(.25);s=await form();assert time.monotonic()<end,s
            await key('-k','Return');await accepted(hidden['address'])
            assert next(c for c in clients() if c['address']==hidden['address'])['workspace']['name']=='QA Switching'
            await ipc('dismiss');await asyncio.sleep(.4)
            for proc in procs:
                if proc.poll() is None:proc.terminate()
            for proc in procs:proc.wait(timeout=5)
            procs=[];await asyncio.sleep(.4)
            print('PASS',name,'real preview, frozen MRU, Alt release, Escape, close-safe selection and minimized restore',flush=True)
    finally:
        await ipc('dismiss');await asyncio.sleep(.3)
        for proc in procs:
            if proc.poll() is None:proc.terminate()
        run(['hyprctl','keyword','input:follow_mouse','1']);run(['hyprctl','dispatch','workspace','1'])
asyncio.run(main())
