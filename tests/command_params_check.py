"""Parameters are bounded, native argv is literal and timer success requires saved evidence."""
import os,tempfile
from pathlib import Path
from unittest.mock import patch
from martin import command_params as p
from martin.command_catalog import match,run_report
for identifier,spec in p.SPECS.items():
 values={f['key']:f['default'] for f in spec['parameters']};assert p.validate(identifier,values)
for value in [-1,101,True,'$(touch x)','30;echo unsafe','NaN','35.5']:
 assert not p.execute('os.volume',{'percent':value})['ok']
assert p.parse('volume 35')==('os.volume',{'percent':'35'})
assert not p.parse('volume 35 and delete my files')
assert match('brightness 40',rows=p.rows(),classify=False)['values']=={'percent':'40'}
assert not run_report('os.volume',p.rows())['ok']
if os.name=='nt':
 from martin.host import desktop
 with patch.dict(os.environ,{'MARTIN_OS_TEST':'0'}),patch.object(desktop,'set_volume',return_value=True) as volume,patch.object(desktop,'set_brightness',return_value=False) as light:
  assert p.execute('os.volume',{'percent':35})['ok'];volume.assert_called_once_with(35)
  assert not p.execute('os.brightness',{'percent':40})['ok'];light.assert_called_once_with(40)
else:
 with patch.dict(os.environ,{'MARTIN_OS_TEST':'0'}),patch('subprocess.run') as run:
  assert p.execute('os.volume',{'percent':35})['ok'];assert run.call_args.args[0]==['wpctl','set-volume','-l','1.0','@DEFAULT_AUDIO_SINK@','35%']
  assert p.execute('os.brightness',{'percent':40})['ok'];assert run.call_args.args[0]==['brightnessctl','set','40%']
class Reminder:
 def __init__(self):self.items=[]
 def add_reminder(self,at,text):
  from datetime import datetime
  self.items.append(dict(at=datetime.fromisoformat(at).timestamp(),text=text))
 def _reminders(self):return self.items
r=Reminder();result=p.execute('os.timer',{'minutes':5,'label':'Tea $(literal)'},r);assert result['ok'] and r.items[0]['text']=='Tea $(literal)'
r.add_reminder=lambda *args:None
assert not p.execute('os.timer',{'minutes':10,'label':'Not saved'},r)['ok']
assert not p.execute('os.timer',{'minutes':5,'label':'Tea'})['ok']
print('PASS bounded parameters, non-shell argv, anchored local parsing, form-required catalog and evidence-backed reminder receipts')
# Exercise the actual daemon reminder writer against a disposable file.
import ast,json,time
from datetime import datetime
source=ast.parse(Path('martin/daemon.py').read_text())
owner=next(node for node in source.body if isinstance(node,ast.ClassDef) and any(isinstance(m,ast.FunctionDef) and m.name=='add_reminder' for m in node.body))
methods=[node for node in owner.body if isinstance(node,ast.FunctionDef) and node.name in ['add_reminder','_reminders']]
module=ast.Module(body=[ast.ClassDef(name='ActualReminderWriter',bases=[],keywords=[],body=methods,decorator_list=[])],type_ignores=[]);ast.fix_missing_locations(module)
namespace=dict(datetime=datetime,time=time,json=json,re=__import__('re'),log=lambda value:None)
exec(compile(module,'actual-reminder-writer','exec'),namespace)
with tempfile.TemporaryDirectory() as directory:
 writer=namespace['ActualReminderWriter']();writer.REMINDERS=Path(directory)/'reminders.json';writer.push=lambda:None
 result=p.execute('os.timer',dict(minutes='2',label='Reviewed timer'),writer)
 assert result['ok'] and json.loads(writer.REMINDERS.read_text())[0]['text']=='Reviewed timer'
print('PASS actual daemon reminder method saves exact reviewed label to disk before acknowledging')
