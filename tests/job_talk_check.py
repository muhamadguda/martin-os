"""Offline job conversations. Run PYTHONPATH=. python tests/job_talk_check.py.

Real subprocess and pipes, isolated job files, fake Claude; no live daemon/desktop.
"""
import ast
import asyncio
import contextlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time
from unittest.mock import patch

from platform_help import only_mine, runnable
from martin import jobs as J


class Daemon:
    cfg = {'jobs_speak': False}
    state = 'idle'
    def __init__(self):
        self.events = []
    def push(self, *a, **k): self.events.append(('push', a, k))
    def notice(self, *a, **k): self.events.append(('notice', a, k))
    def say_line(self, *a, **k): raise AssertionError('speech disabled')


def until(fn):
    end = time.monotonic() + 5
    while not fn():
        assert time.monotonic() < end, 'worker timed out'
        time.sleep(.01)


def new_job(jobs, name='Horus Repair', ref='horus'):
    j = J.Job(dict(id=ref, title=name, instructions='Repair the staff dashboard', status='running',
                  created=time.time(), started=time.time(), finished=None, activity='Starting', steps=0,
                  summary='', brain='claude', error='', artifact=None, pid=None))
    j.save()
    jobs.jobs[j.id] = j
    return j


with tempfile.TemporaryDirectory(prefix='job-talk-check-') as tmp:
    root = Path(tmp)
    (root / 'Martin').mkdir()
    fake = root / 'claude'
    fake.write_text('''#!/usr/bin/env python3
import json,sys,time,threading,queue
from pathlib import Path
assert '--input-format' in sys.argv and '--replay-user-messages' in sys.argv
messages=queue.Queue()
def read():
 for line in sys.stdin:
  m=json.loads(line)
  assert m['type']=='user' and m['message']['role']=='user'
  with open('received.jsonl','a') as f:f.write(line)
  messages.put(m)
 messages.put(None)
threading.Thread(target=read,daemon=True).start()
def echo(m):
 print(json.dumps(dict(m,isReplay=True)),flush=True)
i=0
while True:
 m=messages.get()
 if m is None:break
 echo(m)
 if i==0:
  print(json.dumps({'type':'assistant','message':{'content':[{'type':'tool_use','name':'Bash','input':{'command':'git status','description':'Review repository'}}]}}),flush=True)
  print(json.dumps({'type':'assistant','message':{'content':[{'type':'tool_use','name':'TodoWrite','input':{'todos':[{'content':'Inspect project','status':'in_progress'},{'content':'Report evidence','status':'pending'}]}}]}}),flush=True)
  while not Path('release').exists():time.sleep(.01)
  while not messages.empty():echo(messages.get())
 quota=m['message']['content'].startswith('Quota')
 print(json.dumps({'type':'result','result':'quota limit' if quota else 'Finished turn '+str(i),'subtype':'success','is_error':quota}),flush=True)
 i+=1
''')
    fake.chmod(0o700)
    fake = runnable(fake)
    with patch.object(J, 'ROOT', root/'jobs'), patch.object(J, 'HOME', root), patch.object(J.shutil, 'which', return_value=str(fake)):
        m = Daemon(); jobs = J.Jobs(m); j = new_job(jobs)
        outcome = []
        worker = threading.Thread(target=lambda: outcome.append(jobs._run_claude(j, 'Original goal')))
        worker.start()
        until(lambda: j.steps == 2)
        assert jobs.plan(j.id)["steps"][0]==dict(text="Inspect project",status="in_progress")
        assert json.loads((j.dir/"job.json").read_text())["observed_plan"][1]["status"]=="pending"
        assert 'Sent' in jobs.steer('Horus', 'Also cover staff punctuality')
        until(lambda: len((root/'Martin/received.jsonl').read_text().splitlines()) == 2)
        assert jobs.unacked[j.id]
        (root/'Martin/release').touch()
        worker.join(5); assert not worker.is_alive() and outcome == [True]
        received = [json.loads(x)['message']['content'] for x in (root/'Martin/received.jsonl').read_text().splitlines()]
        assert received == ['Original goal', 'Also cover staff punctuality'], received
        assert not jobs.request(dict(action='tell', ref=j.id, text='Too late'))['ok']
        print('PASS: real fake-Claude pipes deliver guidance mid-turn and track acknowledgements and close cleanly')

        j = new_job(jobs, ref='decisions')
        q = jobs.ask(j.id, 'Which currency?')
        assert jobs.pending(j)[0]['id'] == q
        assert only_mine(j.dir/'pending.json')
        assert 'Horus Repair' in jobs.waiting()
        jobs.steer(j.id, 'Also cover punctuality')
        assert jobs.pending(j)[0]['id'] == q  # Unrelated guidance is not an answer.
        jobs.pending_cache.clear()
        assert jobs.pending(j)[0]['id'] == q  # Persisted state survives cache reload.
        assert jobs.talk_intent('tell it yes, use EGP').startswith('Queued')
        assert not jobs.pending(j)
        assert 'use EGP' in jobs.inbox[j.id][-1]
        secret = 'git push origin feature # secret-test-token'
        inp = {'command': secret}
        r = jobs.gate(j.id, 'Bash', inp, '/repo')
        assert not r['ok'] and 'continue other work' in r['reason']
        approval = jobs.pending(j)[0]['id']
        jobs.steer(j.id, 'yes')
        assert jobs.pending(j)[0]['id'] == approval  # Answers never approve actions.
        jobs.decide(j.id, True, approval)
        assert not jobs.gate(j.id, 'Bash', inp, '/different-repo')['ok']
        assert not jobs.gate(j.id, 'Bash', {'command': secret+' changed'}, '/repo')['ok']
        granted = []
        ts = [threading.Thread(target=lambda: granted.append(jobs.gate(j.id, 'Bash', inp, '/repo')['ok'])) for _ in range(2)]
        for t in ts: t.start()
        for t in ts: t.join()
        assert sorted(granted) == [False, True]
        assert not jobs.request(dict(action='approve', ref=j.id))['ok']  # multiple approvals
        p = jobs.pending(j)[0]
        jobs.decide(j.id, False, p['id'])
        record = next(x for x in jobs.pending(j, True) if x['id'] == p['id'])
        assert not jobs.gate(j.id, **{'tool':record['invocation']['tool'], 'inp':record['invocation']['input'], 'cwd':record['invocation']['cwd']})['ok']
        trace = (j.dir/'trace.jsonl').read_text()
        assert 'secret-test-token' not in trace and 'use EGP' not in trace and 'Which currency?' not in trace
        assert 'invocation' not in json.dumps(jobs.list())
        print('PASS: questions persist privately; exact tool/input/cwd approval consumed once, concurrent retries and denial fail closed')

        # A result with a pending question waits without closing its input pipe.
        j = new_job(jobs, name='Currency research', ref='question-worker')
        q = jobs.ask(j.id, 'Currency?')
        outcome = []
        worker = threading.Thread(target=lambda: outcome.append(jobs._run_claude(j, 'Question worker')))
        worker.start(); until(lambda: j.id in jobs.waiting_turn)
        assert worker.is_alive()
        jobs.select_answer(j.id, q)
        assert jobs.talk_intent('tell it yes, use EGP').startswith('Sent')
        worker.join(5); assert not worker.is_alive() and outcome == [True]
        print('PASS: pending question holds worker open; selected voice answer resumes and finishes it')

        # A submitted message not yet echoed must keep stdin open across a result.
        class Pipe:
            stdin = io.StringIO()
            def poll(self): return None
        j = new_job(jobs, name='Late guidance', ref='late')
        pipe = Pipe()
        jobs.procs[j.id] = pipe
        jobs.steer(j.id, 'A late correction')
        assert jobs._next_turn(j, pipe) is True
        assert j.id not in jobs.closing
        jobs.unacked[j.id].clear()
        assert jobs._next_turn(j, pipe) is False
        jobs.procs.pop(j.id)
        print('PASS: unacknowledged late input prevents premature completion')

        j = new_job(jobs, name='Broken input', ref='broken')
        q = jobs.ask(j.id, 'Currency?')
        pipe = Pipe()
        pipe.stdin = io.StringIO()
        pipe.stdin.close()
        jobs.procs[j.id] = pipe
        assert not jobs.request(dict(action='tell',ref=j.id,item=q,text='EGP'))['ok']
        assert jobs.pending(j)[0]['id'] == q
        jobs.procs.pop(j.id)
        print('PASS: failed delivery preserves the pending question')

        j = new_job(jobs, name='Cancel test', ref='cancel')
        jobs.ask(j.id, 'Continue?')
        worker = threading.Thread(target=lambda: jobs._run_claude(j, 'Cancel worker'))
        worker.start(); until(lambda: j.id in jobs.waiting_turn)
        jobs.cancel(j.id); worker.join(5); assert not worker.is_alive()
        print('PASS: cancellation wakes a worker waiting for a decision')

        j = new_job(jobs, name='Quota conversation', ref='quota')
        jobs.steer(j.id, 'Keep these user constraints')
        assert jobs._run_claude(j, 'Quota test') is False
        assert 'updated instructions' in j.error
        print('PASS: quota failure after steering cannot silently drop guidance in a fresh fallback')

        j = new_job(jobs, name='Horus invoices', ref='other')
        assert jobs.find('Horus') is None
        assert not jobs.request(dict(action='approve', ref='Horus'))['ok']
        j.brain = 'codex'
        assert not jobs.request(dict(action='tell', ref=j.id, text='update'))['ok']
        assert not jobs.request(dict(action='gate', ref=j.id, tool='Bash', input=inp, cwd='/repo'))['ok']
        assert jobs.talk_intent('anything waiting for me?')
        print('PASS: ambiguous references and unsupported Codex steering are explicit; risky fallback actions fail closed')

        # Real local git evidence (including pre-existing changes, labelled as such).
        repo = root/'repo'; repo.mkdir()
        subprocess.run(['git','init','-q',str(repo)],check=True)
        (repo/'staff.txt').write_text('attendance')
        j.cwd = str(repo)
        jobs._trace(j,'activity','Looking through files')
        b = jobs.brief(j)
        assert 'staff.txt' in b['files'] and 'Looking through files' in b['steps'][-1]
        assert 'Horus invoices' in jobs.context('How is the Horus job progressing?')
        art = jobs.details(j.id)
        assert {x['type'] for x in art['blocks']} == {'text','table'}
        print('PASS: details and voice context contain goal, timeline, real git status and pending decisions')

# Extract the CLI functions without importing unrelated audio dependencies.
source = ast.parse(Path('martin/cli.py').read_text())
funcs = [n for n in source.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in ('gate_hook','job_cmd')]
ns = dict(json=json, sys=__import__('sys'), os=os, re=re)
calls = []
async def rpc(req):
    calls.append(req)
    return dict(ok=False, reason='Waiting for approval', text='Not delivered')
ns['job_rpc'] = rpc
exec(compile(ast.Module(body=funcs,type_ignores=[]),'cli-subset','exec'),ns)
with patch.dict(os.environ, MARTIN_JOB='inside'), patch('sys.stdin',io.StringIO(json.dumps(dict(tool_name='Bash',tool_input={'command':'git push'},cwd='/repo')))), contextlib.redirect_stdout(io.StringIO()) as output:
    asyncio.run(ns['gate_hook']())
assert json.loads(output.getvalue())['hookSpecificOutput']['permissionDecision'] == 'deny'
assert calls[-1] == dict(action='gate',ref='inside',tool='Bash',input={'command':'git push'},cwd='/repo')
with patch.dict(os.environ, MARTIN_JOB='inside'), contextlib.redirect_stdout(io.StringIO()):
    assert asyncio.run(ns['job_cmd'](['approve','inside'])) == 1
print('PASS: CLI job gate uses deferred RPC, and a worker cannot self-approve through the CLI')
print('PASS: job talk')
