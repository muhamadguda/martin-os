"""Real config validation, settings retention, repeat apply and rollback on invalid foot."""
import json,os,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='appearance-test-') as temp:
 home=Path(temp);config=home/'.config';(config/'foot').mkdir(parents=True);(config/'gtk-3.0').mkdir();(config/'xsettingsd').mkdir()
 foot=config/'foot/foot.ini';foot.write_text('[main]\nfont=monospace:size=9\n[scrollback]\nlines=5432\n[key-bindings]\nclipboard-copy=Control+Shift+c\n')
 (config/'gtk-3.0/settings.ini').write_text('[Settings]\nuser-owned-option=true\n');(config/'xsettingsd/xsettingsd.conf').write_text('Gdk/WindowScalingFactor 2\nNet/ThemeName "old"\n')
 env=dict(os.environ,HOME=temp,XDG_CONFIG_HOME=str(config),XDG_DATA_HOME=str(home/'.local/share'),MARTIN_APPEARANCE_NO_GSETTINGS='1',MARTIN_OS_SESSION='0')
 def apply(name):return subprocess.run([str(ROOT/'os/bin/martin-app-appearance'),name],env=env,capture_output=True,text=True)
 for name in ('halo','solace','tide','monolith','atlas','vanguard','observatory','halo'):
  result=apply(name);assert result.returncode==0,result.stderr
  value=json.loads(result.stdout);assert Path(value['backup']).stat().st_mode & 0o777==0o700
  assert 'lines=5432' in foot.read_text() and foot.read_text().count('# BEGIN MARTIN REALM APPEARANCE')==1
  assert 'user-owned-option=true' in (config/'gtk-3.0/settings.ini').read_text()
  assert 'Gdk/WindowScalingFactor 2' in (config/'xsettingsd/xsettingsd.conf').read_text()
 # A broken user config fails actual foot validation; all pre-change settings restored.
 foot.write_text(foot.read_text()+'\n[main]\ninvalid-qa-option=yes\n')
 paths=[config/'gtk-3.0/settings.ini',config/'gtk-4.0/settings.ini',config/'xsettingsd/xsettingsd.conf',foot,config/'martin/os/foot-theme.ini'];before={p:p.read_bytes() for p in paths}
 result=apply('solace');assert result.returncode!=0 and 'Foot settings were not changed' in result.stderr,result
 assert all(p.read_bytes()==data for p,data in before.items())
 print('PASS all realm configs, preserved user settings/bindings/scaling, private backups, repeated apply and actual invalid-config rollback')
