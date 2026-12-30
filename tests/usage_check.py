"""Run with python tests/usage_check.py. No live services, providers or home writes."""
import ast
import io
import json
import sys
import tempfile
import threading
import time
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import usage


class UsageTests(unittest.TestCase):
    def test_collection_and_privacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'transcripts').mkdir()
            rows = [dict(ts='2026-09-30T10:00:00', heard='SECRET', reply='SECRET', route='brain', secs=n,
                         source='voice', timed_out=n == 10) for n in range(1, 11)]
            rows += [dict(event='notice'), dict(heard='SECRET', route='local', secs=-1),
                     dict(event='usage', brain='claude', tokens={'input_tokens': 10, 'output_tokens': 2}, cost_usd=.2, status='failed'),
                     dict(event='usage', brain='codex', tokens={}, cost_usd=None, status='interrupted')]
            (root/'2026-09-30.jsonl').write_text('\n'.join(map(json.dumps, rows)) + '\nBROKEN\n[]\n')
            (root/'2026-09-23.jsonl').write_text(json.dumps(rows[0]))
            (root/'transcripts/2026-09-30.jsonl').write_text('\n'.join(json.dumps(dict(kind='tool', text=t)) for t in ['Bash: SECRET', '$ SECRET', 'SECRET WITH SPACES']))
            r = usage.collect('week', root, date(2026, 9, 30))
            self.assertEqual(r['requests'], 11)
            self.assertEqual(r['routes']['brain']['median'], 5.5)
            self.assertEqual(r['routes']['brain']['p90'], 9)
            self.assertIsNone(r['routes']['local']['median'])
            self.assertEqual(r['outcomes']['timeout_requests'], 1)
            self.assertEqual(r['brains']['claude']['cost'], .2)
            self.assertEqual(r['brains']['codex']['cost_records'], 0)
            self.assertEqual(r['issues']['malformed'], 2)
            self.assertEqual(r['tools'], {'Bash': 1, 'Shell': 1, 'unknown': 1})
            self.assertNotIn('SECRET', json.dumps(r) + usage.render(r) + json.dumps(usage.artifact(r)))
            self.assertEqual(len(usage.artifact(r)['blocks'][1]['labels']), 7)
            self.assertEqual(usage.collect('today', root, date(2026, 10, 1))['requests'], 0)
            self.assertEqual(len(usage.collect('month', root, date(2026, 10, 1))['daily']), 30)

    def test_counters(self):
        first = usage.TurnCapture('codex', 'test')
        for n in [5, 5, 12]:
            first.codex({'tokenUsage': {'total': {'inputTokens': n, 'outputTokens': 2}}})
        self.assertEqual(first.event['tokens']['input_tokens'], 12)
        second = usage.TurnCapture('codex', 'test', first.total)
        second.codex({'tokenUsage': {'total': {'inputTokens': 20, 'outputTokens': 3}}})
        self.assertEqual(second.event['tokens']['input_tokens'], 8)
        self.assertEqual(second.event['tokens']['output_tokens'], 1)
        claude = usage.TurnCapture('claude', 'test', {'cost': .3})
        claude.claude({'total_cost_usd': .5, 'usage': {'input_tokens': 7}, 'num_turns': 2})
        self.assertAlmostEqual(claude.event['cost_usd'], .2)
        self.assertEqual(claude.event['tokens']['input_tokens'], 7)
        claude.finish(lambda e: (_ for _ in ()).throw(OSError('disk full')))
        self.assertIsNone(usage.number(float('nan')))
        self.assertIsNone(usage.number(True))

    def test_daemon_replay(self):
        # Execute the actual brain classes in isolation, avoiding daemon dependencies
        # and all process/service startup; fake only transport and callbacks.
        tree = ast.parse((Path(__file__).resolve().parents[1]/'martin/daemon.py').read_text())
        names = {'BrainError', 'Interrupted', 'ClaudeBrain', 'CodexBrain'}
        module = ast.Module(body=[n for n in tree.body if isinstance(n, ast.ClassDef) and n.name in names], type_ignores=[])
        events = []
        from martin import context, host
        env = dict(ctxmod=context, host=host, threading=threading, time=time, json=json, sys=sys, TurnCapture=usage.TurnCapture, log=events.append)
        exec(compile(module, 'daemon-brain-replay', 'exec'), env)
        def process(messages):
            return SimpleNamespace(poll=lambda: None, stdin=io.StringIO(), stdout=io.StringIO('\n'.join(map(json.dumps, messages))))
        claude = env['ClaudeBrain']({'model': 'test'}, lambda _: None)
        claude._drain = lambda: None
        claude.proc = process([{'type': 'assistant', 'message': {'model': 'actual', 'content': [{'type': 'tool_use', 'name': 'Bash', 'input': {}}]}},
                               {'type': 'result', 'result': 'ok', 'usage': {'input_tokens': 10}, 'total_cost_usd': .4, 'num_turns': 1}])
        self.assertEqual(claude.ask('SECRET'), 'ok')
        self.assertEqual(events[-1]['tool_count'], 1)
        self.assertEqual(events[-1]['model'], 'actual')
        claude.proc = process([{'type': 'result', 'is_error': True, 'total_cost_usd': .5}])
        with self.assertRaises(env['BrainError']):
            claude.ask('SECRET')
        self.assertEqual(events[-1]['status'], 'failed')
        self.assertAlmostEqual(events[-1]['cost_usd'], .1)
        codex = env['CodexBrain']({}, lambda _: None)
        codex.thread_id = 'thread'
        codex.proc = process([{'method': 'turn/started', 'params': {'turn': {'id': 'turn'}}},
                              {'method': 'thread/tokenUsage/updated', 'params': {'threadId': 'thread', 'turnId': 'turn', 'tokenUsage': {'total': {'inputTokens': 20}}}},
                              {'method': 'item/started', 'params': {'item': {'type': 'commandExecution', 'command': 'SECRET'}}},
                              {'method': 'turn/completed', 'params': {'turn': {'status': 'interrupted'}}}])
        with self.assertRaises(env['Interrupted']):
            codex.ask('SECRET')
        self.assertEqual(events[-1]['status'], 'interrupted')
        self.assertEqual(events[-1]['tokens']['input_tokens'], 20)
        self.assertEqual(events[-1]['tool_count'], 1)
        codex.proc = process([])
        with self.assertRaises(env['BrainError']):
            codex.ask('SECRET')
        self.assertEqual(len(events), 4)
        self.assertEqual(events[-1]['tokens'], {})
        self.assertNotIn('SECRET', json.dumps(events))


if __name__ == '__main__':
    unittest.main()
