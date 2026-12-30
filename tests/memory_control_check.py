"""Actual memory sources, lexical index and persisted future-recall exclusions/pins."""
import json,os,tempfile
from pathlib import Path
from unittest.mock import patch
from platform_help import only_mine
from martin import memory_control as M,memory_policy as P,checkpoints as C
from martin.recall import Recall
with tempfile.TemporaryDirectory(prefix='mqa-memory-',ignore_cleanup_errors=True) as name:
 home=Path(name);notes=home/'Martin/memory';logs=home/'Martin/logs';notes.mkdir(parents=True);logs.mkdir()
 note=notes/'preferences.md';note.write_text('# Preferences\nI prefer quiet blue spaces.')
 log=logs/'2026-10-07.jsonl';record={'ts':'2026-10-01T13:00:00','heard':'Which theme do I prefer?','reply':'You prefer red.'};original=json.dumps(record)+'\n';log.write_text(original)
 with patch.object(Path,'home',return_value=home),patch.dict(os.environ,{'MARTIN_RECALL_DB':str(home/'recall.db')}),patch.object(C,'ROOT',home/'Martin/.checkpoints'),patch.object(C,'HOME',home):
  recall=Recall(db=home/'recall.db',home=home,model_dir=home/'models')
  with recall.connect():pass
  M.index_note(note)
  items=M.listing()['items'];n=next(i for i in items if i['kind']=='note');e=next(i for i in items if i['kind']=='exchange')
  assert 'quiet blue' in M.inspect(n)['body']
  M.modify(n,'pin');assert 'quiet blue' in M.pinned_context()
  M.modify(n,'forget');assert M.pinned_context()=='' and not recall.search('quiet blue')
  assert list(recall.extract(note,'memory',note.read_bytes(),note.stat().st_mtime))==[]
  fresh=next(i for i in M.listing()['items'] if i['id']==n['id']);assert fresh['forgotten'] and not fresh['pinned']
  M.modify(fresh,'restore');assert recall.search('quiet blue')
  n=next(i for i in M.listing()['items'] if i['kind']=='note');M.modify(dict(n,body='# Preferences\nI prefer warm amber spaces.'),'save')
  assert 'amber' in note.read_text() and recall.search('amber') and not recall.search('blue')
  try:M.modify(dict(n,body='stale'),'save');raise AssertionError('Stale note overwritten')
  except ValueError:pass
  e=next(i for i in M.listing()['items'] if i['kind']=='exchange');out=M.modify(dict(e,body='# Theme correction\nI prefer amber, not red.'),'save')
  assert log.read_text()==original and Path(out['path']).read_text().endswith('not red.')
  assert list(recall.extract(log,'memory',log.read_bytes(),log.stat().st_mtime))==[]
  e=next(i for i in M.listing()['items'] if i['kind']=='exchange');assert e['forgotten']
  M.modify(e,'restore');assert list(recall.extract(log,'memory',log.read_bytes(),log.stat().st_mtime))
  assert recall.search('red')
  M.modify(e,'pin');assert 'You prefer red.' in M.pinned_context()
  M.modify(e,'forget');assert 'You prefer red.' not in M.pinned_context() and not [hit for hit in recall.search('red') if hit['source']=='exchange']
  # Execute the daemon's actual recall-cache method without starting its service.
  import ast,types
  tree=ast.parse(Path('martin/daemon.py').read_text());klass=next(node for node in tree.body if isinstance(node,ast.ClassDef) and node.name=='Martin');method=next(node for node in klass.body if isinstance(node,ast.FunctionDef) and node.name=='_recalled')
  from martin import notes;namespace={'notes':notes};exec(compile(ast.Module(body=[method],type_ignores=[]),'daemon-recall-method','exec'),namespace)
  daemon=types.SimpleNamespace(cfg={'recall':True})
  fresh=next(i for i in M.listing()['items'] if i['path']==str(note));M.modify(fresh,'pin')
  with patch('martin.recall.default',return_value=recall):
   assert 'warm amber' in namespace['_recalled'](daemon,'amber')
   M.modify(fresh,'forget');assert 'warm amber' not in namespace['_recalled'](daemon,'amber')
  assert only_mine(P.path())
  forged=dict(n,path='/etc/passwd')
  try:M.inspect(forged);raise AssertionError('Forged memory accepted')
  except ValueError:pass
print('PASS note edits, stale guards, exact exchange corrections, untouched history, lexical search, durable recall exclusions/restoration and future-request pins')
