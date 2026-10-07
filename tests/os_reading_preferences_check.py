"""Actual persisted reading settings, keyboard focus, reduced orb motion and realm continuity."""
import asyncio,json,time
from pathlib import Path
from os_intent_continuity_check import home,ipc,key,realm,run,form
async def main():
    saved=home/'.config/martin/os/ui-preferences.json';original=saved.read_bytes() if saved.exists() else None
    async def state():return json.loads(await ipc('readingForm'))
    async def until(predicate):
        end=time.monotonic()+8
        while True:
            s=await state()
            if s.get('open') and s.get('normal') and predicate(s):return s
            assert time.monotonic()<end,s
            await asyncio.sleep(.1)
    async def click(point):
        m=json.loads(run(['hyprctl','monitors','-j']))[0]
        run(['/tmp/martin-qa-pointer','click',str(round(point['x'])),str(round(point['y'])),str(m['width']),str(m['height'])]);await asyncio.sleep(.2)
    shots=Path('/home/guda/diagnostics/martin-ux-release/15-reading');shots.mkdir(parents=True,exist_ok=True)
    try:
        for name in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
            await realm(name);await ipc('reading');s=await until(lambda s:s.get('normal',{}).get('focused'))
            await click(s['large']);await until(lambda s:s['scale']==1.25 and s['fontSize']==16)
            s=await state()
            if not s['reduced']:await click(s['motion'])
            s=await until(lambda s:s['reduced'] and s['fast']==0 and s['base']==0 and s['slow']==0)
            await until(lambda s:s['receipt']=='Preferences saved.')
            value=json.loads(saved.read_text());assert value==dict(textScale=1.25,reducedMotion=True),value
            assert s['large']['checked'] and s['motion']['checked'] and not s['normal']['checked'],s
            # Tab/Shift+Tab move between actual native controls; keyboard activates settings.
            await ipc('dismiss');await ipc('reading');await until(lambda s:s['normal']['focused'])
            await key('-k','Tab');await until(lambda s:s['medium']['focused'])
            await key('-k','Return');await until(lambda s:s['scale']==1.1)
            await key('-k','Tab');await until(lambda s:s['large']['focused'])
            await key('-k','Space');await until(lambda s:s['scale']==1.25)
            await key('-M','shift','-k','Tab','-m','shift');await until(lambda s:s['medium']['focused'])
            s=await state();assert s['large']['name']=='Largest text, 125 percent'
            assert s['pane']['x']>=0 and s['pane']['y']>=0 and s['pane']['height']<=json.loads(run(['hyprctl','monitors','-j']))[0]['height']
            run(['grim',str(shots/(name+'-settings.png'))]);await key('-k','Tab','-k','Tab','-k','Tab');s=await until(lambda s:s['back']['focused']);assert 0<s['back']['y']<json.loads(run(['hyprctl','monitors','-j']))[0]['height'];await key('-k','Escape');await asyncio.sleep(.2);assert not (await state())['open']
            # Actual renderer clock freezes, rather than merely reporting a preference flag.
            await asyncio.sleep(.2);orb=json.loads(await ipc('voiceForm'))['orb'];assert orb['reduced'] and orb['clock']==0,orb
            await asyncio.sleep(.35);assert json.loads(await ipc('voiceForm'))['orb']['clock']==0
            await ipc('intent');await asyncio.sleep(.3);await key('-M','ctrl','-k','a','-m','ctrl','-k','BackSpace','text size');await asyncio.sleep(.3)
            rows=(await form())['items'];assert rows[0]['title']=='Reading & motion',(name,rows)
            await key('-k','Return');await until(lambda s:s['scale']==1.25 and s['reduced'])
            # Invalid external edits retain the last valid view; restoring valid data recovers.
            stage=saved.with_suffix('.tmp');stage.write_text('{partial');stage.replace(saved);await until(lambda s:'invalid' in s['receipt'])
            assert (await state())['scale']==1.25
            stage.write_text(json.dumps(value));stage.replace(saved);await asyncio.sleep(.3)
            await ipc('dismiss');await ipc('controls');await asyncio.sleep(.4);run(['grim',str(shots/(name+'-controls.png'))]);await ipc('dismiss')
            print('PASS',name,'125% text, native focus/keyboard, saved preferences, actual frozen orb, search routing and invalid-file retention',flush=True)
        await ipc("notificationReload");await asyncio.sleep(.8);await ipc("reading");await until(lambda s:s["scale"]==1.25 and s["reduced"])
        print("PASS actual shell reload retains reading preferences",flush=True)
        # Turn motion back on through the actual UI and verify the renderer clock resumes.
        await ipc('reading');s=await until(lambda s:s['normal']['focused']);await click(s['motion']);await until(lambda s:not s['reduced'] and s['fast']>0)
        await asyncio.sleep(.3);assert json.loads(await ipc('voiceForm'))['orb']['clock']>0
        await click((await state())['normal']);await until(lambda s:s['scale']==1)
        print('PASS restored standard text and actual resumed orb motion',flush=True)
    finally:
        await ipc('dismiss')
        if original is not None:saved.write_bytes(original)
        elif saved.exists():saved.write_text('{"textScale":1,"reducedMotion":false}')
asyncio.run(main())
