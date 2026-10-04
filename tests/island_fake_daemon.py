#!/usr/bin/env python3
"""Scripted, local Island preview and offscreen integration test; no live services.

Preview: MARTIN_WS=ws://127.0.0.1:47801 bin/martin-island
         ~/.local/share/martin/venv/bin/python tests/island_fake_daemon.py
Test:    ~/.local/share/martin/venv/bin/python tests/island_fake_daemon.py --test

--test builds a tiny Qt host in a temporary directory, uses an ephemeral port, sends
real WebSocket snapshots, clicks the real chip input window, and saves review PNGs.
Requires existing websockets, Qt development tools and a C++ compiler. No installs.
"""
import argparse
import asyncio
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import time

from websockets.asyncio.server import serve

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/island-hud'


def state(name='idle', jobs=(), **extra):
    return dict(type='state', state=name, jobs=list(jobs), immersive=True,
                presence='island', name='Kristin', **extra)


def job(ref, title, age=40, **extra):
    now = int(time.time())
    return dict(id=ref, title=title, status='running', created=now-age, started=now-age, activity=extra.pop('activity', 'Searching: espresso machines'), **extra)


async def preview(ws):
    async def receive():
        async for message in ws:
            print('COMMAND', message, flush=True)
    reader = asyncio.create_task(receive())
    espresso = job('espresso', 'Find the best espresso machine')
    train = job('train', 'Plan a quiet weekend by train', age=10, activity='Checking routes and journey times')
    try:
        messages = [state(), dict(type='jobs', jobs=[espresso]),
                    dict(type='jobs', jobs=[dict(espresso, activity='Reading manufacturer specifications')]),
                    dict(type='jobs', jobs=[espresso, train]),
                    state('thinking', [espresso, train], heard='What are you working on?', activity='Checking my notes'),
                    state('speaking', [espresso], reply='I’m comparing espresso machines in the background.'),
                    state('idle', [espresso], reply='I’m comparing espresso machines in the background.'),
                    dict(type='jobs', jobs=[dict(espresso, status='done')]),
                    dict(type='notice', kind='job', title=espresso['title'], body='DONE',
                         sub='Three options compared, with sources.', ttl=8,
                         actions=[dict(id='show:espresso', label='Show')])]
        for message in messages:
            await ws.send(json.dumps(message))
            await asyncio.sleep(10 if message.get('reply') else 4)
    finally:
        reader.cancel()


async def test():
    commands = []
    connected = asyncio.get_running_loop().create_future()

    async def handler(ws):
        connected.set_result(ws)
        async for message in ws:
            commands.append(json.loads(message))
            print('COMMAND', message, flush=True)

    with tempfile.TemporaryDirectory(prefix='island-hud-') as tmp:
        exe = Path(tmp) / 'island-capture'
        flags = shlex.split(subprocess.check_output(
            ['pkg-config', '--cflags', '--libs', 'Qt6Quick', 'Qt6Qml', 'Qt6Gui', 'Qt6Test'], text=True))
        subprocess.run(['c++', '-std=c++17', '-fPIC', str(ROOT/'tests/island_capture.cpp'), '-o', str(exe), *flags], check=True)
        async with serve(handler, '127.0.0.1', 0) as server:
            url = f'ws://127.0.0.1:{server.sockets[0].getsockname()[1]}'
            assert ':47800' not in url
            env = dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_QUICK_BACKEND='software',
                       MARTIN_WS=url, XDG_CACHE_HOME=str(Path(tmp)/'cache'), QML_DISABLE_DISK_CACHE='1', QT_LOGGING_RULES='*.warning=true;*.info=true', QT_FORCE_STDERR_LOGGING='1', DBUS_SESSION_BUS_ADDRESS='unix:path=/nonexistent-island-test-bus')
            proc = await asyncio.create_subprocess_exec(str(exe), str(ROOT/'qml/Island.qml'),
                '--martin-ws='+url, env=env, stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            checks = 0

            async def call(op, **args):
                nonlocal checks
                proc.stdin.write((json.dumps(dict(op=op, **args))+'\n').encode())
                await proc.stdin.drain()
                result = json.loads(await asyncio.wait_for(proc.stdout.readline(), 5))
                assert result['ok'], result
                if op == 'check':
                    checks += 1
                    print('PASS', args['expr'], flush=True)

            async def send(message, wait=.65):
                await ws.send(json.dumps(message))
                await asyncio.sleep(wait)

            async def shot(name):
                await call('capture', path=str(OUT/(name+'.png')))

            try:
                ws = await asyncio.wait_for(connected, 8)
                OUT.mkdir(exist_ok=True)
                await send(state())
                await call('check', expr='String(link.serverUrl) === '+json.dumps(url))
                await call('check', expr='!wanted && !feedbackVisible && liveJobs.length === 0')
                # A hidden idle surface cannot grabWindow; document it after rendering once below.
                now = int(time.time())
                a = job('espresso', 'Find the best espresso machine')
                b = job('train', 'Plan a quiet weekend by train', age=10, activity='Checking routes and journey times')
                await call('check', expr='bay.count === 0 && !bay.live')
                # ---- one Island per task ----
                await send(dict(type='jobs', jobs=[a]), wait=1.3)
                await call('check', expr='bay.count === 1 && bay.live && ambientKind === "" && !chipsLive && bay.entry(0).tone === "run"')
                await shot('01-one-job')
                await send(dict(type='jobs', jobs=[dict(a, activity='Reading manufacturer specifications')]))
                await call('check', expr='bay.entry(0).line === "Reading manufacturer specifications"')
                await shot('02-live-activity')
                await send(dict(type='jobs', jobs=[a, b]), wait=1.3)
                await call('check', expr='bay.count === 2 && liveJobs.length === 2 && bay.entry(1).ref === "train"')
                await shot('03-two-jobs')
                await call('bay-hover', index=1, part='cancel')
                await call('check', expr='bay.hover === 1 && bay.hoverPart.t === "cancel"')
                await call('bay-click', index=1, part='cancel')
                await call('check', expr='bay.cancelRef === "train"')
                await shot('04-cancel-confirm')
                assert not any(c.get('action') == 'cancel' for c in commands)
                await asyncio.sleep(3.15)
                await call('check', expr='bay.cancelRef === ""')
                await call('bay-click', index=1, part='cancel')
                await asyncio.sleep(.1)
                await call('bay-click', index=1, part='cancel')
                await asyncio.sleep(.1)
                assert [c for c in commands if c.get('action') == 'cancel'] == [dict(cmd='job', action='cancel', ref='train')]
                await call('check', expr='bay.cancellingRef === "train"')
                await send(dict(type='jobs', jobs=[a]), wait=.8)
                await call('check', expr='bay.count === 1 && bay.cancellingRef === ""')
                await send(state('thinking', [a], heard='What are you working on?', activity='Checking my notes'), wait=1.3)
                await call('check', expr='showExchange && ambientKind === "" && !feedbackVisible && liveJobs.length === 1 && bay.count === 1')
                await call('check', expr='bay.bottomY <= capsule.y - 12 + 1 && bay.live')
                await shot('05-conversation-job')
                await send(dict(state('thinking', [a], activity='Looking into it'), presence='stage'))
                await call('check', expr='stageJobs && !capsule.visible && !chipsLive && !bay.live')
                await shot('06-stage-indicator')
                await send(state('idle', [a]))
                await asyncio.sleep(2.7)
                # a finished job keeps its Island a while, with the way to its result
                done = dict(a, status='done', finished=now, summary='Three options compared, with sources.', artifact='art-espresso')
                await send(dict(type='jobs', jobs=[done]), wait=1.3)
                await call('check', expr='bay.count === 1 && bay.entry(0).tone === "done" && JSON.parse(bay.entry(0).chips)[0].id === "result"')
                await shot('07-done-island')
                await call('bay-click', index=0, part='chip', chip=0)
                await asyncio.sleep(.2)
                assert dict(cmd='chip', kind='job', action='show:espresso') in commands
                await call('bay-click', index=0, part='chip', chip=1)
                await asyncio.sleep(.5)
                await call('check', expr='bay.count === 0')
                await send(dict(type='jobs', jobs=[dict(done, finished=now - 120)]), wait=.8)
                await call('check', expr='bay.count === 0')
                bad = dict(b, status='failed', finished=int(time.time()), error='The worker stopped without an answer')
                await send(dict(type='jobs', jobs=[bad]), wait=1.3)
                await call('check', expr='bay.count === 1 && bay.entry(0).tone === "fail" && JSON.parse(bay.entry(0).chips)[0].id === "details"')
                await shot('07b-failed-island')
                await send(dict(type='jobs', jobs=[]), wait=.8)
                await call('check', expr='bay.count === 0')
                await send(dict(type='notice', kind='job', title=a['title'], body='DONE',
                    sub='Three options compared, with sources.', ttl=8,
                    actions=[dict(id='show:espresso', label='Show')]))
                await call('check', expr='ambientKind === "notice" && open >= 1 && chipsLive')
                await shot('07-done-notice')
                await call('click', index=0)
                await asyncio.sleep(.2)
                assert commands.count(dict(cmd='chip', kind='job', action='show:espresso')) == 2
                answer = 'I found three strong options. The compact Bambino suits your kitchen best.'
                await send(state('speaking', reply=answer, heard='What did you find?'))
                await call('check', expr='!feedbackVisible && !chipsLive')
                await send(state(reply=answer, heard='What did you find?'))
                await call('check', expr='feedbackVisible && chipsLive && showExchange')
                await shot('08-answer-thumbs')
                await call('hover', index=0)
                await asyncio.sleep(8.1)
                await call('check', expr='feedbackVisible && chipHover === 0')
                await call('click', index=0)
                await asyncio.sleep(.15)
                await call('check', expr='feedbackAck === "positive" && !chipsLive')
                await shot('09-feedback-thanks')
                await asyncio.sleep(.6)
                await send(state(reply=answer))
                await call('check', expr='!feedbackVisible')
                assert [c for c in commands if c.get('cmd') == 'feedback'] == [dict(cmd='feedback', kind='positive')]
                # Identical text in a new turn is still a new answer, then negative feedback.
                await send(state('thinking'))
                await send(state(reply=answer))
                await call('check', expr='feedbackVisible')
                await call('click', index=1)
                await asyncio.sleep(.1)
                assert dict(cmd='feedback', kind='negative') in commands
                await send(state('thinking'))
                await send(state(reply='Another answer.'))
                await call('check', expr='feedbackVisible && feedbackAck === ""')
                await send(state('listening', partial='One more thing'))
                await call('check', expr='!feedbackVisible && !chipsLive')
                await send(state(reply='Another answer.'))
                await call('eval', expr='chipHover = -1')
                await asyncio.sleep(8.15)
                await call('check', expr='!feedbackVisible')
                await asyncio.sleep(3.3)
                await call('check', expr='!wanted && !visible')
                # Render idle as a transparent window without modifying the actual content.
                await call('eval', expr='visible = true')
                await asyncio.sleep(.1)
                await shot('00-idle')
                # Ambient priorities: the countdown is the ambient card; the job keeps its own Island.
                await send(state(jobs=[a], upcoming=dict(at=time.time()+600, text='Take a break')), wait=1.3)
                await call('check', expr='ambientKind === "countdown" && bay.count === 1')
                await call('eval', expr='mediaFlash = true')
                await call('check', expr='ambientKind === "media"')
                await call('eval', expr='mediaFlash = false')
                await send(state(jobs=[a], upcoming=dict(at=time.time()+30, text='Tea is ready')))
                await call('check', expr='ambientKind === "countdown"')
                await send(state(jobs=[dict(a, status='queued', activity='Waiting for quota, retrying at 15:30', started=0)]), wait=1.3)
                await call('check', expr='ambientKind === "" && bay.count === 1 && bay.entry(0).label === "QUEUED" && liveJobs.length === 1')
                await shot('10-quota-wait')
                await send(dict(type='notice', kind='job', title='Earlier research', body='DONE',
                    sub='Ready to review.', ttl=6, actions=[dict(id='show:earlier', label='Show')]))
                await call('check', expr='ambientKind === "notice" && liveJobs.length === 1 && bay.count === 1')
                await call('click', index=1)
                await asyncio.sleep(.6)
                await call('check', expr='ambientKind === "" && bay.count === 1')
                # Job decisions are chips on the job's own Island, bound to exact item IDs.
                approval = dict(id='push-1', kind='approval', text='The Horus job wants to push a branch', state='pending')
                await send(state(jobs=[dict(a, pending=[approval])]), wait=1.0)
                await call('check', expr='JSON.parse(bay.entry(0).chips).length === 2 && JSON.parse(bay.entry(0).chips)[0].id === "approve" && bay.entry(0).tone === "wait"')
                await shot('11-job-approval')
                await call('bay-click', index=0, part='body')
                await asyncio.sleep(.1)
                assert dict(cmd='job', action='show', ref='espresso') in commands
                await call('bay-click', index=0, part='chip', chip=0)
                await call('bay-click', index=0, part='chip', chip=1)
                await asyncio.sleep(.1)
                assert dict(cmd='job', action='approve', ref='espresso', item='push-1') in commands
                assert dict(cmd='job', action='deny', ref='espresso', item='push-1') in commands
                question = dict(id='currency-1', kind='question', text='Which currency?', state='pending')
                await send(dict(type='jobs', jobs=[dict(a, pending=[question])]), wait=1.0)
                await shot('12-job-question')
                await call('check', expr='JSON.parse(bay.entry(0).chips).length === 1 && JSON.parse(bay.entry(0).chips)[0].id === "answer" && bay.entry(0).line === "Which currency?"')
                await call('bay-click', index=0, part='chip', chip=0)
                await asyncio.sleep(.1)
                assert dict(cmd='job', action='answer', ref='espresso', item='currency-1') in commands
                await send(dict(type='notice', kind='job-ask', title=a['title'], body='Which currency?', ttl=10,
                                actions=[dict(id='answer:espresso:currency-1', label='Answer')]))
                await call('check', expr='ambientKind === "notice" && chipsLive')
                await call('click', index=0)
                await asyncio.sleep(.1)
                assert dict(cmd='chip', kind='job-ask', action='answer:espresso:currency-1') in commands
                # ---- the heartbeat's alerts, silent checks and listening mode ----
                alert = dict(id='watch:build:1', kind='alert', title='Build', body='The build on main is red.', tone='urgent',
                             created=now - 150, actions=[dict(id='a0', label='Look into it')])
                await send(state(tasks=[alert]), wait=1.3)
                await call('check', expr='bay.count === 1 && bay.entry(0).kind === "alert" && bay.entry(0).tone === "urgent"')
                await shot('13-alert')
                await call('bay-click', index=0, part='chip', chip=0)
                await call('bay-click', index=0, part='chip', chip=1)
                await asyncio.sleep(.1)
                assert dict(cmd='task', id='watch:build:1', action='a0') in commands
                assert dict(cmd='task', id='watch:build:1', action='dismiss') in commands
                quiet = dict(mode='quiet', until=time.time() + 3600)
                await send(state(tasks=[alert], attention=quiet), wait=1.3)
                await call('check', expr='bay.count === 2 && bay.entry(1).kind === "mode" && bay.entry(1).title === "Quiet"')
                await shot('14-quiet-mode')
                await call('bay-click', index=1, part='body')
                await asyncio.sleep(.1)
                assert dict(cmd='attention', mode='auto') in commands
                chk = job('rate', 'Check: dollar rate', age=3, kind='check', activity='Reading the page')
                await send(state(attention=dict(mode='auto'), jobs=[chk]), wait=1.3)
                await call('check', expr='bay.count === 0')
                await send(state(jobs=[dict(chk, started=now - 20, created=now - 20)]), wait=1.3)
                await call('check', expr='bay.count === 1 && bay.entry(0).kind === "check" && bay.entry(0).title === "dollar rate"')
                await shot('15-silent-check')
                # a crowd: three jobs (one waiting), two alerts, a mode: at most five Islands, newest last
                crowd = [a, b, dict(job('hotel', 'Compare hotels in Lisbon', age=70), pending=[question])]
                more = [alert, dict(alert, id='disk', title='Disk almost full', body='95% used, 12 GB free.', tone='warn', actions=[])]
                await send(state('thinking', crowd, heard='Where are we with all this?', activity='Checking my notes',
                                 tasks=more, attention=quiet), wait=1.5)
                await call('check', expr='bay.count === Math.min(5, bay.maxCards) && bay.live')
                # what needs you survives a narrow screen
                await call('check', expr='bay.build().some(function (e) { return e.tone === "wait" }) && bay.build().some(function (e) { return e.tone === "urgent" })')
                await shot('16-crowded-bay')
                await send(state(), wait=1.0)
                await send(state(jobs=crowd, tasks=more, attention=quiet), wait=1.5)
                await shot('17-crowded-idle')
                await ws.close()
                await asyncio.sleep(.8)
                await call('check', expr='!link.online')
                await call('check', expr='!chipsLive && !wanted && !feedbackVisible && bay.count === 0 && !bay.live')
                await call('quit')
                await proc.wait()
                stderr = (await proc.stderr.read()).decode()
                assert not any(s in stderr for s in ('ReferenceError', 'TypeError', 'Binding loop', 'Unable to assign')), stderr
                print(f'PASS: {checks} UI checks; cancel/show/approve/deny/answer/positive/negative/alert/mode commands verified; PNGs saved.')
                if stderr.strip(): print('Qt diagnostics:\n'+stderr)
            finally:
                if proc.returncode is None:
                    proc.terminate()
                    await proc.wait()
                remaining = (await proc.stderr.read()).decode()
                if remaining: print(remaining)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--test', action='store_true')
    parser.add_argument('--output', type=Path, help='Screenshot directory (default docs/island-hud)')
    parser.add_argument('--port', type=int, default=47801)
    args = parser.parse_args()
    if args.output:
        global OUT
        OUT = args.output
    if args.test:
        await test()
    else:
        if args.port == 47800: parser.error('The live daemon port is forbidden')
        async with serve(preview, '127.0.0.1', args.port):
            print(f'Fake daemon listening on ws://127.0.0.1:{args.port}', flush=True)
            await asyncio.Future()


if __name__ == '__main__':
    asyncio.run(main())
