"""Real stored definitions, subprocess effects, approval gates and durable replay refusal."""
import json,os,shlex,sys,tempfile
from pathlib import Path
from unittest.mock import patch
from platform_help import only_mine, settled
from martin import routines as R,checkpoints as K
with tempfile.TemporaryDirectory(prefix='mqa-routines-') as name:
 home=Path(name);script=home/'record.py';effects=home/'effects.txt'
 script.write_text('import sys\nfrom pathlib import Path\nwith Path(sys.argv[1]).open("a") as f:f.write(sys.argv[2]+"\\n")\n')
 def row(ident,label,risk=False):return {'id':ident,'title':label,'action':shlex.join([sys.executable,str(script),str(effects),label]),'confirmation':risk,'when':''}
 rows=[row('qa.first','First'),row('qa.review','Reviewed',True)]
 with patch.object(Path,'home',return_value=home),patch.object(K,'ROOT',home/'Martin/.checkpoints'),patch.object(K,'HOME',home),patch.dict(os.environ,{'MARTIN_OS_TEST':'1'}):
  spec=R.store({'name':'Studio start','mission':'Studio','steps':[{'id':'qa.first'},{'id':'qa.review'}],'version':'missing'},'save',rows)
  routine=spec['items'][0];assert not effects.exists() and only_mine(R.path())
  run=R.run_request({'action':'start','routine':routine['id'],'version':routine['version']},rows=rows)['run'];assert not effects.exists()
  result=R.run_request({'action':'step','run':run['id'],'index':0},rows=rows);assert result['ok'];settled(effects);assert effects.read_text()=='First\n'
  try:R.run_request({'action':'step','run':run['id'],'index':0},rows=rows);raise AssertionError('step replayed')
  except ValueError:pass
  result=R.run_request({'action':'step','run':run['id'],'index':1},rows=rows);assert result['needsApproval'] and effects.read_text()=='First\n'
  result=R.run_request({'action':'step','run':run['id'],'index':1,'confirmed':True},rows=rows);assert result['run']['status']=='done';settled(effects,'First\nReviewed\n');assert effects.read_text()=='First\nReviewed\n'
  assert R.run_request({'action':'recent','routine':routine['id']},rows=rows)['run']['id']==run['id']
  assert only_mine(R.run_path(run['id']))
  run=R.run_request({'action':'start','routine':routine['id'],'version':routine['version']},rows=rows)['run'];R.run_request({'action':'stop','run':run['id']})
  try:R.run_request({'action':'step','run':run['id'],'index':0},rows=rows);raise AssertionError('stopped run executed')
  except ValueError:pass
  run=R.run_request({'action':'start','routine':routine['id'],'version':routine['version']},rows=rows)['run']
  changed=[dict(rows[0],action='echo changed'),rows[1]]
  try:R.run_request({'action':'step','run':run['id'],'index':0},rows=changed);raise AssertionError('changed action executed')
  except ValueError:pass
  run['status']='executing';R.save_run(run)
  try:R.run_request({'action':'step','run':run['id'],'index':0},rows=rows);raise AssertionError('interrupted effect replayed')
  except ValueError:pass
  try:R.store(dict(name='Bad',steps=[{'id':'unknown'}],version=spec['version']),'save',rows);raise AssertionError('unknown action stored')
  except ValueError:pass
  from martin.command_params import rows as parameter_rows
  parameter=R.store({'name':'Tea','steps':[{'id':'os.timer','parameters':{'minutes':'7','label':'Tea $(literal)'}}],'version':spec['version']},'save',parameter_rows())
  assert parameter['items'][-1]['steps'][0]['parameters']=={'minutes':7,'label':'Tea $(literal)'}
  try:R.store(dict(name='Invalid',steps=[{'id':'os.volume','parameters':{'percent':'$(evil)'}}],version=parameter['version']),'save',parameter_rows());raise AssertionError('query became command')
  except ValueError:pass
print('PASS private stored routines, real ordered effects, exact approvals, stale catalog guard, stop/replay/interruption refusal and validated literal parameters')
