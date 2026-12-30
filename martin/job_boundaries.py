"""Explicit tool boundaries for reviewed desktop delegation; not an OS filesystem sandbox."""
import re
from pathlib import Path
from martin.gate import classify_tool
POLICIES={'read_only','review_changes','practice'}
READ_TOOLS={'Read','Glob','Grep','WebSearch','WebFetch','TodoWrite','TaskCreate','TaskUpdate','TaskGet','TaskList'}
def tool_policy(job,tool,inp):
 policy=getattr(job,'policy','standard') or 'standard'
 if policy=='standard':return ('review',classify_tool(tool,inp)) if classify_tool(tool,inp) else ('allow','No approval needed.')
 if policy not in POLICIES:return 'deny','The task boundary is unknown.'
 if tool.startswith('mcp__'):
  if not getattr(job,'connectors',False):return 'deny','Connected services are outside this task scope.'
  name=tool.rsplit('__',1)[-1];words=set(re.split(r'[_\-]+|(?<=[a-z])(?=[A-Z])',name));words={w.lower() for w in words}
  safe=bool(words & {'get','list','search','read','fetch','query','find','lookup','describe'}) and not words & {'send','reply','forward','create','update','delete','remove','write','edit','draft','set','add','post','publish','share','invite','upload','move','rename','execute'} and not classify_tool(tool,inp)
  if safe:return 'allow','Connected read inside the selected task scope.'
  if policy=='practice':return practised(job,tool,inp)
 elif tool in READ_TOOLS:return 'allow','Read or internal task-plan update.'
 elif tool=='Bash' and str(inp.get('command','')).strip()=='pwd':return 'allow','Read the starting directory.'
 elif tool in {'Write','Edit','MultiEdit','NotebookEdit'}:
  raw=inp.get('file_path') or inp.get('notebook_path')
  if raw:
   path=Path(str(raw)).expanduser()
   if not path.is_absolute():path=Path(getattr(job,'working_dir',None) or Path.home()/'Martin')/path
   if path.resolve().is_relative_to(job.dir.resolve()):return 'allow','Write this task’s own result or scratch file.'
 if policy=='practice':
  from martin.guardrails import _reads
  if tool in ('Bash','PowerShell') and not classify_tool(tool,inp) and _reads(str(inp.get('command',''))):return 'allow','Only reads.'
  return practised(job,tool,inp)
 if policy=='read_only':return 'deny','Read & report scope: this tool action is blocked. Use reading tools and save results inside the task folder.'
 return 'review',classify_tool(tool,inp) or 'run '+str(tool)+' outside read-only tools'

def practised(job,tool,inp):
 from martin.practice import note
 return 'deny',note(job,tool,inp)

def delegation(req,home):
 policy=req.get('policy')
 if policy not in POLICIES:raise ValueError('Choose Read & report or Review changes.')
 title=str(req.get('title','')).strip();instructions=str(req.get('instructions','')).strip()
 if not title or len(title)>80 or not instructions or len(instructions)>32000:raise ValueError('Enter a title (1–80 characters) and task brief (1–32000 characters).')
 if not isinstance(req.get('connectors',False),bool):raise ValueError('Choose whether connected services are included.')
 directory=Path(str(req.get('working_dir') or home/'Martin')).expanduser().resolve()
 if not directory.is_dir() or not directory.is_relative_to(home.resolve()):raise ValueError('Choose an existing starting folder inside your home.')
 return dict(title=title,instructions=instructions,policy=policy,working_dir=str(directory),connectors=req.get('connectors',False),mission=str(req.get('mission',''))[:100])
