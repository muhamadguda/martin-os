"""Real worker subprocess receives restricted mode, explicit all-tool hook and selected cwd."""
import json,tempfile,time,os
from pathlib import Path
from unittest.mock import patch
from platform_help import runnable
from martin import jobs as J
class Daemon:
 cfg={'jobs_speak':False,'jobs_connectors':True}
 state='idle'
 def push(self,*a,**k):pass
 def log(self,*a,**k):pass
 def situation(self):return ''
with tempfile.TemporaryDirectory() as temp:
 root=Path(temp);(root/'Martin').mkdir();folder=root/'project';folder.mkdir()
 fake=root/'claude';fake.write_text('''#!/usr/bin/env python3
import json,sys
from pathlib import Path
args=sys.argv[1:]
assert '--restricted' in args and '--add-dir' in args
settings=json.loads(args[args.index('--settings')+1]);assert settings['hooks']['PreToolUse'][0]['matcher']=='*'
Path('worker-args.json').write_text(json.dumps(args))
message=json.loads(sys.stdin.readline());print(json.dumps(dict(message,isReplay=True)),flush=True)
print(json.dumps(dict(type='result',result='Reviewed result',subtype='success',is_error=False)),flush=True)
''');fake.chmod(0o700);fake=runnable(fake)
 with patch.object(J,'ROOT',root/'jobs'),patch.object(J,'HOME',root),patch.object(J.shutil,'which',side_effect=lambda name:str(fake) if name=='claude' else None):
  jobs=J.Jobs(Daemon());jobs._pump=lambda:None;jobs._announce=lambda j:None
  for included in [False,True]:
   j=J.Job(dict(id='qa-'+str(included),title='Scoped worker',instructions='Inspect and report',status='running',created=time.time(),started=time.time(),brain='',kind='job',policy='read_only',working_dir=str(folder),connectors=included,steps=0,summary='',error='',retries=0));j.save();jobs.jobs[j.id]=j
   assert jobs._run_claude(j,'Inspect and report')
   args=json.loads((folder/'worker-args.json').read_text());assert ('--strict-mcp-config' not in args)==included;assert str(j.dir) in args
  jobs._run_claude=lambda *a:None
  jobs._run_codex=lambda *a:(_ for _ in ()).throw(AssertionError('Scoped task fell back to unscoped Codex'))
  j.status='running';jobs._run(j);assert j.status=='failed' and 'unscoped fallback' in j.error
print('PASS actual scoped worker argv/cwd, explicit all-tool hook, connector inclusion and refused unscoped fallback')
