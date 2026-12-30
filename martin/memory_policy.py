"""Private user memory visibility and pins; no model or daemon dependency."""
import json,os,tempfile
from contextlib import contextmanager
from pathlib import Path
from martin.host import fcntl,private

def path():return Path.home()/'.config/martin/memory-policy.json'
def load():
 try:value=json.loads(path().read_text())
 except FileNotFoundError:return {'notes':[],'chunks':{},'pins':[]}
 if not isinstance(value,dict) or not isinstance(value.get('notes'),list) or not isinstance(value.get('chunks'),dict) or not isinstance(value.get('pins'),list):raise ValueError('Memory settings could not be read.')
 if len(value['notes'])>1000 or len(value['pins'])>20 or any(not isinstance(note,str) for note in value['notes']) or any(not isinstance(k,str) or not isinstance(v,list) or any(not isinstance(h,str) for h in v) for k,v in value['chunks'].items()) or any(not isinstance(pin,dict) or not all(isinstance(pin.get(key),str) for key in ('id','path','kind')) for pin in value['pins']):raise ValueError('Memory settings are invalid.')
 return value

def hidden(value,source,digest):return source in value['notes'] or digest in value['chunks'].get(source,[])
@contextmanager
def lock():
 folder=path().parent;folder.mkdir(parents=True,exist_ok=True)
 with (folder/'.memory-policy.lock').open('a') as stream:
  private(stream.fileno());fcntl.flock(stream,fcntl.LOCK_EX)
  try:yield
  finally:fcntl.flock(stream,fcntl.LOCK_UN)
def write(value):
 if len(value['notes'])>1000 or sum(len(v) for v in value['chunks'].values())>5000 or len(value['pins'])>20:raise ValueError('Memory settings reached their supported limit.')
 atomic(path(),json.dumps(value,ensure_ascii=False,indent=2))
def atomic(target,text):
 target.parent.mkdir(parents=True,exist_ok=True)
 fd,stage=tempfile.mkstemp(prefix='.memory-',dir=target.parent)
 try:
  with os.fdopen(fd,'w') as stream:
   private(stream.fileno());stream.write(text);stream.flush();os.fsync(stream.fileno())
  os.replace(stage,target)
 finally:
  if os.path.exists(stage):os.unlink(stage)
