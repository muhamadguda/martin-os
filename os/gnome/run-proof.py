#!/usr/bin/env python3
"""Run actual GNOME in a private bus and temporary settings, without logging out."""
import hashlib
import json
import datetime
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
root = Path(__file__).resolve().parent
output = Path.home() / 'diagnostics/martin-gnome'
output.mkdir(parents=True, exist_ok=True)
(output / 'result.json').unlink(missing_ok=True)
with tempfile.TemporaryDirectory(prefix='martin-gnome-proof-', ignore_cleanup_errors=True) as folder:
    temp = Path(folder)
    env = dict(os.environ)
    for key in ['DBUS_SESSION_BUS_ADDRESS', 'DCONF_PROFILE', 'SHELL_BACKGROUND_IMAGE', 'GTK_THEME',
                'HYPRLAND_INSTANCE_SIGNATURE', 'QT_STYLE_OVERRIDE', 'QT_QPA_PLATFORMTHEME']:
        env.pop(key, None)
    for kind in ['CONFIG', 'DATA', 'CACHE', 'RUNTIME']:
        path = temp / kind.lower()
        path.mkdir(mode=0o700)
        env[f'XDG_{kind}_HOME' if kind != 'RUNTIME' else 'XDG_RUNTIME_DIR'] = str(path)
    env.update(XDG_CURRENT_DESKTOP='GNOME', XDG_SESSION_TYPE='wayland', GSETTINGS_BACKEND='keyfile',
               MARTIN_GNOME_PROOF_DIR=str(output))
    extension = temp / 'data/gnome-shell/extensions/martin-gnome@martin.local'
    shutil.copytree(root / 'extension', extension)
    subprocess.run(['glib-compile-schemas', '--strict', str(extension / 'schemas')], check=True)
    settings = temp / 'config/glib-2.0/settings'
    settings.mkdir(parents=True)
    (settings / 'keyfile').write_text('[org/gnome/shell]\nenabled-extensions=["martin-gnome@martin.local"]\n')
    with (output / 'runtime.log').open('w') as log:
        result = subprocess.run(['dbus-run-session', '--', 'gnome-shell', '--headless', '--virtual-monitor',
            '1280x720', '--wayland-display', 'martin-proof', '--automation-script', str(root / 'runtime-proof.js')],
            env=env, stdout=log, stderr=subprocess.STDOUT)
    # Portals may mount FUSE paths in the private runtime; unmount only these test mounts.
    for mount in ['doc', 'gvfs']:
        subprocess.run(['fusermount3', '-u', str(temp / 'runtime' / mount)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    exit_code = result.returncode
    if exit_code == 0:
        artifact = output / 'result.json'
        evidence = json.loads(artifact.read_text())
        evidence['verifiedAtUTC'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        evidence['gnomeVersion'] = subprocess.check_output(['gnome-shell', '--version'], text=True).strip()
        evidence['sourceSHA256'] = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((root / 'extension').rglob('*')) if p.is_file() and p.name != 'gschemas.compiled'}
        artifact.write_text(json.dumps(evidence, indent=2) + '\n')
raise SystemExit(exit_code)
