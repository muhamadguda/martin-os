"""Real xdg-open on the private QA display: mapped app and exact path for source/folder."""
import asyncio,json,time
from os_intent_continuity_check import home,ipc,key,realm,run,replace,wait
async def main():
    application=home/'.local/share/applications/martin-source-qa.desktop'
    helper=home/'source-opener';record=home/'opened-source.json'
    helper.write_text('#!/usr/bin/python3\nimport json,os,sys\nfrom pathlib import Path\nPath.home().joinpath("opened-source.json").write_text(json.dumps(sys.argv[1:]))\nos.execvp("foot",["foot","--app-id=martin-source-qa","--title=Source-QA","-e","sleep","30"])\n');helper.chmod(0o700)
    application.write_text('[Desktop Entry]\nType=Application\nName=MARTIN Source QA\nExec='+str(helper)+' %f\nMimeType=text/plain;inode/directory;\nTerminal=false\n')
    mime=home/'.config/mimeapps.list';original=mime.read_bytes() if mime.exists() else None
    mime.write_text('[Default Applications]\ntext/plain=martin-source-qa.desktop\ninode/directory=martin-source-qa.desktop\n')
    async def state():return json.loads(await ipc('resourceForm'))
    async def ready():
        end=time.monotonic()+8
        while True:
            s=await state()
            if s.get('ready') and not s.get('busy'):return s
            assert time.monotonic()<end,s
            await asyncio.sleep(.1)
    m=json.loads(run(['hyprctl','monitors','-j']))[0]
    async def click(p):run(['/tmp/martin-qa-pointer','click',str(round(p['x'])),str(round(p['y'])),str(m['width']),str(m['height'])])
    try:
        for action in ['source','reveal']:
            await ipc('dismiss');await realm('halo');await ipc('intent');await asyncio.sleep(.3);await replace('Aurora');await key('-M','alt','-k','6','-m','alt');await wait(lambda s:len(s['items'])==1);await key('-k','Return');s=await ready();record.unlink(missing_ok=True);await click(s[action])
            end=time.monotonic()+10
            while not record.exists():
                assert time.monotonic()<end,(action,await state());await asyncio.sleep(.1)
            args=json.loads(record.read_text());expected=str(home/'Documents'/'Aurora project.txt') if action=='source' else str(home/'Documents');assert args==[expected],args
            while not any(c['class']=='martin-source-qa' for c in json.loads(run(['hyprctl','clients','-j']))):
                assert time.monotonic()<end;await asyncio.sleep(.1)
            for c in json.loads(run(['hyprctl','clients','-j'])):
                if c['class']=='martin-source-qa':run(['hyprctl','dispatch','closewindow','address:'+c['address']])
            print('PASS actual',action,'opens exact path in an application on the private QA display',flush=True)
    finally:
        await ipc('dismiss')
        if original is None:mime.unlink(missing_ok=True)
        else:mime.write_bytes(original)
        for c in json.loads(run(['hyprctl','clients','-j'])):
            if c['class']=='martin-source-qa':run(['hyprctl','dispatch','closewindow','address:'+c['address']])
asyncio.run(main())
