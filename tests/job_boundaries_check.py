"""Real per-job policy enforcement and exact approvals; no worker or external action runs."""
import os,tempfile,time,asyncio,io,json,sys
from pathlib import Path
from unittest.mock import patch,AsyncMock
from martin import jobs as J,job_boundaries as B
class Daemon:
 cfg={'jobs_speak':False}
 def push(self,*a,**k):pass
 def log(self,*a,**k):pass
 def notice(self,*a,**k):pass
 def cue(self,*a,**k):pass
with tempfile.TemporaryDirectory() as temp,patch.object(J,'ROOT',Path(temp)/'jobs'):
 home=Path(temp);(home/'Martin').mkdir();jobs=J.Jobs(Daemon());jobs._pump=lambda:None
 for policy in ['read_only','review_changes']:
  spec=B.delegation(dict(title='Boundary '+policy,instructions='Inspect and report',policy=policy,working_dir=str(home/'Martin'),connectors=False,mission='Studio'),home)
  data=jobs.start(**spec);j=jobs.jobs[data['id']];j.status='running';j.brain='claude';j.save()
  assert jobs.gate(j.id,'Read',{'file_path':str(home/'file.txt')},str(home))['ok']
  assert jobs.gate(j.id,'Write',{'file_path':str(j.dir/'result.json'),'content':'{}'},str(home))['ok']
  assert not jobs.gate(j.id,'mcp__mail__get_messages',{},str(home))['ok']
  for tool,inp in [('Write',{'file_path':str(home/'outside.txt')}),('Bash',{'command':'python3 -c "write_anything()"'}),('Bash',{'command':'rm /tmp/example'})]:
   result=jobs.gate(j.id,tool,inp,str(home));assert not result['ok']
  if policy=='read_only':assert not jobs.pending(j)
  else:
   pending=jobs.pending(j);selected=pending[0];jobs.decide(j.id,True,selected['id']);assert jobs.gate(j.id,'Write',{'file_path':str(home/'outside.txt')},str(home))['ok'];assert not jobs.gate(j.id,'Write',{'file_path':str(home/'outside.txt')},str(home))['ok']
  j.connectors=True
  assert jobs.gate(j.id,'mcp__mail__getMessages',{},str(home))['ok']
  assert not jobs.gate(j.id,'mcp__mail__getOrCreateMessage',{},str(home))['ok']
  path=j.dir/'link';path.symlink_to(home/'outside.txt');assert not jobs.gate(j.id,'Write',{'file_path':str(path)},str(home))['ok']
  saved=json.loads((j.dir/'job.json').read_text());assert saved['policy']==policy and saved['mission']=='Studio'
 for req in [dict(title='x',instructions='x',policy='unbounded'),dict(title='x',instructions='x',policy='read_only',working_dir='/etc'),dict(title='x',instructions='x',policy='read_only',connectors='yes')]:
  try:B.delegation(req,home);raise AssertionError('Invalid boundary accepted')
  except ValueError:pass
# Every background tool, including an apparently safe Read, reaches the daemon gate.
from martin import cli
async def check_hook():
 with patch.dict(os.environ,{'MARTIN_JOB':'qa-boundary'},clear=False),patch.object(sys,'stdin',io.StringIO(json.dumps(dict(tool_name='Read',tool_input={'file_path':'notes.md'})))),patch.object(cli,'job_rpc',new=AsyncMock(return_value=dict(ok=False,reason='Task boundary'))) as rpc,patch('sys.stdout',new=io.StringIO()) as output:
  await cli.gate_hook();assert rpc.await_args.args[0]['tool']=='Read';assert json.loads(output.getvalue())['hookSpecificOutput']['permissionDecision']=='deny'
asyncio.run(check_hook())
print('PASS read/report hard denial, task-local result allowance, connector boundary, exact one-use approvals, symlink escape, private policy persistence and all-tool gate routing')
