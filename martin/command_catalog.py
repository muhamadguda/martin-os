"""Omarchy's installed command catalog, shared by the OS and local intent router.

Only stored IDs execute. User text and classifier output never become shell code.
"""
from __future__ import annotations
import argparse
import configparser
import json
import os
from pathlib import Path
import re
import shlex
import time
import subprocess
import unicodedata

from martin import host
from martin.host import WINDOWS

DEFAULT = Path('/usr/share/omarchy/default/omarchy/omarchy-menu.jsonc')
USER = Path.home() / '.config/omarchy/extensions/omarchy-menu.jsonc'


def normalize(text):
    return ' '.join(re.findall(r'[^\W_]+', unicodedata.normalize('NFKC', str(text)).casefold()))


def parse(path):
    try:
        # Match Omarchy's JSONC dialect: whole-line comments and trailing commas.
        raw = re.sub(r'^\s*//[^\n]*(\n|$)', '', Path(path).read_text(), flags=re.M)
        data = json.loads(re.sub(r',(\s*[}\]])', r'\1', raw))
        return data.get('items', data)
    except (OSError, ValueError, AttributeError):
        return {}


def applications():
    """Installed desktop entries, including user overrides; never parse Exec as a shell."""
    if WINDOWS:
        from martin.host import desktop
        try:
            found = desktop.start_menu()
        except Exception as e:
            print('start menu:', repr(e), flush=True)
            return []
        return [{'id': 'app:'+target, 'type':'app', 'title':title, 'sub':'Apps', 'description':'',
                 'names':[normalize(n) for n in (title, 'open '+title, 'launch '+title, 'start '+title)],
                 'confirmation':False, 'when':'', 'action':target}
                for title, target in found if not re.match(r'(?i)uninstall|remove ', title)]
    directories = [Path(os.environ.get('XDG_DATA_HOME', str(Path.home()/'.local/share')))/'applications']
    directories += [Path(p)/'applications' for p in os.environ.get('XDG_DATA_DIRS', '/usr/local/share:/usr/share').split(':')]
    seen = set()
    rows = []
    for directory in directories:
        if not directory.is_dir(): continue
        for path in sorted(directory.rglob('*.desktop')):
            ident = str(path.relative_to(directory)).replace('/', '-')
            if ident in seen: continue
            seen.add(ident)
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                parser.read(path)
                entry = parser['Desktop Entry']
                if entry.get('Type') != 'Application' or entry.get('Hidden', '').lower() == 'true' or entry.get('NoDisplay', '').lower() == 'true': continue
                title = entry.get('Name', '').strip()
                if not title or not entry.get('Exec'): continue
            except (configparser.Error, KeyError, OSError): continue
            names = [title, 'open '+title, 'launch '+title, 'start '+title]
            rows.append({'id': 'app:'+ident, 'type':'app', 'title':title, 'sub':'Apps', 'description':entry.get('Comment', ''),
                         'names':[normalize(n) for n in names], 'confirmation':False, 'when':'',
                         'action':'uwsm app -- '+shlex.quote(ident)})
    return rows


def _catalog(default=DEFAULT, user=USER):
    entries = {}
    for source in (parse(default), parse(user)):
        for key, value in source.items():
            if isinstance(value, dict):
                entries[key] = {**entries.get(key, {}), **value}
    # Omarchy's two runtime providers; apps are provided natively by DesktopEntries.
    providers = {'fonts': ('omarchy-font-list', 'omarchy-font-set'),
                 'power-profiles': ('omarchy-powerprofiles-list', 'omarchy-powerprofiles-set autodetect')}
    for parent, value in list(entries.items()):
        spec = providers.get(value.get('provider'))
        if not spec: continue
        try:
            result = subprocess.run([spec[0]], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=2)
        except (OSError, subprocess.TimeoutExpired): continue
        if result.returncode: continue
        for index, label in enumerate(result.stdout.splitlines()):
            label = label.strip()
            if label: entries[parent + '.provider-' + str(index)] = {'label': label, 'action': spec[1] + ' ' + shlex.quote(label)}
    rows = []
    for key, value in entries.items():
        if not value.get('action'):
            continue
        parts = key.split('.')
        parents = [entries.get('.'.join(parts[:i]), {}).get('label', parts[i-1]) for i in range(1, len(parts))]
        label = value.get('label', key)
        aliases = value.get('aliases', [])
        if isinstance(aliases, str): aliases = [aliases]
        full = ' '.join(parents + [label])
        names = [label, full, key.replace('.', ' '), *aliases]
        # Power requests commonly use these two-word spellings.
        if key == 'system.logout': names += ['log out', 'sign out']
        if key == 'system.shutdown': names += ['shut down', 'power off']
        if key == 'system.reboot': names += ['restart computer', 'restart pc', 'reboot computer']
        from martin.gate import classify_shell
        confirmation = bool(classify_shell(value['action'])) or key.startswith(('remove.', 'install.', 'update.', 'system.')) and key != 'system.lock'
        rows.append({'confirmation': confirmation, 'id': key, 'title': label, 'sub': ' › '.join(parents),
                     'names': list(dict.fromkeys(normalize(n) for n in names)),
                     'description': value.get('description', ''),
                     'action': value['action'], 'when': value.get('when', '')})
    if Path(default) == DEFAULT:
        rows.extend(applications())
        from martin.command_params import rows as parameter_rows
        rows.extend(parameter_rows())
    return rows


_CACHE = None
_CACHE_KEY = None
_CACHE_TIME = 0.0


def catalog(default=DEFAULT, user=USER):
    global _CACHE, _CACHE_KEY, _CACHE_TIME
    def stamp(path):
        try: return Path(path).stat().st_mtime_ns
        except OSError: return None
    key = (str(default), str(user), stamp(default), stamp(user))
    if _CACHE is None or key != _CACHE_KEY or time.monotonic() - _CACHE_TIME > 60:
        _CACHE = _catalog(default, user)
        _CACHE_KEY = key
        _CACHE_TIME = time.monotonic()
    return _CACHE


def simple(text):
    q = normalize(text)
    if len(q.split()) > 12 or re.search(r'\b(and|then|also|except|unless|without|not|never|dont|don t|can t|explain|why|how)\b', q):
        return None
    q = re.sub(r'^(?:hey )?(?:martin )?(?:please )?(?:can you |could you |would you )?', '', q)
    q = re.sub(r' please$', '', q)
    return q


def exact(text, rows):
    q = simple(text)
    if not q: return None
    matches = [r for r in rows if q in r['names']]
    return matches[0] if len(matches) == 1 else None


def match(text, rows=None, classify=True):
    rows = catalog() if rows is None else rows
    from martin.command_params import parse as parse_parameters
    parameters=parse_parameters(text)
    if parameters:
        row=next((r for r in rows if r['id']==parameters[0]),None)
        if row:return dict(row,values=parameters[1])
    q = simple(text)
    if not q: return None
    hit = exact(text, rows)
    if hit or not classify: return hit
    # Bound the model to a small relevant shortlist rather than hundreds of similar labels.
    words = set(q.split()) - {'open', 'show', 'the', 'my', 'me', 'a', 'to', 'want', 'i'}
    scored = []
    for row in rows:
        tokens = set(' '.join(row['names']).split())
        overlap = len(words & tokens)
        if overlap: scored.append((overlap / max(1, len(words)), row))
    scored.sort(key=lambda r: r[0], reverse=True)
    best = scored[0][0] if scored else 0
    candidates = [r for score, r in scored[:6] if score >= max(.5, best - .15)]
    if not candidates: return None
    from martin import decision
    answer = decision.choose_command(text, candidates)
    return next((r for r in candidates if r['id'] == answer), None)


def available(row):
    if not row.get('when'): return True
    try:
        return subprocess.run(host.shell(row['when'], login=True), stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2).returncode == 0
    except (OSError, subprocess.TimeoutExpired): return False


def run(row):
    if row.get("parameters"):
        from martin.command_params import execute
        return execute(row["id"],row.get("values",{}))["ok"]
    if not available(row): return False
    if WINDOWS and row.get('type') == 'app':
        os.startfile(row['action'])
        return True
    subprocess.Popen(host.shell(row['action'], login=True), stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return True


def run_report(identifier, rows=None):
    """Report the stored action's actual startup outcome, never execute query text."""
    rows = catalog() if rows is None else rows
    row = next((item for item in rows if item['id'] == identifier), None)
    if not row:
        return dict(ok=False, state='failed', text='This action is no longer available.')
    title = row['title']
    if row.get('parameters'):return dict(ok=False,state='failed',title=title,text='Review the command parameters before running.')
    if not available(row):
        return dict(ok=False, state='unavailable', title=title, text=title + ' is unavailable in this session.')
    if os.environ.get('MARTIN_OS_TEST') == '1' and not identifier.startswith('qa.'):
        return dict(ok=False, state='failed', title=title, text='Action execution is disabled in this test session.')
    if WINDOWS and row.get('type') == 'app':
        try:
            os.startfile(row['action'])
        except OSError:
            return dict(ok=False, state='failed', title=title, text='Could not start ' + title + '.')
        return dict(ok=True, state='started', title=title, text='Started ' + title + '.')
    try:
        process = subprocess.Popen(host.shell(row['action'], login=True), stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            code = process.wait(timeout=.4)
        except subprocess.TimeoutExpired:
            return dict(ok=True, state='started', title=title, text='Started ' + title + '.', pid=process.pid)
        if code:
            return dict(ok=False, state='failed', title=title, text='Could not run ' + title + '.', exitCode=code)
        return dict(ok=True, state='completed', title=title, text='Command finished: ' + title + '.')
    except OSError:
        return dict(ok=False, state='failed', title=title, text='Could not start ' + title + '.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('verb', choices=['list', 'match', 'run', 'run-report'])
    parser.add_argument('value', nargs='?', default='')
    args = parser.parse_args()
    rows = catalog()
    if args.verb == 'list':
        print(json.dumps([{k:v for k,v in r.items() if k not in ('action', 'when')} for r in rows if r.get('type') != 'app'], ensure_ascii=False))
    elif args.verb == 'run-report':
        print(json.dumps(run_report(args.value, rows), ensure_ascii=False))
    elif args.verb == 'match':
        row = match(args.value, rows)
        print(json.dumps({'id': row['id'] if row else None}))
    else:
        row = next((r for r in rows if r['id'] == args.value), None)
        if not row or not run(row): raise SystemExit(1)

if __name__ == '__main__': main()
