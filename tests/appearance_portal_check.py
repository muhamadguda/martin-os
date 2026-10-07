"""Exercise the real read-only backend and standard portal frontend on a private bus."""
import json,os,subprocess,tempfile,time,signal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='appearance-portal-') as temp:
 home=Path(temp);env=dict(os.environ,HOME=temp,XDG_CONFIG_HOME=str(home/'.config'),XDG_DATA_HOME=str(home/'.local/share'),XDG_DATA_DIRS=str(home/'.local/share')+':/usr/local/share:/usr/share',XDG_CURRENT_DESKTOP='MARTIN:Hyprland',MARTIN_OS_SESSION='0',GSETTINGS_BACKEND='keyfile',NO_AT_BRIDGE='1');config=home/'.config/martin/os';config.mkdir(parents=True)
 subprocess.run([str(ROOT/'os/bin/martin-app-appearance'),'halo'],env=env,check=True,capture_output=True)
 (home/'.config/xdg-desktop-portal/martin-portals.conf').write_text('[preferred]\ndefault=none\norg.freedesktop.impl.portal.Settings=martin\n')
 bus=subprocess.Popen(['dbus-daemon','--session','--nofork','--print-address=1'],env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True);env['DBUS_SESSION_BUS_ADDRESS']=bus.stdout.readline().strip();assert env['DBUS_SESSION_BUS_ADDRESS']
 children=[]
 try:
  for executable in [str(ROOT/'os/bin/martin-appearance-portal'),'/usr/lib/xdg-desktop-portal']:
   children.append(subprocess.Popen([executable],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
  def call(namespace,key,impl=False):
   return subprocess.run(['gdbus','call','--session','--dest','org.freedesktop.impl.portal.desktop.martin' if impl else 'org.freedesktop.portal.Desktop','--object-path','/org/freedesktop/portal/desktop','--method',('org.freedesktop.impl.portal.Settings' if impl else 'org.freedesktop.portal.Settings')+'.Read',namespace,key],env=env,capture_output=True,text=True,timeout=5)
  deadline=time.monotonic()+12
  while True:
   result=call('org.freedesktop.appearance','color-scheme')
   if result.returncode==0:break
   assert time.monotonic()<deadline,result.stderr;time.sleep(.2)
  for name in ('halo','monolith','solace','vanguard','atlas','tide','observatory'):
   stage=config/'theme.tmp';theme=json.loads((ROOT/'identity/themes'/name/'shell/theme.json').read_text());stage.write_text(json.dumps(theme));stage.replace(config/'theme.json')
   stage=config/'prefs.tmp';stage.write_text(json.dumps({'textScale':1.25,'reducedMotion':True}));stage.replace(config/'ui-preferences.json');time.sleep(.4)
   assert ('uint32 '+str(1 if theme['dark'] else 2)) in call('org.freedesktop.appearance','color-scheme').stdout
   accent=call('org.freedesktop.appearance','accent-color');assert accent.returncode==0 and '-1.0' not in accent.stdout,accent
   expected=tuple(int(theme['c']['accent'][i:i+2],16)/255 for i in (1,3,5));assert all(str(round(v,4))[:5] in accent.stdout for v in expected),(name,accent.stdout,expected)
   assert 'uint32 1' in call('org.freedesktop.appearance','reduced-motion').stdout
   assert 'false' in call('org.gnome.desktop.interface','enable-animations').stdout
  # Read-only interface rejects unknown keys, including anything resembling a write.
  assert call('org.freedesktop.appearance','execute',True).returncode!=0
  before=call('org.freedesktop.appearance','accent-color').stdout;(config/'theme.json').write_text('{partial');time.sleep(.4);assert call('org.freedesktop.appearance','accent-color').stdout==before
  print('PASS real private D-Bus backend + standard frontend: seven realm RGB accents, light/dark, reduced motion, unknown setting refusal and partial-file retention')
 finally:
  for p in reversed(children):p.terminate()
  bus.terminate()
  for p in children+[bus]:
   try:p.wait(timeout=3)
   except subprocess.TimeoutExpired:p.kill();p.wait()
