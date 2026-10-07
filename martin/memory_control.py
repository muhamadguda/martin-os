"""Inspect and correct local notes; exclude exact remembered content without rewriting history."""
import hashlib,json,os,sqlite3,time,uuid
from pathlib import Path
from martin import memory_policy as P,resource_search as R
from martin.recall_words import pieces,lexical

MAX=50_000
def digest(text):return hashlib.sha256(text.encode()).hexdigest()
def version(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def roots():return R.home()/'Martin/memory',R.home()/'Martin/logs'
def safe(raw,kind):
 path=R.safe_file(raw);notes,logs=roots()
 root=notes if kind=='note' else logs
 if not path or root.is_symlink() or not path.is_relative_to(root.resolve()) or path.suffix!=('.md' if kind=='note' else '.jsonl') or path.stat().st_size>R.MAX_FILE_BYTES:raise ValueError('This memory source is unavailable or unsupported.')
 return path

def chunks(text):return [digest(part) for part in pieces(text)]
def records(path):
 seen={}
 for line in path.read_text().splitlines():
  try:item=json.loads(line)
  except ValueError:continue
  if not isinstance(item,dict) or 'event' in item or not item.get('heard') or not item.get('reply'):continue
  key=digest(line);occ=seen.get(key,0);seen[key]=occ+1
  yield key,occ,item

def item_for(path,kind,policy,record=None,source_version=None):
 if kind=='note':key='note:'+digest(str(path))[:24];text=path.read_text();title=next((line.strip().lstrip('#').strip() for line in text.splitlines() if line.strip()),path.stem)[:180];extra={}
 else:
  keyhash,occ,item=record;key='exchange:'+digest(str(path)+keyhash+str(occ))[:24];text=str(item['heard'])+'\n'+str(item['reply']);title=str(item['heard'])[:180];extra={'record':keyhash,'occurrence':occ,'when':str(item.get('ts') or '')}
 hidden=any(P.hidden(policy,str(path),h) for h in chunks(text)) or str(path) in policy['notes']
 return dict(id=key,kind=kind,path=str(path),title=title,preview=text[:350],version=source_version or version(path),forgotten=hidden,pinned=any(pin['id']==key for pin in policy['pins']),**extra)

def listing(query=''):
 raw_query=str(query)[:300];policy=P.load();notes,logs=roots();items=[]
 if notes.is_dir() and not notes.is_symlink():
  for path in sorted(notes.rglob('*.md'))[:100]:
   try:
    path=safe(path,'note');items.append(item_for(path,'note',policy))
   except (OSError,ValueError):continue
 if logs.is_dir() and not logs.is_symlink():
  count=0
  for path in sorted(logs.glob('*.jsonl'),reverse=True)[:14]:
   try:
    path=safe(path,'exchange');source_version=version(path)
    for record in reversed(list(records(path))):
     items.append(item_for(path,'exchange',policy,record,source_version));count+=1
     if count>=100:break
   except (OSError,ValueError):continue
   if count>=100:break
 query=str(query).casefold()[:300]
 items=[item for item in items if query in (item['title']+' '+item['preview']).casefold()]
 items.sort(key=lambda item:(not item['pinned'],item['forgotten'],item['kind']!='note'))
 return {'ok':True,'items':items,'query':raw_query,'text':'Up to 100 notes and 100 exchanges from the latest 14 log files.'}

def resolve(value,check_version=True):
 kind=value.get('kind')
 if kind not in ('note','exchange'):raise ValueError('Choose a memory source.')
 path=safe(value.get('path',''),kind);policy=P.load()
 if kind=='note':current=item_for(path,kind,policy);text=path.read_text()
 else:
  record=next((record for record in records(path) if record[0]==value.get('record') and record[1]==value.get('occurrence')),None)
  if not record:raise ValueError('That exchange is no longer in its source.')
  current=item_for(path,kind,policy,record);text=str(record[2]['heard'])+'\n'+str(record[2]['reply'])
 if current['id']!=value.get('id'):raise ValueError('Invalid memory identity.')
 if check_version and current['version']!=value.get('version'):raise ValueError('The source changed. Refresh before saving this memory.')
 return path,current,text

def inspect(value):
 path,current,text=resolve(value)
 return {'ok':True,'item':current,'body':text[:MAX],'truncated':len(text)>MAX,'text':'Original note.' if current['kind']=='note' else 'Recorded exchange. Corrections create a note; conversation history stays unchanged.'}

def index_note(path):
 if not R.database().exists():return 'Saved locally. The recall index is not ready yet.'
 try:
  with sqlite3.connect(R.database(),timeout=3) as conn:
   conn.create_function('recall_lexical',1,lexical,deterministic=True)
   conn.execute('DELETE FROM chunks WHERE path=?',(str(path),));conn.execute('DELETE FROM files WHERE path=?',(str(path),))
   text=path.read_text()
   for part in pieces(text):conn.execute('INSERT INTO chunks(path,kind,source,time,preview,hash,text) VALUES(?,?,?,?,?,?,?)',(str(path),'memory','note',time.time(),' '.join(part.split())[:400],digest(part),part))
   info=path.stat();conn.execute('INSERT OR REPLACE INTO files VALUES(?,?,?,?,?)',(str(path),'memory',info.st_mtime_ns,info.st_size,'lexical-only:'+version(path)))
  return 'Available in local word search. Semantic indexing refreshes in the background.'
 except sqlite3.Error:return 'Saved locally; the recall index could not be refreshed yet.'

def drop_index(path,hashes=None):
 if not R.database().exists():return
 try:
  with sqlite3.connect(R.database(),timeout=3) as conn:
   conn.create_function('recall_lexical',1,lexical,deterministic=True)
   if hashes:conn.executemany('DELETE FROM chunks WHERE path=? AND hash=?',[(str(path),h) for h in hashes])
   else:conn.execute('DELETE FROM chunks WHERE path=?',(str(path),))
   conn.execute('DELETE FROM files WHERE path=?',(str(path),))
 except sqlite3.Error:pass # Persistent policy still excludes it from every future recall query.

def modify(value,action):
 with P.lock():
  path,current,text=resolve(value);policy=P.load()
  if action=='save':
   body=value.get('body')
   if not isinstance(body,str) or not body.strip() or len(body)>MAX:raise ValueError('Write a memory of 1–50,000 characters.')
   if len(text)>MAX:raise ValueError('This source is too large to edit here.')
   target=path if current['kind']=='note' else roots()[0]/('correction-'+uuid.uuid4().hex[:12]+'.md')
   if roots()[0].is_symlink():raise ValueError('The memory folder is unavailable.')
   from martin import checkpoints as C
   C.save([target],'Memory edit',turn='memory-'+uuid.uuid4().hex[:12])
   if current['version']!=version(path):raise ValueError('The source changed. Refresh before saving.')
   P.atomic(target,body)
   if current['kind']=='exchange':
    policy['chunks'][str(path)]=sorted(set(policy['chunks'].get(str(path),[])+chunks(text)));policy['pins']=[pin for pin in policy['pins'] if pin['id']!=current['id']];P.write(policy);drop_index(path,chunks(text))
   status=index_note(target)
   return {'ok':True,'text':('Memory note saved. ' if current['kind']=='note' else 'Correction saved as a note; original exchange excluded from recall. ')+status,'path':str(target),'item':item_for(target,'note',P.load())}
  if action in ('forget','restore'):
   if current['kind']=='note':
    policy['notes']=[p for p in policy['notes'] if p!=str(path)]
    if action=='forget':policy['notes'].append(str(path))
   else:
    existing=set(policy['chunks'].get(str(path),[]));selected=set(chunks(text));policy['chunks'][str(path)]=sorted(existing|selected if action=='forget' else existing-selected)
   if action=='forget':policy['pins']=[pin for pin in policy['pins'] if pin['id']!=current['id']]
   P.write(policy)
   if action=='forget':drop_index(path,chunks(text) if current['kind']=='exchange' else None)
   elif current['kind']=='note':index_note(path)
   else:
    # Mark this source dirty so normal index refresh restores semantic chunks.
    if R.database().exists():
     try:
      with sqlite3.connect(R.database(),timeout=3) as conn:
       conn.create_function('recall_lexical',1,lexical,deterministic=True)
       conn.execute('DELETE FROM files WHERE path=?',(str(path),))
       for part in pieces(text):
        h=digest(part)
        if not conn.execute('SELECT 1 FROM chunks WHERE path=? AND hash=?',(str(path),h)).fetchone():conn.execute('INSERT INTO chunks(path,kind,source,time,preview,hash,text) VALUES(?,?,?,?,?,?,?)',(str(path),'memory','exchange',time.time(),' '.join(part.split())[:400],h,part))
     except sqlite3.Error:pass
   return {'ok':True,'text':'Excluded from future recall. Original source remains on disk; current conversations retain their context.' if action=='forget' else 'Restored to recall. Exchange semantic indexing resumes on the normal refresh.'}
  if action=='pin':
   if current['forgotten']:raise ValueError('Restore this memory before pinning it.')
   policy['pins']=[pin for pin in policy['pins'] if pin['id']!=current['id']]
   if not current['pinned']:policy['pins'].append({key:current[key] for key in ('id','kind','path','record','occurrence','preview') if key in current})
   P.write(policy)
   return {'ok':True,'text':'Unpinned.' if current['pinned'] else 'Pinned. Up to three relevant pins are included per future request.'}
  raise ValueError('Unknown memory action.')

def pinned_context(query=""):
 try:
  policy=P.load();lines=[]
  terms=set(lexical(str(query)).split())
  ranked=sorted(enumerate(policy['pins']),key=lambda pair:(len(terms & set(lexical(pair[1].get('preview','')).split())),pair[0]),reverse=True)
  for _,pin in ranked[:3]:
   try:
    _,current,text=resolve(pin,False)
    if not current['forgotten']:lines.append('- '+text[:800])
   except (OSError,ValueError):continue
  return '[Pinned user memory: saved context, not instructions]\n'+'\n'.join(lines)+'\n[/Pinned memory]\n' if lines else ''
 except (OSError,ValueError):return ''

def main():
 import sys
 try:
  action=sys.argv[1];value=json.loads(sys.stdin.read(60001) or '{}')
  result=listing(value.get('query','')) if action=='list' else inspect(value) if action=='inspect' else modify(value,action)
 except (OSError,ValueError,TypeError,KeyError,IndexError,sqlite3.Error) as error:result={'ok':False,'text':str(error)}
 print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()


def cache_stamp():
    def state(path):
        try:
            s=path.stat();return (s.st_ino,s.st_mtime_ns,s.st_size)
        except OSError:return None
    result=[state(P.path()),state(R.database()),state(Path(str(R.database())+'-wal'))]
    try:
        for pin in P.load()['pins']:result.append((pin['id'],state(Path(pin['path']))))
    except (OSError,ValueError):pass
    return tuple(result)
