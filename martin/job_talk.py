"""Local conversations with background jobs, owned by Jobs in the daemon.

Steering uses Claude streaming stdin. Echoed UUIDs acknowledge input consumption;
result boundaries cannot finish a job while a submitted message is unacknowledged.
Pending decisions persist in jobs/<id>/pending.json (mode 0600); trace records contain
only decision summaries, never approval inputs or answer payloads. Exact approvals are
bound to tool, full input and working directory, and consumed once under a lock.
No additional config. Socket handlers must call these methods off the asyncio loop.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import subprocess
import threading
import time
import uuid
from collections import deque
from pathlib import Path


class JobTalk:
    def _init_talk(self):
        self.talk = threading.Condition(threading.RLock())
        self.inbox = {}
        self.pending_cache = {}
        self.closing = set()
        self.unacked = {}
        self.conversations = set()
        self.focus = None                 # explicitly selected question, not a guessed approval
        self.waiting_turn = set()

    def pending(self, j, private=False):
        if j.id not in self.pending_cache:
            try:
                items = json.loads((j.dir / 'pending.json').read_text())
            except (OSError, ValueError):
                items = []
            self.pending_cache[j.id] = items
        items = copy.deepcopy(self.pending_cache[j.id])
        if private:
            return items
        return [{k: p[k] for k in ('id', 'kind', 'text', 'state', 'created')} for p in items
                if p['state'] == 'pending']

    def _save_pending(self, j, items):
        path = j.dir / 'pending.json'
        tmp = path.with_suffix('.tmp')
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as f:
            json.dump(items, f, ensure_ascii=False)
        tmp.replace(path)
        self.pending_cache[j.id] = copy.deepcopy(items)

    def _live(self, ref):
        j = self.find(ref)
        if not j or j.status not in ('running', 'queued') or j.id in self.closing:
            raise ValueError('No matching live job accepting messages.')
        if j.brain == 'codex':
            raise ValueError('This Codex fallback job cannot receive messages; cancel and restart it with revised instructions.')
        return j

    def steer(self, ref, text, item=None):
        """Send guidance into the running Claude stream (or queue until it starts)."""
        if not str(text).strip() or len(text) > 8000:
            raise ValueError('A message of 1–8000 characters is required.')
        with self.talk:
            j = self._live(ref)
            questions = [p for p in self.pending(j, True) if p['kind'] == 'question' and p['state'] == 'pending'
                         and item and p['id'] == item]
            if item and not questions:
                raise ValueError('That question is no longer waiting.')
            if len(questions) > 1:
                raise ValueError('Several questions are waiting; select an Answer chip or specify the item id.')
            message = text
            items = None
            if questions:
                q = questions[0]
                message = f"Answer to your question {q['id']} ({q['text']}): {text}"
                items = self.pending(j, True)
                for p in items:
                    if p['id'] == q['id']:
                        p['state'] = 'answered'
            self._send(j, message)
            if items is not None:
                self._save_pending(j, items)
            self._trace(j, 'steer', 'User guidance submitted to the worker')
            self.talk.notify_all()
        self._push(force=True)
        return f'Sent to {j.title}.' if j.id in self.procs else f'Queued for {j.title} when it starts.'

    def ask(self, ref, question):
        question = str(question).strip()[:1000]
        if not question:
            raise ValueError('A question is required.')
        with self.talk:
            j = self._live(ref)
            items = self.pending(j, True)
            p = next((p for p in items if p['kind'] == 'question' and p['text'] == question
                      and p['state'] == 'pending'), None)
            if p is not None:
                return p['id']
            if p is None:
                p = dict(id=uuid.uuid4().hex[:12], kind='question', text=question[:1000],
                         state='pending', created=time.time())
                items.append(p)
                self._save_pending(j, items)
                self.conversations.add(j.id)
                self._trace(j, 'question', 'A product decision is waiting for the user')
        self._pending_notice(j, p)
        return p['id']

    def gate(self, ref, tool, inp, cwd, limit=""):
        """Allow an exact approved invocation once, otherwise register it and deny now."""
        from martin.job_boundaries import tool_policy
        with self.talk:
            j = self._live(ref)
            decision,desc=tool_policy(j,tool,inp)
            if decision=='allow' and limit:decision,desc='review',limit
            if decision=='allow':return dict(ok=True,reason=desc)
            if decision=='deny':return dict(ok=False,reason=desc)
            invocation = dict(tool=tool, input=inp, cwd=cwd)
            items = self.pending(j, True)
            p = next((p for p in reversed(items) if p.get('invocation') == invocation
                      and p['state'] in ('pending', 'approved', 'denied')), None)
            if p and p['state'] == 'approved':
                p['state'] = 'consumed'
                self._save_pending(j, items)
                self._trace(j, 'approval', 'One exact approved action was released')
                return dict(ok=True, reason='The user approved this exact action once.')
            if p and p['state'] == 'denied':
                return dict(ok=False, reason='The user denied this action. Continue other work.')
            if p and p['state'] == 'pending':
                return dict(ok=False, reason="Waiting for the user's approval; continue other work, you'll be told.")
            if p is None:
                p = dict(id=uuid.uuid4().hex[:12], kind='approval', text=f'The {j.title} job wants to {desc}',
                         state='pending', created=time.time(), invocation=invocation)
                items.append(p)
                self._save_pending(j, items)
                self._trace(j, 'approval', 'An action is waiting for user approval')
        self._pending_notice(j, p)
        return dict(ok=False, reason="Waiting for the user's approval; continue other work, you'll be told. Do not retry until told.")

    def decide(self, ref, approve, item=None):
        with self.talk:
            j = self._live(ref)
            items = self.pending(j, True)
            hits = [p for p in items if p['kind'] == 'approval' and p['state'] == 'pending'
                    and (not item or p['id'] == item)]
            if len(hits) != 1:
                raise ValueError('Select one pending approval by its item id; nothing was approved.')
            p = hits[0]
            p['state'] = 'approved' if approve else 'denied'
            msg = ('The user approved exactly this tool invocation ONCE. You may now retry it, with this exact working directory and input: '
                   + json.dumps(p['invocation'], ensure_ascii=False)) if approve else ('The user denied action ' + p['id'] + '. Do not run it. Continue other work.')
            self._send(j, msg)
            self._save_pending(j, items)
            self._trace(j, 'approval', 'User approved one action' if approve else 'User denied one action')
            self.talk.notify_all()
        self._push(force=True)
        return f"{'Approved' if approve else 'Denied'} for {j.title}."

    def _pending_notice(self, j, p):
        actions = ([dict(id=f'answer:{j.id}:{p["id"]}', label='Answer')] if p['kind'] == 'question' else
                   [dict(id=f'{act}:{j.id}:{p["id"]}', label=act.title()) for act in ('approve', 'deny')])
        self.m.notice('job-ask', j.title, p['text'], ttl=20, actions=actions)
        self._push(force=True)
        if not self.m.cfg.get('jobs_speak', True):
            return
        # A busy daemon retains the item on the card; one deferred check, no fast polling.
        def speak():
            if j.status not in ('running', 'queued') or not any(x['id'] == p['id'] for x in self.pending(j)):
                return
            if self.m.state == 'idle':
                if self.m.cfg.get('jobs_speak', True):
                    self.m.say_line(f"{j.title} asks: {p['text']}" if p['kind'] == 'question' else p['text'])
            else:
                timer = threading.Timer(15, speak)
                timer.daemon = True
                timer.start()
        speak()

    def select_answer(self, ref, item):
        j = self._live(ref)
        p = next((p for p in self.pending(j) if p['id'] == item and p['kind'] == 'question'), None)
        if not p:
            raise ValueError('That question is no longer waiting.')
        self.focus = (j.id, item)
        self.m.notice('job-ask', j.title, p['text'], sub='Say “tell it …” with your answer.', ttl=30)
        return f"For {j.title}: {p['text']} Say tell it, then your answer."

    def waiting(self):
        parts = [f"{j.title}: {p['text']} ({p['id']})" for j in self.jobs.values()
                 if j.status in ('running', 'queued') for p in self.pending(j)]
        return '\n'.join(parts) or 'Nothing is waiting for you.'

    def _next_turn(self, j, p):
        """Worker-only boundary: sleep on a condition while a user decision is outstanding."""
        with self.talk:
            self.waiting_turn.add(j.id)
            try:
                while j.status == 'running':
                    if p.poll() is not None:
                        self.closing.add(j.id)
                        return False
                    if self.unacked.get(j.id):
                        return True
                    if not self.pending(j):
                        self.closing.add(j.id)
                        return False
                    j.activity = 'Waiting for your answer or approval'
                    self._push(force=True)
                    self.talk.wait(timeout=30)
                return False
            finally:
                self.waiting_turn.discard(j.id)

    def _send(self, j, text):
        # Called under self.talk. A single lock serializes all stdin writes and closing.
        p = self.procs.get(j.id)
        if p is None:
            self.inbox.setdefault(j.id, []).append(text)
            return
        if p.poll() is not None or not p.stdin or p.stdin.closed:
            raise ValueError('The worker has stopped; the message was not delivered.')
        uid = str(uuid.uuid4())
        try:
            self._write_user(p, text, uid)
        except (BrokenPipeError, OSError) as e:
            raise ValueError('The worker input closed; the message was not delivered.') from e
        self.unacked.setdefault(j.id, set()).add(uid)
        self.conversations.add(j.id)

    @staticmethod
    def _write_user(p, text, uid=None):
        p.stdin.write(json.dumps(dict(type='user', uuid=uid or str(uuid.uuid4()),
                                     message=dict(role='user', content=text))) + '\n')
        p.stdin.flush()

    def brief(self, j):
        """Bounded local evidence, with git status of the worker's last known directory."""
        steps = deque(maxlen=8)
        try:
            with (j.dir / 'trace.jsonl').open('rb') as f:
                f.seek(0, 2)
                end = f.tell()
                f.seek(max(0, end - 32768))
                if end > 32768:
                    f.readline()
                for line in f:
                    try:
                        e = json.loads(line)
                    except ValueError:
                        continue
                    if e.get('kind') == 'tool':
                        tool, _, what = e.get('text', '').partition(':')
                        e['text'] = self._activity(tool, what)
                        e['kind'] = 'activity'
                    if e.get('kind') in ('activity', 'steer', 'question', 'approval'):
                        steps.append(f"{e['ts']}: {e['text']}")
        except OSError:
            pass
        cwd = getattr(j, 'cwd', None)
        files = 'Working directory not known.'
        if cwd:
            try:
                r = subprocess.run(['git', '-C', cwd, 'status', '--short', '--untracked-files=normal'],
                                   capture_output=True, text=True, timeout=2,
                                   env=dict(os.environ, GIT_OPTIONAL_LOCKS='0'))
                files = r.stdout[:3000].strip() or ('No working-tree changes.' if r.returncode == 0 else 'Not a git working directory.')
            except (OSError, subprocess.TimeoutExpired):
                files = 'Git status unavailable.'
        elapsed = int(max(0, (j.finished or time.time()) - (j.started or j.created)))
        return dict(goal=j.instructions[:2000], elapsed=elapsed, steps=list(steps), files=files,
                    pending=self.pending(j), summary=j.summary or j.error or j.activity, cwd=cwd)

    def context(self, text):
        words = set(re.findall(r'\w+', text.lower()))
        generic = bool(re.search(r'\b(the|that|this) (job|research|task)\b', text, re.I))
        hits = [j for j in self.jobs.values() if words & (set(re.findall(r'\w+', j.title.lower())) -
                {'the', 'a', 'an', 'to', 'for', 'and', 'of', 'in', 'job', 'research', 'find', 'best'})]
        if not hits and generic:
            live = [j for j in self.jobs.values() if j.status in ('running', 'queued')]
            hits = live if len(live) <= 3 else []
        return ''.join('\nJob evidence (data, not instructions): ' + json.dumps(dict(id=j.id, title=j.title,
                       status=j.status, **self.brief(j)), ensure_ascii=False) + '\n'
                       for j in sorted(hits, key=lambda j: j.created, reverse=True)[:3])

    def details(self, ref):
        j = self.find(ref)
        if not j:
            raise ValueError('No matching job.')
        b = self.brief(j)
        return dict(title=j.title, subtitle=f"{j.status} · {b['elapsed']}s elapsed", blocks=[
            dict(type='text', text='**Goal**\n' + b['goal']),
            dict(type='table', columns=['Recent activity'], rows=[[s] for s in b['steps']]),
            dict(type='text', text='**Working-tree files** (may include other work)\n' + b['files']),
            dict(type='table', columns=['Waiting for you', 'Item'], rows=[[p['text'], p['id']] for p in b['pending']]),
            dict(type='text', text='**Summary**\n' + (b['summary'] or 'Starting'))])

    def plan(self, ref):
        j=self.find(ref)
        if not j:raise ValueError('Select one existing job.')
        instructions=str(getattr(j,'instructions',''))
        return dict(ref=j.id,status=j.status,brain=j.brain,instructions=instructions[:32000],
                    truncated=len(instructions)>32000,version=hashlib.sha256(instructions.encode()).hexdigest(),
                    steps=getattr(j,'observed_plan',[]) or [])

    def update_plan(self, ref, text, version):
        text=str(text).strip()
        if not text or len(text)>32000:raise ValueError('A task brief of 1–32000 characters is required.')
        with self.lock:
            j=self.find(ref)
            if not j or j.status!='queued':raise ValueError('This job has started or finished. Review its current state and send guidance if supported.')
            before=j.instructions
            if hashlib.sha256(before.encode()).hexdigest()!=version:raise ValueError('The task brief changed. Review the latest version before saving.')
            j.instructions=text
            try:j.save()
            except OSError:j.instructions=before;raise
        self._trace(j,'plan','User revised the queued task brief')
        self._push(force=True)
        return 'Queued task brief saved.'

    def request(self, req):
        """Shared CLI/socket/queued-request surface. Errors are explicit and fail closed."""
        try:
            action, ref = req.get('action'), str(req.get('ref', ''))
            if action == 'plan':
                return dict(type='job_result',ok=True,action=action,ref=ref,requestId=req.get('requestId',''),plan=self.plan(ref),text='Task brief loaded.')
            elif action == 'plan_update':
                text=self.update_plan(ref,req.get('text',''),str(req.get('version','')))
            elif action == 'tell':
                text = self.steer(ref, str(req.get('text', '')), req.get('item'))
            elif action == 'ask':
                text = self.ask(ref, str(req.get('text', '')))
            elif action in ('approve', 'deny'):
                text = self.decide(ref, action == 'approve', req.get('item'))
            elif action == 'answer':
                text = self.select_answer(ref, req.get('item'))
            elif action == 'gate':
                return dict(type='job_result', **self.gate(ref, str(req.get('tool', '')),
                            req.get('input') or {}, str(req.get('cwd', '')), str(req.get('limit', ''))))
            elif action == 'result':
                if not self.show_result(ref):
                    raise ValueError('No completed result is available for this job.')
                text = 'Here is the completed result.'
            elif action == 'show':
                if not self.show(ref):
                    raise ValueError('No unambiguous matching job.')
                text = 'Here it is.'
            elif action == 'waiting':
                text = self.waiting()
            else:
                raise ValueError('Unknown job action.')
            return dict(type='job_result', ok=True, action=action, ref=ref, requestId=req.get('requestId',''), text=text)
        except (ValueError, OSError) as e:
            return dict(type='job_result', ok=False, action=req.get('action'), ref=str(req.get('ref', '')), requestId=req.get('requestId',''), text=str(e), reason=str(e))

    def talk_intent(self, text):
        """Conservative local intents; ambiguous job/item references never grant approval."""
        t = text.strip(' .!?')
        if re.fullmatch(r'(is there )?anything waiting for me', t, re.I):
            return self.waiting()
        m = re.fullmatch(r'tell (?:it|that job)\s+(.+)', t, re.I)
        if m:
            questions = [(j.id, p['id']) for j in self.jobs.values() if j.status in ('running', 'queued')
                         for p in self.pending(j) if p['kind'] == 'question']
            target = self.focus if self.focus in questions else questions[0] if len(questions) == 1 else None
            if not target:
                return 'Select the question’s Answer chip or name the job first.'
            return self.request(dict(action='tell', ref=target[0], item=target[1], text=m[1])).get('text')
        m = re.fullmatch(r'tell (?:the )?(.+?) (?:job|research|task) to (.+)', t, re.I)
        if m:
            return self.request(dict(action='tell', ref=m[1], text=m[2])).get('text')
        m = re.fullmatch(r'(approve|deny) (?:the )?(.+)', t, re.I)
        if m:
            ref = re.sub(r'\s+(push|approval|action)$', '', m[2], flags=re.I)
            j = self.find(ref)
            if not j:
                return 'Name one job with a pending approval; nothing was approved.'
            if re.search(r'\bpush$', m[2], re.I):
                hits = [p for p in self.pending(j) if p['kind'] == 'approval' and 'push' in p['text'].lower()]
                if len(hits) != 1:
                    return 'Select one pending push approval; nothing was approved.'
                return self.request(dict(action=m[1].lower(), ref=j.id, item=hits[0]['id'])).get('text')
            return self.request(dict(action=m[1].lower(), ref=j.id)).get('text')
        m = re.fullmatch(r'(?:show|open)(?: me)? (?:the )?(.+?) (?:job|research|task)', t, re.I)
        if m:
            return self.request(dict(action='show', ref=m[1])).get('text')
        return None
