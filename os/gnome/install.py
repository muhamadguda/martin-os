#!/usr/bin/env python3
"""Install additive GNOME realms without editing the existing Hyprland setup."""
import ast
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent
HOME = Path.home()
config = HOME / '.config/martin-gnome'
config.mkdir(parents=True, exist_ok=True)
# Keep ordinary application preferences, isolate desktop/toolkit-specific settings.
excluded = {'martin-gnome', 'dconf', 'gtk-3.0', 'gtk-4.0', 'hypr', 'omarchy',
            'quickshell', 'autostart', 'environment.d', 'xdg-desktop-portal', 'systemd'}
for original in (HOME / '.config').iterdir():
    target = config / original.name
    if original.name not in excluded and not target.exists() and not target.is_symlink():
        target.symlink_to(original, target_is_directory=original.is_dir())
(config / 'dconf-profile').write_text('user-db:martingnome\n')
extension = HOME / '.local/share/gnome-shell/extensions/martin-gnome@martin.local'
extension.parent.mkdir(parents=True, exist_ok=True)
shutil.copytree(ROOT / 'extension', extension, dirs_exist_ok=True)
subprocess.run(['glib-compile-schemas', '--strict', str(extension / 'schemas')], check=True)
env = {**os.environ, 'XDG_CONFIG_HOME': str(config), 'DCONF_PROFILE': str(config / 'dconf-profile')}
existing = subprocess.check_output(['gsettings', 'get', 'org.gnome.shell', 'enabled-extensions'], env=env, text=True).strip()
enabled = ast.literal_eval(existing.removeprefix('@as '))
if 'martin-gnome@martin.local' not in enabled:
    enabled.append('martin-gnome@martin.local')
subprocess.run(['gsettings', 'set', 'org.gnome.shell', 'enabled-extensions', repr(enabled)], env=env, check=True)
subprocess.run(['gsettings', 'set', 'org.gnome.shell', 'disable-user-extensions', 'false'], env=env, check=True)
(ROOT / 'session.sh').chmod(0o755)
print('Installed realms and isolated GNOME configuration:', config)
