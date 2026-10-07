"""Every supported saved block instantiates offline, including keyboard scroll to the end."""
import asyncio,json,time
from os_intent_continuity_check import home,ipc,key,realm,run
from os_results_shelf_check import ready
async def main():
 root=home/'Martin/artifacts';path=root/'qa-all-blocks.json'
 blocks=[{'type':kind,'title':kind.title(),'text':'Saved '+kind+' content','items':[]} for kind in 'text image gallery chart table options sources stats callout steps checklist list timeline code quote keyvalue hero progress timer media profile'.split()]
 by={b['type']:b for b in blocks}
 by['chart'].update(labels=['A','B'],series=[{'values':[4,8]}]);by['table'].update(columns=['A','B'],rows=[['saved',True]])
 by['gallery']['images']=[{'src':'https://invalid.test/remote.jpg','caption':'Not fetched'}]
 by['options']['items']=[{'title':'Saved option','text':'Display only'}];by['stats']['items']=[{'label':'Saved','value':'Yes'}]
 by['timer']['until']='2026-01-01T00:00:00Z';by['profile']['name']='Saved profile';by['code']['code']='echo saved'
 path.write_text(json.dumps({'id':path.stem,'title':'Complete saved result','blocks':blocks}))
 try:
  for name in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
   await realm(name);await ipc('results');s=await ready('resultsForm',lambda s:s.get('ready') and s.get('open'))
   monitor=json.loads(run(['hyprctl','monitors','-j']))[0]
   def click(p):run(['/tmp/martin-qa-pointer','click',str(round(p['x'])),str(round(p['y'])),str(monitor['width']),str(monitor['height'])])
   click(s['all']);await asyncio.sleep(.25);s=json.loads(await ipc('resultsForm'))
   click(next(r for r in s['rows'] if r['id']=='output:'+path.stem)['read'])
   s=await ready('resourceForm',lambda s:s.get('rich') and len(s.get('types',[]))==21)
   assert set(s['types'])==set(by)
   await key('-k','Page_Down','-k','Page_Down','-k','Page_Down','-k','Page_Down','-k','Page_Down','-k','Page_Down','-k','Page_Down','-k','Page_Down');await asyncio.sleep(.3)
   s=json.loads(await ipc('resourceForm'));assert s['scroll']>0
   print('PASS',name,'all 21 block delegates instantiated offline',flush=True)
 finally:await ipc('dismiss')
asyncio.run(main())
