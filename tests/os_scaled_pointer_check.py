"""Actual pointer targeting and guarded arrangement on a negatively positioned scaled output."""
import asyncio,json,subprocess,time
from os_intent_continuity_check import env,home,ipc,key,realm,run,form,wait
async def main():
    conf=home.parent/'hyprland.conf';original=conf.read_text();procs=[]
    before={m['name'] for m in json.loads(run(['hyprctl','monitors','-j']))}
    run(['hyprctl','output','create','headless']);await asyncio.sleep(.5)
    added=next(m['name'] for m in json.loads(run(['hyprctl','monitors','-j'])) if m['name'] not in before)
    extra='\nmonitor = '+added+',1920x1080,-1280x0,1.5\n';conf.write_text(original+extra)
    async def click(x,y):
        monitors=json.loads(run(['hyprctl','monitors','-j']))
        left=min(m['x'] for m in monitors);top=min(m['y'] for m in monitors)
        right=max(m['x']+m['width']/m['scale'] for m in monitors);bottom=max(m['y']+m['height']/m['scale'] for m in monitors)
        run(['/tmp/martin-qa-pointer','click',str(round(x-left)),str(round(y-top)),str(round(right-left)),str(round(bottom-top))]);await asyncio.sleep(.3)
        cursor=json.loads(run(['hyprctl','cursorpos','-j']))
        assert abs(cursor['x']-x)<=3 and abs(cursor['y']-y)<=3,(x,y,cursor,monitors)
    def surface(namespace):
        rows=json.loads(run(['hyprctl','layers','-j']))
        return next(row for row in rows[added]['levels'].values() for row in row if row['namespace']==namespace)
    async def arrangement():return json.loads(await ipc('arrangementForm'))
    async def until(predicate):
        end=time.monotonic()+8
        while True:
            s=await arrangement()
            if predicate(s):return s
            assert time.monotonic()<end,s
            await asyncio.sleep(.1)
    def clients():return [c for c in json.loads(run(['hyprctl','clients','-j'])) if c['class']=='martin-scale-qa']
    try:
        for name in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
            await realm(name);run(['hyprctl','dispatch','focusmonitor',added]);await asyncio.sleep(.2)
            await ipc('intent');await asyncio.sleep(.4);await key('-M','ctrl','-k','a','-m','ctrl','-k','BackSpace','Notifications')
            state=await wait(lambda s:s.get('text')=='Notifications' and len(s.get('categoryGeometry',{}).get('buttons',[]))==5)
            await asyncio.sleep(.3);state=await form()
            panel=surface(state['categoryGeometry']['namespace']);point=next(p for p in state['categoryGeometry']['buttons'] if p['id']=='ask')
            await click(panel['x']+point['x'],panel['y']+point['y']);await wait(lambda s:s['category']=='ask')
            print('PASS',name,'actual category click on 150% output at negative origin',flush=True);await ipc('dismiss')
        await realm('halo');run(['hyprctl','dispatch','focusmonitor',added]);run(['hyprctl','dispatch','workspace','name:QA Scaled Arrangement']);run(['hyprctl','keyword','input:follow_mouse','0'])
        for i in range(3):procs.append(subprocess.Popen(['foot','--app-id=martin-scale-qa','--title=Scaled '+str(i),'-e','sleep','120'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
        end=time.monotonic()+8
        while len(clients())!=3:assert time.monotonic()<end;await asyncio.sleep(.1)
        await asyncio.sleep(1);await ipc('windows');await asyncio.sleep(.7)
        s=await arrangement();point=s['geometry']['arrange'];panel=surface('martin-halo-sheet');await click(panel['x']+point['x'],panel['y']+point['y']);await until(lambda s:s['undo'])
        positions=clients();assert all(-1280<=c['at'][0] and c['at'][0]+c['size'][0]<=0 and c['at'][1]>=0 and c['at'][1]+c['size'][1]<=720 for c in positions),positions
        # Geometry changes invalidate the previous layout receipt before any restore dispatch.
        conf.write_text(original+extra.replace('-1280x0,1.5','-1536x0,1.25'));run(['hyprctl','reload']);await asyncio.sleep(1)
        before_undo={c['address']:(c['at'],c['size']) for c in clients()};s=await arrangement();point=s['geometry']['undo'];panel=surface('martin-halo-sheet');await click(panel['x']+point['x'],panel['y']+point['y'])
        await until(lambda s:'Displays changed' in s['message'])
        assert {c['address']:(c['at'],c['size']) for c in clients()}==before_undo
        print('PASS real negative-origin arrangement and display-change undo refusal',flush=True)
    finally:
        await ipc('dismiss')
        for p in procs:
            if p.poll() is None:p.terminate()
        for p in procs:p.wait(timeout=5)
        conf.write_text(original);run(['hyprctl','output','remove',added]);run(['hyprctl','reload']);run(['hyprctl','keyword','input:follow_mouse','1'])
asyncio.run(main())
