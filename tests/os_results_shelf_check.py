"""Real native shelf, explicit filing and complete offline structured reading."""
import asyncio,json,time
from pathlib import Path
from os_intent_continuity_check import home,ipc,key,realm,run

async def form(name):return json.loads(await ipc(name))
async def ready(name,check):
    until=time.monotonic()+10
    while True:
        s=await form(name)
        if check(s):return s
        assert time.monotonic()<until,s
        await asyncio.sleep(.12)
async def main():
    root=home/'Martin/artifacts';root.mkdir(parents=True,exist_ok=True)
    blocks=[{'type':'text','text':'**Delivery ready**. Saved locally; no connection required.'},{'type':'stats','items':[{'label':'Checks','value':'7/7'},{'label':'Status','value':'Ready'}]},{'type':'table','columns':['Realm','Keyboard','Pointer'],'rows':[['Halo',True,True],['Atlas',True,True]]},{'type':'chart','title':'Frame budget','labels':['A','B','C'],'series':[{'values':[12,8,6]}]},{'type':'steps','title':'Next steps','items':[{'title':'Read the source','text':'Inspect the complete artifact.'}]},{'type':'code','lang':'python','code':'print("ready")'},{'type':'sources','items':[{'title':'Local source','url':'https://example.com'}]}]
    monitor=json.loads(run(['hyprctl','monitors','-j']))[0]
    async def click(p):
        monitor=json.loads(run(['hyprctl','monitors','-j']))[0]
        assert 0<p['x']<monitor['width'] and 0<p['y']<monitor['height'],p
        run(['/tmp/martin-qa-pointer','click',str(round(p['x'])),str(round(p['y'])),str(monitor['width']),str(monitor['height'])]);await asyncio.sleep(.25)
    try:
        for name in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
            path=root/('qa-shelf-'+name+'.json');art={'id':path.stem,'title':'Premium '+name+' outcome','subtitle':'A complete structured result','created':'2026-10-07 17:30','blocks':blocks};path.write_text(json.dumps(art))
            await realm(name);await ipc('previewAgentEndpoint','ws://127.0.0.1:1');await ipc('results')
            s=await ready('resultsForm',lambda s:s.get('open') and s.get('ready'));await click(s['unassigned'])
            s=await ready('resultsForm',lambda s:any(i['artifactId']==path.stem for i in s.get('items',[])))
            row=next(r for r in s['rows'] if r['id']=='output:'+path.stem);await click(row['file'])
            s=await ready('resultsForm',lambda s:s.get('ready') and all(i['artifactId']!=path.stem for i in s.get('items',[])))
            saved=json.loads(path.read_text());assert saved['mission']==s['mission'] and saved['blocks']==blocks
            await click(s['current']);s=await ready('resultsForm',lambda s:any(i['artifactId']==path.stem for i in s.get('items',[])))
            row=next(r for r in s['rows'] if r['id']=='output:'+path.stem);assert not row['file']['enabled']
            await click(row['unassign']);await ready('resultsForm',lambda s:s.get('ready') and all(i['artifactId']!=path.stem for i in s.get('items',[])))
            assert json.loads(path.read_text())['mission']==''
            s=await form('resultsForm');await click(s['unassigned']);s=await ready('resultsForm',lambda s:any(i['artifactId']==path.stem for i in s.get('items',[])))
            await click(next(r for r in s['rows'] if r['id']=='output:'+path.stem)['file'])
            s=await ready('resultsForm',lambda s:s.get('ready') and all(i['artifactId']!=path.stem for i in s.get('items',[])));assert 'Saved in' in s['receipt']
            await click(s['current']);s=await ready('resultsForm',lambda s:any(i['artifactId']==path.stem for i in s.get('items',[])))
            row=next(r for r in s['rows'] if r['id']=='output:'+path.stem);await asyncio.sleep(.5)
            run(['grim',f'/home/guda/diagnostics/martin-ux-release/21-{name}-shelf.png'])
            await click(row['read']);s=await ready('resourceForm',lambda s:s.get('ready') and s.get('rich') and not s.get('busy'))
            assert set(s['types'])=={b['type'] for b in blocks} and s['source']['enabled'],s
            await asyncio.sleep(.8);run(['grim',f'/home/guda/diagnostics/martin-ux-release/21-{name}-result.png'])
            assert s['scrollMaximum']>0,s
            await key('-k','Page_Down');await asyncio.sleep(.3);s=await form('resourceForm');assert s['scroll']>0,s
            await key('-k','Escape');await asyncio.sleep(.2);assert not (await form('resourceForm'))['open']
            print('PASS',name,'offline shelf, explicit mission filing, structured result and Escape',flush=True)
    finally:await ipc('dismiss')
if __name__=="__main__":asyncio.run(main())
