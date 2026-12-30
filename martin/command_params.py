"""Bounded parameters for stored native command IDs. Never format user text as shell code."""
import json,os,subprocess,sys,time,re
from datetime import datetime
from martin.host import WINDOWS
SPECS={
 'os.volume':dict(title='Set volume',sub='Sound · choose 0–100 percent',names=['set volume','volume','sound level'],parameters=[dict(key='percent',label='Percent',type='integer',minimum=0,maximum=100,default=50)]),
 'os.brightness':dict(title='Set brightness',sub='Display · choose 1–100 percent',names=['set brightness','brightness','display brightness'],parameters=[dict(key='percent',label='Percent',type='integer',minimum=1,maximum=100,default=50)]),
 'os.timer':dict(title='Set timer',sub='Reminder · choose minutes and a label',names=['set timer','timer','remind me'],parameters=[dict(key='minutes',label='Minutes',type='integer',minimum=1,maximum=1440,default=25),dict(key='label',label='Reminder label',type='text',maximumLength=240,default='Timer done')])}
def parse(text):
 text=str(text).strip()
 hit=re.fullmatch(r'(?:please )?(?:set )?(volume|brightness)(?: to)? (\d{1,4})%?',text,re.I)
 if hit:return 'os.'+hit[1].lower(),{'percent':hit[2]}
 hit=re.fullmatch(r'(?:please )?(?:set )?timer (\d{1,4})(?:m|min| minutes?)?(?: (.+))?',text,re.I)
 if hit:return 'os.timer',{'minutes':hit[1],'label':hit[2] or 'Timer done'}
 return None

def rows():return [dict(id=key,**spec,confirmation=False,action='',when='') for key,spec in SPECS.items()]
def validate(identifier,values):
 if identifier not in SPECS or not isinstance(values,dict):raise ValueError('Unknown parameter command.')
 expected={spec['key'] for spec in SPECS[identifier]['parameters']}
 if set(values)!=expected:raise ValueError('Complete the command parameters.')
 out={}
 for spec in SPECS[identifier]['parameters']:
  key=spec['key'];value=values[key]
  if spec['type']=='integer':
   if isinstance(value,bool) or not isinstance(value,(str,int)) or not re.fullmatch(r'\d{1,4}',str(value)):raise ValueError('Enter a whole number for '+spec['label']+'.')
   value=int(value)
   if not spec['minimum']<=value<=spec['maximum']:raise ValueError(f"{spec['label']} must be {spec['minimum']}–{spec['maximum']}.")
  else:
   if not isinstance(value,str) or not value.strip() or len(value)>spec['maximumLength'] or '\x00' in value:raise ValueError('Enter a reminder label of 1–240 characters.')
   value=value.strip()
  out[key]=value
 return out

def execute(identifier,values,daemon=None):
 try:
  values=validate(identifier,values)
  if identifier=='os.timer':
   if daemon is None:raise ValueError('Martin must be online to save this reminder.')
   at=datetime.fromtimestamp(time.time()+values['minutes']*60).isoformat(timespec='seconds')
   daemon.add_reminder(at,values['label']);stamp=datetime.fromisoformat(at).timestamp()
   if not any(item.get('at')==stamp and item.get('text')==values['label'] for item in daemon._reminders()):raise ValueError('The reminder was not confirmed in saved reminders.')
   return dict(ok=True,state='completed',text='Reminder saved for '+datetime.fromisoformat(at).strftime('%H:%M')+'.',at=stamp)
  if os.environ.get('MARTIN_OS_TEST')=='1':raise ValueError('Hardware changes are disabled in this isolated preview.')
  percent=values['percent']
  if WINDOWS:
   from martin.host import desktop
   if not (desktop.set_volume(percent) if identifier=='os.volume' else desktop.set_brightness(percent)):raise OSError
   return dict(ok=True,state='completed',text=('Volume' if identifier=='os.volume' else 'Brightness')+' set to '+str(percent)+'%.')
  command=['wpctl','set-volume','-l','1.0','@DEFAULT_AUDIO_SINK@',str(percent)+'%'] if identifier=='os.volume' else ['brightnessctl','set',str(percent)+'%']
  subprocess.run(command,check=True,timeout=4,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  return dict(ok=True,state='completed',text=('Volume' if identifier=='os.volume' else 'Brightness')+' command completed: '+str(percent)+'%.')
 except (ValueError,OSError,subprocess.SubprocessError) as error:return dict(ok=False,state='failed',text=str(error) if isinstance(error,ValueError) else 'The hardware command did not complete. Check the device controls.')
def main():
 try:
  request=json.loads(sys.stdin.read(10001));result=execute(str(request.get('id','')),request.get('parameters'))
 except (ValueError,TypeError,AttributeError):result=dict(ok=False,state='failed',text='Invalid command parameters.')
 print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
