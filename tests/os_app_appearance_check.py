"""Verify real installed Qt/GTK/foot styling on an isolated compositor."""
import asyncio,json,os,shutil,subprocess,time
from pathlib import Path
from os_intent_continuity_check import ROOT,home,env,run,realm,ipc
import sys
sys.path.insert(0,str(ROOT/'identity'))
from forge.themes import THEMES
OUTPUT=Path('/home/guda/diagnostics/martin-ux-release')
async def main():
 appenv=dict(env,XDG_DATA_HOME=str(home/'.local/share'),QT_QPA_PLATFORMTHEME='kde',QT_STYLE_OVERRIDE='kvantum',MARTIN_OS_SESSION='0',MARTIN_APPEARANCE_NO_GSETTINGS='0',GSETTINGS_BACKEND='keyfile',GSK_RENDERER='cairo',NO_AT_BRIDGE='1')
 appenv.pop('GTK_THEME',None)
 appenv['GDK_BACKEND']='wayland'
 # A real private portal frontend and the shipped Martin appearance backend.
 subprocess.run([str(ROOT/'os/bin/martin-app-appearance'),'halo'],env=appenv,check=True,capture_output=True)
 portal_config=home/'.config/xdg-desktop-portal/martin-portals.conf';portal_config.write_text('[preferred]\ndefault=none\norg.freedesktop.impl.portal.Settings=martin\n')
 appenv['XDG_CURRENT_DESKTOP']='MARTIN:Hyprland';appenv['XDG_DATA_DIRS']=str(home/'.local/share')+':/usr/local/share:/usr/share'
 bus=subprocess.Popen(['dbus-daemon','--session','--nofork','--print-address=1'],env=appenv,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
 appenv['DBUS_SESSION_BUS_ADDRESS']=bus.stdout.readline().strip()
 children=[subprocess.Popen([executable],env=appenv,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) for executable in (str(ROOT/'os/bin/martin-appearance-portal'),'/usr/lib/xdg-desktop-portal')]
 import atexit
 def close_bus():
  for process in reversed(children+[bus]):
   process.terminate()
   try:process.wait(timeout=3)
   except subprocess.TimeoutExpired:process.kill();process.wait()
 atexit.register(close_bus)
 await asyncio.sleep(1)
 foot=home/'.config/foot/foot.ini';foot.parent.mkdir(parents=True,exist_ok=True)
 foot.write_text('[main]\nfont=monospace:size=9\n[scrollback]\nlines=3210\n[key-bindings]\nclipboard-copy=Control+Shift+c\n')
 for name,t in THEMES.items():
  await realm(name);await ipc('dismiss');td=ROOT/'identity/themes'/name;config=home/'.config';data=home/'.local/share';kn=t['kname']
  report=json.loads(subprocess.check_output([str(ROOT/'os/bin/martin-app-appearance'),name],env=appenv,text=True));assert report['ok']
  contents=foot.read_text();assert 'lines=3210' in contents and 'clipboard-copy=Control+Shift+c' in contents and contents.count('# BEGIN MARTIN REALM APPEARANCE')==1
  for sub in ('color-schemes','icons'):(data/sub).mkdir(parents=True,exist_ok=True)
  target=data/'color-schemes'/f'{kn}.colors';target.unlink(missing_ok=True);target.symlink_to(td/'colors'/f'{kn}.colors')
  target=data/'icons'/f'{kn}-Icons';target.unlink(missing_ok=True);target.symlink_to(td/'icons'/f'{kn}-Icons')
  (config/'Kvantum').mkdir(exist_ok=True);target=config/'Kvantum'/kn;target.unlink(missing_ok=True);target.symlink_to(td/'kvantum'/kn)
  (config/'Kvantum/kvantum.kvconfig').write_text('[General]\ntheme='+kn+'\n')
  # Use the complete published native KDE palette, including disabled and selection roles.
  palette=(td/'colors'/f'{kn}.colors').read_text();(config/'kdeglobals').write_text(palette+f"\n[KDE]\nwidgetStyle=kvantum\n[Icons]\nTheme={kn}-Icons\n")
  subprocess.run(['kwriteconfig6','--file',str(config/'kdeglobals'),'--group','General','--key','font',f"{t['type']['ui']},{t['type']['size']},-1,5,400,0,0,0,0,0,0,0,0,0,0,1"],env=appenv,check=True)
  for kind,command in [('qt',['/tmp/martin-qa-appearance']),('gtk3',['/usr/bin/python3',str(ROOT/'tests/appearance_gtk.py'),'3']),('gtk4',['/usr/bin/python3',str(ROOT/'tests/appearance_gtk.py'),'4']),('foot',['foot','--config',str(foot),'--title','Martin OS · native terminal','sh','-c','printf "\\n  MARTIN OS · A considered workspace\\n\\n  Agent activity   Mission results   Saved routines\\n\\n  \\033[31mError\\033[0m  \\033[32mReady\\033[0m  \\033[33mReview\\033[0m  \\033[34mWorking\\033[0m\\n\\n  Your existing bindings and scrollback are preserved.\\n"; read answer'])]:
   logfile=OUTPUT/f'25-{name}-{kind}.log'
   with logfile.open('w') as log:
    process=subprocess.Popen(command,env=appenv,stdout=log,stderr=log)
    try:
     deadline=time.monotonic()+12;window=None
     while not window and time.monotonic()<deadline:
      await asyncio.sleep(.3);assert process.poll() is None,(name,kind,logfile.read_text())
      windows=json.loads(run(['hyprctl','clients','-j']));window=next((w for w in windows if w.get('pid')==process.pid),None)
     await asyncio.sleep(.8)
     assert window,(name,kind,'native window missing',windows)
     run(['hyprctl','dispatch','focuswindow','address:'+window['address']]);await asyncio.sleep(.3)
     run(['grim',str(OUTPUT/f'25-{name}-{kind}.png')])
     text=logfile.read_text();assert 'Theme parsing error' not in text and 'Failed to load' not in text,(name,kind,text)
     if kind=='gtk3':assert 'GTK3 '+kn in text,(name,text)
     if kind=='gtk4':
      assert t['type']['ui']+' '+str(t['type']['size']) in text,(name,text)
      assert 'Adwaita dark '+str(t['dark']) in text,(name,text)
      assert 'Error setting' not in text,(name,text)
      if name!='halo':assert 'category 0' not in text,(name,'realm accent remained default blue',text)
     if kind=='qt':assert 'kvantum' in text.lower() and t['c']['bg'] in text.lower(),(name,text)
    finally:
     process.terminate()
     try:process.wait(timeout=3)
     except subprocess.TimeoutExpired:process.kill();process.wait()
   await asyncio.sleep(.2)
  print('PASS',name,'real Qt/Kvantum, GTK3 widgets, GTK4/libadwaita through real appearance portal, foot palette and preserved user bindings',flush=True)
asyncio.run(main())
