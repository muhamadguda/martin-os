"""Route native sheets and common overlays to the focused actual output, with scaling."""
import asyncio,json,time
from pathlib import Path
from os_intent_continuity_check import home,ipc,realm,run,key,form

async def main():
    conf=home.parent/'hyprland.conf';original=conf.read_text()
    before={m['name'] for m in json.loads(run(['hyprctl','monitors','-j']))}
    run(['hyprctl','output','create','headless']);await asyncio.sleep(.6)
    names={m['name'] for m in json.loads(run(['hyprctl','monitors','-j']))}
    added=next(iter(names-before));primary=next(iter(before))
    conf.write_text(original+'\nmonitor = '+added+',1920x1080,-1280x0,1.5\n')
    run(['hyprctl','reload']);await asyncio.sleep(1)
    async def surface():return json.loads(await ipc('surfaceForm'))
    async def until(predicate):
        end=time.monotonic()+8
        while True:
            s=await surface()
            if predicate(s):return s
            assert time.monotonic()<end,s
            await asyncio.sleep(.1)
    def layers():return json.loads(run(['hyprctl','layers','-j']))
    def located(namespace):
        return [(name,row) for name,screen in layers().items() for level in screen['levels'].values() for row in level if row['namespace']==namespace]
    shots=Path('/home/guda/diagnostics/martin-ux-release/14-displays');shots.mkdir(parents=True,exist_ok=True)
    try:
        s=await until(lambda s:len(s['screens'])==2 and len(s['sheets'])==2)
        secondary=next(screen for screen in s['screens'] if screen['name']==added)
        assert secondary['width']==1280 and secondary['height']==720,(added,s)
        for name in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
            await realm(name);await until(lambda s:len(s['sheets'])==2)
            for display in [primary,added]:
                run(['hyprctl','dispatch','focusmonitor',display]);await asyncio.sleep(.2)
                for verb,mode in [('missions','missions'),('apps','apps'),('windows','windows'),('controls','controls')]:
                    await ipc('dismiss');await ipc(verb)
                    s=await until(lambda s:s['screen']==display and len([sheet for sheet in s['sheets'] if sheet['mode']])==1)
                    opened=next(sheet for sheet in s['sheets'] if sheet['mode']);assert opened==dict(screen=display,mode=mode),(name,verb,s)
                    await ipc('dismiss')
                await ipc('intent');await asyncio.sleep(.5)
                s=await until(lambda s:s['screen']==display and s['intents']==1)
                state=await form();assert state['open'],(name,display,state)
                await key('-M','ctrl','-k','a','-m','ctrl','-k','BackSpace','Notifications')
                await asyncio.sleep(.2);await key('-k','Return');await asyncio.sleep(.4)
                assert located('martin-notifications')[0][0]==display,(name,display,located('martin-notifications'))
                await ipc('dismiss')
                for verb,namespace in [('notifications','martin-notifications'),('voiceReview','martin-voice-review'),('picker','martin-picker'),('work','martin-agent-work')]:
                    await ipc(verb);await asyncio.sleep(.5)
                    rows=located(namespace);assert len(rows)==1 and rows[0][0]==display,(name,display,verb,rows)
                    if verb=='picker':run(['grim','-o',display,str(shots/(name+'-'+display+'.png'))])
                    await ipc('dismiss');await asyncio.sleep(.2)
                s=await surface();wallpaper=s['wallpapers'][display]
                assert wallpaper['x']<=0 and wallpaper['x']+wallpaper['imageWidth']>=wallpaper['screenWidth'],(name,display,wallpaper)
                assert wallpaper['y']<=0 and wallpaper['y']+wallpaper['imageHeight']>=wallpaper['screenHeight'],(name,display,wallpaper)
                print('PASS',name,display,'native routes, one intent, search action, voice/work/notifications/picker and wallpaper coverage',flush=True)
        # Removing the selected output must leave routes usable on the survivor.
        await ipc('dismiss');run(['hyprctl','output','remove',added]);await asyncio.sleep(.6)
        await until(lambda s:len(s['screens'])==1 and len(s['sheets'])==1)
        await ipc('missions');s=await until(lambda s:any(sheet['mode']=='missions' for sheet in s['sheets']))
        assert s['screen']==primary,s
        print('PASS selected-output removal and surviving realm route',flush=True)
    finally:
        await ipc('dismiss');conf.write_text(original)
        if added in {m['name'] for m in json.loads(run(['hyprctl','monitors','-j']))}:run(['hyprctl','output','remove',added])
        run(['hyprctl','reload'])
asyncio.run(main())
