"""Saved catalog actions with reviewed parameters and durable, non-replaying run receipts."""
import hashlib,json,os,threading,time,uuid
from pathlib import Path
from martin import command_catalog as C,command_params as A,memory_policy as P
_LOCK=threading.RLock()
def path():return Path.home()/'.config/martin/routines.json'
def runs():return Path.home()/'.local/share/martin/routine-runs'
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def load():
 if path().is_symlink() or (path().exists() and path().stat().st_size>1_000_000):raise ValueError('Routine storage is unavailable.')
 try:
  raw=path().read_text();value=json.loads(raw)
 except FileNotFoundError:return [],'missing'
 if not isinstance(value,list) or len(value)>30 or any(not isinstance(v,dict) or not isinstance(v.get('id'),str) for v in value):raise ValueError('Saved routines could not be read.')
 for item in value:
  if not isinstance(item.get('name'),str) or not isinstance(item.get('steps'),list) or not 1<=len(item['steps'])<=8 or any(not isinstance(step,dict) or not isinstance(step.get('id'),str) or not isinstance(step.get('parameters'),dict) for step in item['steps']) or item.get('version')!=digest({k:v for k,v in item.items() if k!='version'}):raise ValueError('A saved routine changed outside its editor. Restore its saved definition before running.')
 return value,hashlib.sha256(raw.encode()).hexdigest()
def row_version(row):return digest({k:row.get(k) for k in ('id','title','action','parameters','confirmation','when')})
def validate(request,rows=None):
 rows=C.catalog() if rows is None else rows
 name=request.get('name');steps=request.get('steps');mission=request.get('mission','')
 if not isinstance(name,str) or not name.strip() or len(name)>80:raise ValueError('Name this routine with 1–80 characters.')
 if not isinstance(mission,str) or len(mission)>100:raise ValueError('Invalid mission.')
 if not isinstance(steps,list) or not 1<=len(steps)<=8:raise ValueError('Choose 1–8 stored actions.')
 result=[]
 for step in steps:
  if not isinstance(step,dict):raise ValueError('Invalid routine step.')
  row=next((r for r in rows if r['id']==step.get('id')),None)
  if row is None:raise ValueError('A stored action is no longer available.')
  parameters=A.validate(row['id'],step.get('parameters')) if row.get('parameters') else {}
  if not row.get('parameters') and step.get('parameters') not in (None,{}):raise ValueError('This action has no parameters.')
  result.append({'id':row['id'],'title':row['title'],'parameters':parameters,'catalogVersion':row_version(row),'confirmation':bool(row.get('confirmation'))})
 return {'name':name.strip(),'mission':mission,'steps':result}
def store(request,action,rows=None):
 with P.lock():
  items,version=load()
  if request.get('version')!=version:raise ValueError('Saved routines changed. Reload before saving.')
  ident=request.get('id') or uuid.uuid4().hex[:16];current=next((v for v in items if v['id']==ident),None)
  if action=='delete':
   if not current or request.get('confirmed') is not True:raise ValueError('Review deletion of this saved routine.')
   items=[v for v in items if v['id']!=ident]
  else:
   spec=validate(request,rows);spec.update(id=ident,updated=time.time());spec['version']=digest(spec)
   items=[v for v in items if v['id']!=ident]+[spec]
   if len(items)>30:raise ValueError('The routine library supports up to 30 routines.')
  from martin import checkpoints as K
  K.save([path()],'Routine edit',turn='routine-'+uuid.uuid4().hex[:12])
  P.atomic(path(),json.dumps(items,ensure_ascii=False,indent=2))
  return {'ok':True,'items':items,'version':load()[1],'id':ident,'text':'Routine deleted; its previous file is available in file recovery.' if action=='delete' else 'Routine saved. No action has run.'}
def run_path(ident):
 if not isinstance(ident,str) or len(ident)!=32 or not all(c in '0123456789abcdef' for c in ident):raise ValueError('Invalid run identity.')
 return runs()/(ident+'.json')
def save_run(run):P.atomic(run_path(run['id']),json.dumps(run,ensure_ascii=False,indent=2))
def read_run(ident):
 file=run_path(ident)
 if file.is_symlink() or file.stat().st_size>1_000_000:raise ValueError('Run receipt is unavailable.')
 value=json.loads(file.read_text())
 if value.get('id')!=ident or type(value.get('next')) is not int or not isinstance(value.get('results'),list) or value['next']!=len(value['results']) or any(result.get('index')!=i for i,result in enumerate(value['results'])):raise ValueError('Run receipt identity or step history changed.')
 return value
def run_request(request,daemon=None,rows=None):
 with _LOCK:
  action=request.get('action');items,_=load()
  if action=='start':
   routine=next((v for v in items if v['id']==request.get('routine')),None)
   if not routine:raise ValueError('Choose a saved routine.')
   if request.get('version')!=routine['version']:raise ValueError('This routine changed. Review its latest steps.')
   run={'id':uuid.uuid4().hex,'routine':routine,'next':0,'status':'paused','results':[],'created':time.time()};save_run(run)
   return {'ok':True,'run':run,'text':'Reviewed routine is ready.'}
  if action=='recent':
   recent=[]
   for file in sorted(runs().glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:30]:
    try:
     run=read_run(file.stem)
     if run['routine']['id']==request.get('routine'):recent.append(run)
    except (OSError,ValueError,KeyError):continue
   return {'ok':True,'run':recent[0] if recent else None,'text':'Last saved run receipt.' if recent else 'No saved run yet.'}
  run=read_run(request.get('run'));routine=run['routine']
  if action=='status':return {'ok':True,'run':run,'text':'Saved run receipt.'}
  if action=='stop':
   if run['status'] not in ('done','failed'):run['status']='stopped';save_run(run)
   return {'ok':True,'run':run,'text':'Stopped future steps. Started actions keep their current state.'}
  if action!='step':raise ValueError('Unknown routine action.')
  if run['status'] not in ('paused','review'):raise ValueError('This run cannot replay a step. Review its saved receipt.')
  index=request.get('index')
  if type(index) is not int or index!=run['next'] or not 0<=index<len(routine['steps']):raise ValueError('This step was already consumed or is not next.')
  current=next((v for v in items if v['id']==routine['id']),None)
  if not current or current['version']!=routine['version']:raise ValueError('This routine changed. Start a newly reviewed run.')
  step=routine['steps'][index];rows=C.catalog() if rows is None else rows;row=next((r for r in rows if r['id']==step['id']),None)
  if not row or row_version(row)!=step['catalogVersion']:raise ValueError('The stored action changed. Edit and review the routine again.')
  if row.get('confirmation') and request.get('confirmed') is not True:
   run['status']='review';save_run(run);return {'ok':True,'run':run,'needsApproval':True,'text':'Review this action before approving: '+row['title']}
  run['status']='executing';save_run(run) # An interrupted or unacknowledged effect is never replayed.
  try:result=A.execute(step['id'],step['parameters'],daemon) if row.get('parameters') else C.run_report(step['id'],rows)
  except Exception:result={'ok':False,'state':'unconfirmed','text':'The action outcome could not be confirmed. Inspect it before starting another run.'}
  run['results'].append(dict(result,index=index,id=step['id'],title=step['title']));run['next']=index+1
  run['status']='failed' if not result.get('ok') else 'done' if run['next']==len(routine['steps']) else 'paused';save_run(run)
  return {'ok':bool(result.get('ok')),'run':run,'text':result.get('text','No action outcome was received.'),'started':result.get('state')=='started'}
def main():
 import sys
 try:
  action=sys.argv[1];request=json.loads(sys.stdin.read(30001) or '{}') if action!='list' else {}
  if action=='list':items,version=load();result={'ok':True,'items':items,'version':version,'text':'Saved routines · no action runs on opening'}
  elif action in ('save','delete'):result=store(request,action)
  else:result=run_request(dict(request,action=action))
 except (OSError,ValueError,TypeError,KeyError,IndexError) as error:result={'ok':False,'text':str(error)}
 print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
