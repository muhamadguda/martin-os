"""Opt-in real Claude timing probe; no MARTIN socket or live desktop.

Run: python tests/job_stream_probe.py --real
Uses a temporary cwd, no project/user hooks or MCP servers, and one allowed sleep tool.
Prints only timing/version/ack/result, not Claude's full diagnostic stream.
"""
import argparse
import json
import subprocess
import tempfile
import threading
import time
import uuid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--real', action='store_true')
    if not parser.parse_args().real:
        parser.error('--real is required: this uses the configured Claude account')
    with tempfile.TemporaryDirectory(prefix='martin-job-stream-') as tmp:
        p = subprocess.Popen(['claude', '-p', '--input-format', 'stream-json', '--output-format', 'stream-json',
                              '--verbose', '--replay-user-messages', '--model', 'sonnet', '--strict-mcp-config',
                              '--setting-sources', '', '--settings', '{"hooks":{}}',
                              '--allowedTools', 'Bash(sleep *)', '--permission-mode', 'default'],
                             cwd=tmp, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        timer = threading.Timer(50, lambda: p.kill() if p.poll() is None else None)
        timer.daemon = True
        timer.start()
        started = time.monotonic()
        steering = None
        def send(text):
            uid = str(uuid.uuid4())
            p.stdin.write(json.dumps(dict(type='user', uuid=uid, message=dict(role='user', content=text)))+'\n')
            p.stdin.flush()
            return uid
        def report(text):
            print(f'{time.monotonic()-started:.1f}s {text}', flush=True)
        try:
            send('Use Bash to run sleep 8. After it finishes reply exactly ORIGINAL. This is a streaming input timing test. Do nothing else.')
            for line in p.stdout:
                event = json.loads(line)
                if event.get('subtype') == 'init':
                    report('Claude ' + event.get('claude_code_version', 'unknown'))
                if event.get('type') == 'assistant' and not steering and any(
                        b.get('type') == 'tool_use' for b in event.get('message', {}).get('content', [])):
                    steering = send('Change the final reply to exactly STEERED instead of ORIGINAL.')
                    report('steering sent during tool execution')
                if event.get('isReplay') and event.get('uuid') == steering:
                    report('steering acknowledged')
                if event.get('type') == 'result':
                    report('first result: ' + str(event.get('result', '')))
                    if not steering or event.get('is_error'):
                        raise RuntimeError('Inconclusive: no successful tool turn')
                    assert event.get('result', '').strip() == 'STEERED', 'Steering was not applied within the first turn'
                    p.stdin.close()
                    p.wait(timeout=5)
                    return
            raise RuntimeError('Worker exited without a result')
        finally:
            timer.cancel()
            if p.poll() is None:
                p.kill()
            p.wait()
            p.stdout.close()
            if not p.stdin.closed:
                p.stdin.close()


if __name__ == '__main__':
    main()
