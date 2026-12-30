"""Queued brief revision is persisted, version guarded and cannot cross a started job."""
import tempfile,time,hashlib
from pathlib import Path
from unittest.mock import patch
from platform_help import only_mine
from martin import jobs as J
class Daemon:
 cfg={'jobs_speak':False}
 def push(self,*a,**k):pass
 def log(self,*a,**k):pass
with tempfile.TemporaryDirectory() as temp,patch.object(J,'ROOT',Path(temp)/'jobs'):
 jobs=J.Jobs(Daemon());jobs._pump=lambda:None
 j=J.Job(dict(id='qa-plan',title='Plan test',instructions='1. Inspect\n2. Report',status='queued',created=time.time(),brain='',kind='job'));j.save();jobs.jobs[j.id]=j
 from concurrent.futures import ThreadPoolExecutor
 with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(lambda _:j.save(),range(20)))
 plan=jobs.plan(j.id);assert plan['instructions']==j.instructions
 result=jobs.request(dict(action='plan_update',ref=j.id,text='1. Inspect carefully\n2. Report evidence',version=plan['version'],requestId='update-one'));assert result['ok'] and result['requestId']=='update-one';assert 'carefully' in (j.dir/'job.json').read_text();assert only_mine(j.dir/'job.json')
 assert not jobs.request(dict(action='plan_update',ref=j.id,text='Stale write',version=plan['version']))['ok'];assert 'carefully' in j.instructions
 fresh=jobs.plan(j.id);j.status='running';j.brain='claude'
 assert not jobs.request(dict(action='plan_update',ref=j.id,text='Too late',version=fresh['version']))['ok']
 result=jobs.request(dict(action='tell',ref=j.id,text='Follow the reviewed revised plan',requestId='guidance-one'));assert result['ok'] and jobs.inbox[j.id]==['Follow the reviewed revised plan']
 j.brain='codex';assert not jobs.request(dict(action='tell',ref=j.id,text='Cannot steer'))['ok']
print('PASS private queued plan save, stale-version/start guards, exact selected guidance and unsupported Codex failure')
