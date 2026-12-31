"""Run with the MARTIN venv: python tests/remote_check.py. No live daemon calls."""
import concurrent.futures
import asyncio
import ast
from types import SimpleNamespace
from unittest.mock import patch
from websockets.sync.server import serve
import http.client
import json
from pathlib import Path
import ssl
import shutil
import subprocess
import sys
import tempfile
import threading
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from platform_help import only_mine
from martin import remote


def run():
    with tempfile.TemporaryDirectory() as tmp:
        server = remote.make_server('127.0.0.1', 0, tmp)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        context = ssl._create_unverified_context()

        def request(path, payload=None, token=None, headers=None):
            conn = http.client.HTTPSConnection('127.0.0.1', server.server_port, context=context, timeout=5)
            h = dict(headers or {})
            if token:
                h['Cookie'] = token
            if payload is not None:
                h['Content-Type'] = 'application/json'
            conn.request('POST' if payload is not None else 'GET', path,
                         json.dumps(payload) if payload is not None else None, h)
            response = conn.getresponse()
            result = response.status, response.read(), response.getheader('Set-Cookie')
            conn.close()
            return result

        try:
            assert request('/')[0] == 200
            assert request('/api/status')[0] == 401
            remote.APK = Path(tmp) / 'martin.apk'
            assert request('/martin.apk')[0] == 404
            remote.APK.write_bytes(b'PK app')
            assert request('/martin.apk')[:2] == (200, b'PK app')
            code = server.store.pair_code()
            status, _, cookie = request('/api/pair', {'code': code, 'name': 'Test phone'})
            assert status == 200 and 'HttpOnly' in cookie and 'Secure' in cookie
            cookie = cookie.split(';')[0]
            assert request('/api/pair', {'code': code, 'name': 'Replay'})[0] == 401
            assert request('/api/capabilities', token=cookie)[0] == 200
            assert request('/api/command', {'cmd':'say', 'text':'no'}, cookie)[0] == 400
            assert request('/api/command', {'cmd':'confirm_answer', 'ok':True}, cookie)[0] == 400
            assert request('/api/command', {'cmd':'status'}, cookie, {'Origin':'https://evil.invalid'})[0] == 403
            assert request('/api/image?path=../../secret.png', token=cookie)[0] == 404
            assert request('/api/audio', {'audio':'fake'}, cookie)[0] == 501
            assert request('/api/command', {'cmd':'listen'}, cookie)[0] == 200
            assert request('/api/command', [], cookie)[0] == 400
            state = json.loads(server.store.path.read_text())
            assert code not in json.dumps(state) and cookie.split('=',1)[1] not in json.dumps(state)
            assert only_mine(server.store.path)
            with server.store.transaction() as data:
                del data['devices']['Test phone']
            assert request('/api/capabilities', token=cookie)[0] == 401
            # From the internet: only a paired phone gets anything, whoever calls is counted by the address Tailscale names.
            out = remote.make_server('127.0.0.1', 0, tmp, kind=remote.Outside)
            threading.Thread(target=out.serve_forever, daemon=True).start()
            good = server.store.redeem(server.store.pair_code(), 'Far phone')
            import socket
            def far(path, token='', body=None, caller='PROXY TCP4 203.0.113.7 100.1.1.1 5555 443\r\n'):
                raw = socket.create_connection(('127.0.0.1', out.server_port), timeout=8)
                try:
                    raw.sendall(caller.encode())
                    with context.wrap_socket(raw, server_hostname='pc.tail1.ts.net') as s:
                        s.sendall((f"{'POST' if body else 'GET'} {path} HTTP/1.1\r\nHost: pc.tail1.ts.net\r\nAuthorization: Bearer {token}\r\n"
                                   f"Content-Type: application/json\r\nContent-Length: {len(body or '')}\r\nConnection: close\r\n\r\n{body or ''}").encode())
                        return int(s.recv(4096).split()[1])
                except (OSError, IndexError): return None
                finally: raw.close()
            code = server.store.pair_code()
            assert [far(p) for p in ('/', '/martin.apk', '/api/capabilities', '/../api/status', '/api/audio')] == [404] * 5
            assert far('/api/pair', body=json.dumps({'code': code, 'name': 'Stranger'})) == 404 and server.store.redeem(code, 'At home')
            got = far('/api/status'), far('/api/status', good), far('/api/command', good, '{"cmd":"status"}'); assert got == (401, 503, 503), got       # let in, but there is no MARTIN in this test
            assert far('/api/status', good, caller='') is None and far('/api/status', good, caller='GET / HTTP/1.1\r\n') is None and far('/api/status', good, caller='PROXY UNKNOWN\r\n') is None
            for _ in range(10): far('/api/status', 'guess')
            assert far('/api/status', good) == 429 and far('/api/status', good, caller='PROXY TCP6 2001:db8::1 ::1 5 443\r\n') == 503
            idle = [socket.create_connection(('127.0.0.1', out.server_port)) for _ in range(30)]
            assert request('/')[0] == 200
            for s in idle: s.close()
            out.shutdown(); out.server_close()
            code = server.store.pair_code()
            def redeem(i):
                try: return server.store.redeem(code, 'Concurrent ' + str(i))
                except PermissionError: return None
            with concurrent.futures.ThreadPoolExecutor(4) as pool:
                assert sum(bool(x) for x in pool.map(redeem, range(4))) == 1
            expired = server.store.pair_code()
            with server.store.transaction() as data:
                data['pairs'][remote.digest(expired)] = time.time() - 1
            assert request('/api/pair', {'code':expired,'name':'Expired'})[0] == 401
            for _ in range(12):
                last = request('/api/status')[0]
            assert last == 429
            print('PASS: HTTPS shell, authentication, one-use/concurrent/expired pairing, cookie flags, hash-only storage, permissions, revocation, rate limiting, origin checks, command whitelist, image traversal, audio fallback')
        finally:
            server.shutdown(); server.server_close(); thread.join()
    assert remote.command({'cmd':'ask','text':' hello ','speak':True,'remote':False}) == {'cmd':'ask','text':'hello','speak':False,'notify':False,'remote':True}
    for bad in ('say', 'confirm_answer', 'unlock', 'listen_now', 'set', 'open', 'choose'):
        try: remote.command({'cmd':bad})
        except ValueError: pass
        else: raise AssertionError(bad)
    event = remote.public_event({'type':'state','state':'idle','remoteSafe':True,'voiceUnlock':{'secret':'x'},'lockLines':['secret'],'choice':3})
    assert event == {'type':'state','state':'idle'}
    assert remote.public_event({'type':'confirm','desc':'secret'}) is None
    assert remote.public_artifact({'title':'x','blocks':[{'type':'image','src':'file:///etc/passwd'}]})['blocks'][0]['type'] == 'text'
    print('PASS: sanitized asks, forbidden commands, unlock/confirmation fields excluded, local image confinement')


def protocol_checks():
    received = []
    guarded = [True]
    locked = [False]
    burst = [False]
    def handler(ws):
        ws.send(json.dumps({'type':'state', 'state':'idle', 'remoteSafe':guarded[0], 'remoteLocked':locked[0]}))
        if burst[0]:
            for i in range(5):
                ws.send(json.dumps({'type':'state', 'state':'listening', 'level':i/10, 'heard':'', 'reply':'', 'remoteSafe':True, 'remoteLocked':False}))
            ws.send(json.dumps({'type':'push', 'title':'Build done', 'body':'All tests pass', 'urgency':'normal', 'actions':[{'id':'secret'}]}))
        for raw in ws:
            payload = json.loads(raw)
            received.append(payload)
            if payload['cmd'] == 'status':
                ws.send(json.dumps({'type':'state', 'state':'thinking', 'remoteSafe':True, 'reply':'Safe reply', 'lockLines':['secret']}))
    original = remote.DAEMON
    with serve(handler, '127.0.0.1', 0) as daemon:
        thread = threading.Thread(target=daemon.serve_forever, daemon=True)
        thread.start()
        remote.DAEMON = 'ws://127.0.0.1:' + str(daemon.socket.getsockname()[1])
        try:
            state = asyncio.run(remote.daemon_command({'cmd':'status'}))
            assert state['state'] == 'thinking' and 'lockLines' not in state
            asyncio.run(remote.daemon_command({'cmd':'ask','text':'test','speak':True}))
            # Wait for the fake daemon to process the already-sent message.
            for _ in range(100):
                if len(received) >= 2: break
                time.sleep(.01)
            assert received[-1] == {'cmd':'ask','text':'test','speak':False,'notify':False,'remote':True}
            for safe, lock in ((False, False), (True, True)):
                guarded[0], locked[0] = safe, lock
                try: asyncio.run(remote.daemon_command({'cmd':'ask','text':'never send'}))
                except ValueError: pass
                else: raise AssertionError('ask did not fail closed')
            assert len(received) == 2
            guarded[0], locked[0] = True, False
            with tempfile.TemporaryDirectory() as tmp:
                pcm_lengths = []
                asr = SimpleNamespace(transcribe=lambda pcm: pcm_lengths.append(len(pcm)) or 'decoded test')
                server = remote.make_server('127.0.0.1', 0, tmp, asr=asr)
                worker = threading.Thread(target=server.serve_forever, daemon=True)
                worker.start()
                token = server.store.redeem(server.store.pair_code(), 'Stream phone')
                headers = {'Authorization':'Bearer ' + token}
                ctx = ssl._create_unverified_context()
                try:
                    conn = http.client.HTTPSConnection('127.0.0.1', server.server_port, context=ctx, timeout=5)
                    conn.request('GET', '/api/events', headers=headers)
                    response = conn.getresponse()
                    assert response.status == 200
                    assert json.loads(response.readline())['type'] == 'state'
                    with server.store.transaction() as data:
                        del data['devices']['Stream phone']
                    assert response.read() == b''
                    conn.close()
                    token = server.store.redeem(server.store.pair_code(), 'Audio phone')
                    # The app: the certificate it was told about, one state instead of five levels, what MARTIN says on his own.
                    burst[0] = True
                    conn = http.client.HTTPSConnection('127.0.0.1', server.server_port, context=ctx, timeout=5)
                    conn.request('GET', '/api/events?app=1', headers={'Authorization':'Bearer ' + token})
                    import hashlib
                    assert hashlib.sha256(conn.sock.getpeercert(True)).hexdigest() == remote.fingerprint(tmp)
                    response = conn.getresponse()
                    at = json.loads(response.readline()); assert at['type'] == 'at' and all(x.startswith('https://') and x.endswith(f':{server.server_port}') for x in at['at']), at
                    with patch.object(remote, 'addresses', lambda: ['192.168.1.20', '100.101.7.9', '172.20.0.1', '169.254.1.1', '127.0.0.1']):
                        assert remote.ways(1) == ['https://192.168.1.20:1', 'https://100.101.7.9:1']
                        (Path(tmp) / 'remote.outside').write_text('https://pc.tail1.ts.net:443')
                        with patch.dict('os.environ', MARTIN_REMOTE_HOME=tmp): assert remote.ways(1)[-1] == 'https://pc.tail1.ts.net:443'
                    with patch.object(remote, 'addresses', lambda: ['127.0.0.1']): assert remote.ways(1) == []
                    got = [json.loads(response.readline()) for _ in range(3)]
                    assert [x['type'] for x in got] == ['state', 'state', 'push'] and 'level' not in got[1], got
                    assert got[2] == {'type':'push', 'title':'Build done', 'body':'All tests pass', 'urgency':'normal'}
                    conn.close()
                    burst[0] = False
                    locked[0] = True
                    conn = http.client.HTTPSConnection('127.0.0.1', server.server_port, context=ctx, timeout=5)
                    conn.request('POST', '/api/command', json.dumps({'cmd':'ask', 'text':'locked'}), {'Authorization':'Bearer ' + token, 'Content-Type':'application/json'})
                    assert conn.getresponse().status == 423
                    conn.close()
                    # Only the phone's own look for steps gets through; what it may have is for phonework to say.
                    for a, passes in (('hands', True), ('page', False)):
                        try: asyncio.run(remote.daemon_command({'cmd':'ability', 'name':'phone', 'action':a, 'do':'next'}))
                        except remote.Locked: assert not passes
                        except TimeoutError: assert passes
                        else: assert passes
                    locked[0] = False
                    print('PASS: the app is told apart from the page, and a locked PC says so')
                    if shutil.which('ffmpeg'):
                        audio = subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=440:duration=0.2',
                                                '-c:a','libopus','-f','webm','pipe:1'],capture_output=True,check=True).stdout
                        conn = http.client.HTTPSConnection('127.0.0.1', server.server_port, context=ctx, timeout=5)
                        conn.request('POST','/api/audio',audio,{'Authorization':'Bearer '+token,'Content-Type':'audio/webm'})
                        response = conn.getresponse()
                        assert response.status == 200 and json.loads(response.read())['text'] == 'decoded test'
                        assert 6000 <= pcm_lengths[0] <= 7000
                        conn.close()
                        print('PASS: real WebM/Opus decode to PCM16 with injected ASR and fake daemon')
                    print('PASS: authenticated event stream closes after device revocation')
                finally:
                    server.shutdown(); server.server_close(); worker.join()
        finally:
            remote.DAEMON = original
            daemon.shutdown()
            thread.join()
    # Exercise the real daemon method without importing/starting its heavy runtime.
    tree = ast.parse((Path(__file__).resolve().parents[1] / 'martin/daemon.py').read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Martin')
    fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'handle_text')
    module = ast.Module(body=[fn], type_ignores=[])
    namespace = {'guardrails': SimpleNamespace(panicked=lambda: False)}
    exec(compile(module, '<daemon handle_text>', 'exec'), namespace)
    calls = []
    fake = SimpleNamespace(ears=SimpleNamespace(capturing=False), locked=lambda:True,
                           busy=threading.Lock(), locked_request=lambda text:calls.append(text))
    namespace['handle_text'](fake, 'secret', remote=True)
    assert not calls
    namespace['handle_text'](fake, 'local challenge response')
    assert calls == ['local challenge response']
    hidden = remote.public_event({'type':'state','state':'idle','remoteSafe':True,'remoteLocked':True,
                                 'heard':'secret','reply':'challenge','artifact':{'title':'private'}})
    assert hidden['heard'] == hidden['reply'] == '' and hidden['artifact'] is None
    print('PASS: daemon status round-trip, forced remote ask fields, old/locked daemon fails closed, actual locked-screen handler guard')


if __name__ == '__main__':
    run()
    protocol_checks()
