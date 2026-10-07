"""Recovery collisions, partial failure/retry and exact gated-job snapshots."""
import asyncio,io,json,os,tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch,AsyncMock
from martin import checkpoints as C,checkpoint_review as V,cli
with tempfile.TemporaryDirectory(prefix='martin-recovery-') as name:
 root=Path(name)
 with patch.object(C,'ROOT',root/'checkpoints'),patch.object(C,'HOME',root):
  files=[root/'first'/'same.txt',root/'second'/'same.txt']
  C.save(files,'Write','created')
  for i,p in enumerate(files):p.parent.mkdir();p.write_text('new '+str(i))
  outcome=V.apply(V.preview('created')['token']);assert outcome['ok'] and len(outcome['copies'])==2
  assert {Path(p).read_text() for p in outcome['copies'].values()}=={'new 0','new 1'}
  for p in files:p.write_text('before')
  C.save(files,'Edit','partial')
  for p in files:p.write_text('after')
  original=C.shutil.copy2
  def fail_once(source,dest,*args,**kwargs):
   if Path(dest)==files[0]:raise OSError('isolated write failure')
   return original(source,dest,*args,**kwargs)
  with patch.object(C.shutil,'copy2',side_effect=fail_once):outcome=V.apply(V.preview('partial')['token'])
  assert not outcome['ok'] and outcome['partial'] and outcome['retryable']
  assert files[0].read_text()=='after' and files[1].read_text()=='before'
  assert not (C.ROOT/'partial/UNDONE').exists()
  files[1].write_text('newer edit after recovery')
  fresh=V.preview('partial');assert sum(p['action']=='already recovered' for p in fresh['files'])==1
  outcome=V.apply(fresh['token']);assert outcome['ok'] and files[0].read_text()=='before'
  assert files[1].read_text()=='newer edit after recovery','Retry touched a completed path'
  assert len(list((C.ROOT/'partial/redo').glob('*/same.txt')))==2
  # Allowed job writes snapshot their own turn using event cwd; denied writes do nothing.
  async def hook(allowed):
   event={'tool_name':'Write','tool_input':{'file_path':'gate.txt'},'cwd':str(root)}
   out=io.StringIO()
   with patch.dict(os.environ,{'MARTIN_JOB':'qa-scope'}),patch.object(cli,'job_rpc',AsyncMock(return_value={'ok':allowed})),patch.object(cli.sys,'stdin',io.StringIO(json.dumps(event))),redirect_stdout(out):await cli.gate_hook()
   assert json.loads(out.getvalue())['hookSpecificOutput']['permissionDecision']==('allow' if allowed else 'deny')
  asyncio.run(hook(False));assert not (C.ROOT/'job-qa-scope').exists()
  asyncio.run(hook(True));entry=C.entries(C.ROOT/'job-qa-scope')[0];assert entry['path']==str(root/'gate.txt')
  from types import SimpleNamespace
  jobs=SimpleNamespace(jobs={'qa-scope':SimpleNamespace(status='running')},procs={})
  blocked=V.request({'action':'preview','turn':'job-qa-scope'},jobs);assert not blocked['ok'] and 'still active' in blocked['text']
  jobs.jobs['qa-scope'].status='done'
  allowed=V.request({'action':'preview','turn':'job-qa-scope'},jobs);assert allowed['ok']
  jobs.procs['qa-scope']=SimpleNamespace(poll=lambda:None)
  blocked=V.request({'action':'undo','token':allowed['preview']['token']},jobs);assert not blocked['ok'] and 'still active' in blocked['text']
print('PASS same-name recovery copies, partial rollback/retry, completed-path preservation and gated job-specific snapshots')
