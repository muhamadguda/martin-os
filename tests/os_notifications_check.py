"""Actual private-bus notifications, sender actions, replacement, expiry and themed history UI."""
import asyncio
import json
import os
from pathlib import Path
import time
from os_intent_continuity_check import ROOT,env,home,ipc,key,realm,run

async def main():
    await ipc('notificationReset');await asyncio.sleep(.3)
    bus=await ipc('notificationBus');assert bus.startswith('unix:path=/tmp/dbus-') and bus!=os.environ.get('DBUS_SESSION_BUS_ADDRESS')
    sender=await asyncio.create_subprocess_exec('/usr/bin/python3',str(ROOT/'tests/notification_dbus_client.py'),bus,env=env,stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE)
    responses={};signals=[];errors=[];number=0
    async def listen():
        while raw:=await sender.stdout.readline():
            item=json.loads(raw)
            if item['type']=='response':responses[item['request']]=item
            elif item['type']=='signal':signals.append(item)
            else:errors.append(item)
    reader=asyncio.create_task(listen())
    async def request(**data):
        nonlocal number
        number+=1;data['request']=number;sender.stdin.write((json.dumps(data)+'\n').encode());await sender.stdin.drain()
        end=time.monotonic()+8
        while number not in responses:
            assert not errors,errors;assert time.monotonic()<end,(data,errors);await asyncio.sleep(.05)
        return responses[number]
    async def form():return json.loads(await ipc('notificationForm'))
    async def until(predicate):
        end=time.monotonic()+8
        while True:
            value=await form()
            if value.get('open') and value.get('ready') and predicate(value):return value
            assert time.monotonic()<end,value
            await asyncio.sleep(.1)
    async def click(point):
        monitor=json.loads(run(['hyprctl','monitors','-j']))[0]
        run(['/tmp/martin-qa-pointer','click',str(round(point['x'])),str(round(point['y'])),str(monitor['width']),str(monitor['height'])]);await asyncio.sleep(.25)
    try:
        for name in os.environ.get('MARTIN_QA_REALMS','halo,monolith,solace,vanguard,atlas,tide,observatory').split(','):
            await realm(name);await ipc('notifications');await until(lambda s:s['loaded'])
            a=await request(cmd='notify',app='QA Mail',title='Message '+name,body='<b>Source text</b> stays plain.',actions=['open','Open message'],timeout=0)
            b=await request(cmd='notify',app='QA Calendar',title='Appointment '+name,timeout=0)
            c=await request(cmd='notify',app='QA Mail',title='Second '+name,timeout=0)
            s=await until(lambda s:s['count']==3 and any(row['title']=='Message '+name for row in s['rows']) and any(row['title']=='Second '+name for row in s['rows']) and any(row['title']=='Appointment '+name for row in s['rows']))
            base_count=s['count']
            await request(cmd='notify',app='QA Mail',replace=a['id'],title='Updated '+name,body='Replacement preserves one notification.',actions=['open','Open message'],timeout=0)
            s=await until(lambda s:any(row['title']=='Updated '+name for row in s['rows']))
            assert s['count']==base_count,('replacement duplicated history',s)
            assert len([group for group in s['groups'] if group['app']=='QA Mail'])==1
            row=next(row for row in s['rows'] if row['title']=='Updated '+name)
            await click(row['point']);s=await form();row=next(row for row in s['rows'] if row['title']=='Updated '+name)
            assert row['actions'],s
            await click(row['actions'][0]['point'])
            end=time.monotonic()+5
            while not any(signal['name']=='ActionInvoked' and signal['args']==[a['id'],'open'] for signal in signals):
                assert time.monotonic()<end,signals;await asyncio.sleep(.05)
            await until(lambda s:any(row['title']=='Updated '+name and not row['active'] and not row['actions'] for row in s['rows']))
            await request(cmd='close',id=b['id']);await request(cmd='close',id=c['id'])
            s=await until(lambda s:not any(row['active'] for row in s['rows']))
            await click(s['pause']);await until(lambda s:s['quiet'])
            expiring=await request(cmd='notify',app='QA Mail',title='Expiring '+name,timeout=150)
            end=time.monotonic()+5
            while not any(signal['name']=='NotificationClosed' and signal['args']==[expiring['id'],1] for signal in signals):
                assert time.monotonic()<end,signals;await asyncio.sleep(.1)
            await until(lambda s:any(row['title']=='Expiring '+name and not row['active'] for row in s['rows']))
            await click((await form())['live']);await until(lambda s:not s['rows'])
            await click((await form())['all']);s=await until(lambda s:bool(s['rows']))
            await click(s['clear']);await until(lambda s:s['count']==0)
            await click((await form())['undo']);s=await until(lambda s:s['count']>=base_count)
            shots=Path('/home/guda/diagnostics/martin-ux-release/12-notifications');shots.mkdir(parents=True,exist_ok=True)
            await asyncio.sleep(.4);run(['grim',str(shots/(name+'.png'))])
            # Typed search operates on history, without sending an agent request.
            await click(s['search']);await key('-M','ctrl','-k','a','-m','ctrl','Updated '+name)
            await until(lambda s:len(s['rows'])==1 and s['rows'][0]['title']=='Updated '+name)
            await key('-M','ctrl','-k','a','-m','ctrl','-k','BackSpace');await until(lambda s:len(s['rows'])>1)
            await click((await form())['pause']);await until(lambda s:not s['quiet'])
            await click((await form())['clear']);await until(lambda s:s['count']==0)
            await asyncio.sleep(.3)
            history=json.loads((home/'.config/martin/os/notification-history.json').read_text());assert not history['items'] and not history['quiet'];assert (home/'.config/martin/os/notification-history.json').stat().st_mode&0o777==0o600
            print('PASS',name,'real notification replacement/grouping, sender action, expiry, live filter, clear/undo, search, banner preference and private persistence',flush=True)
        # Reload retains actual live action objects, but restart history never recreates them.
        retained=await request(cmd='notify',app='QA Reload',title='Retained live notice',actions=['open','Open retained'],timeout=0)
        await until(lambda s:any(row['title']=='Retained live notice' for row in s['rows']))
        await asyncio.sleep(.4);await ipc('notificationReload');await asyncio.sleep(1)
        await ipc('notifications');s=await until(lambda s:any(row['title']=='Retained live notice' and row['active'] for row in s['rows']))
        assert s['count']==1,s
        await request(cmd='notify',app='QA Reload',replace=retained['id'],title='Retained updated notice',actions=['open','Open retained'],timeout=0)
        await until(lambda s:s['count']==1 and any(row['title']=='Retained updated notice' for row in s['rows']))
        transient=await request(cmd='notify',app='QA Temporary',title='Transient notice',transient=True,timeout=0)
        await asyncio.sleep(.4);assert (await form())['count']==1
        await request(cmd='close',id=transient['id']);await request(cmd='close',id=retained['id'])
        s=await until(lambda s:any(not row['active'] for row in s['rows']));await click(s['clear'])
        await until(lambda s:s['count']==0)
        print('PASS hot reload preserves one live notice and replacement; transient metadata excluded',flush=True)
    finally:
        sender.stdin.close();await sender.wait();await reader;await ipc('dismiss')
asyncio.run(main())
