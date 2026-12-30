"""Undo for everything MARTIN's brain changes on disk.

Before the brain writes, edits or deletes a file, a PreToolUse hook (`martin checkpoint-hook`,
in ~/Martin/.claude/settings.json) copies the file as it is into a checkpoint for the
current turn: one conversation exchange = one checkpoint, so "undo that" means "undo what
you just did", however many files it touched.

  ~/Martin/.checkpoints/<turn>/manifest.jsonl   one line per file: path, existed, copy, tool
  ~/Martin/.checkpoints/<turn>/files/<n>        the saved content
  ~/Martin/.checkpoints/CURRENT                 the turn id (written by the daemon per request)

`martin undo` / "undo that" restores the newest turn that hasn't been undone: files that
existed get their old content back, files the brain created are moved to
~/Martin/.checkpoints/<turn>/removed/ (never deleted outright). `martin undo --list` shows
recent turns. Old checkpoints expire after 7 days.

Covered: Claude's Write/Edit/MultiEdit/NotebookEdit, and rm/mv/cp/trash/redirects in Bash
(best effort: plain paths, globs; not arbitrary scripts). Files over 50 MB and directories
over 200 MB aren't copied (noted in the manifest).
"""

import glob
from martin.host import WINDOWS, fcntl, private
import secrets
from contextlib import contextmanager
import hashlib
import json
import os
import re
import shlex
import shutil
import time
from pathlib import Path

HOME = Path.home()
ROOT = HOME / "Martin" / ".checkpoints"
MAX_FILE = 50 * 1024 * 1024
MAX_DIR = 200 * 1024 * 1024
KEEP_DAYS = 7


def set_turn(turn: str):
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / "CURRENT").write_text(turn)


def current_turn() -> str:
    try:
        t = (ROOT / "CURRENT").read_text().strip()
        if t:
            return t
    except OSError:
        pass
    return time.strftime("%Y%m%d-%H%M%S") + "-cli"


def _dir_size(p: Path, limit: int) -> int:
    total = 0
    for root, _, files in os.walk(p):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
            if total > limit:
                return total
    return total


@contextmanager
def turn_lock(turn):
    if not turn or Path(turn).name!=turn or turn in (".",".."):raise ValueError("Invalid checkpoint identity.")
    ROOT.mkdir(parents=True,exist_ok=True);ROOT.chmod(0o700)
    directory=ROOT/turn;directory.mkdir(parents=True,exist_ok=True);directory.chmod(0o700)
    with (directory/".lock").open("a") as stream:
        private(stream.fileno())
        fcntl.flock(stream,fcntl.LOCK_EX)
        try:yield
        finally:fcntl.flock(stream,fcntl.LOCK_UN)

def save(paths, tool: str, turn: str | None = None) -> int:
    turn=turn or current_turn()
    with turn_lock(turn):return _save(paths,tool,turn)

def _save(paths, tool: str, turn: str | None = None) -> int:
    """Checkpoint these paths (as they are now) into the turn. Returns how many were saved."""
    turn = turn or current_turn()
    d = ROOT / turn
    man = d / "manifest.jsonl"
    seen = set()
    if man.exists():
        seen = {json.loads(l)["path"] for l in man.read_text().splitlines() if l.strip()}
    n = 0
    for raw in paths:
        p = Path(os.path.expanduser(str(raw)))
        if not p.is_absolute():
            p = (HOME / "Martin" / p)
        p = Path(os.path.normpath(p))
        key = str(p)
        if key in seen or str(ROOT) in key:        # first state in a turn wins; never checkpoint ourselves
            continue
        seen.add(key)
        entry = {"path": key, "tool": tool, "ts": time.time(), "existed": p.exists() or p.is_symlink()}
        if entry["existed"]:
            (d / "files").mkdir(parents=True, exist_ok=True)
            copy = d / "files" / hashlib.sha1(key.encode()).hexdigest()[:16]
            try:
                if p.is_symlink():
                    entry["link"] = os.readlink(p)
                elif p.is_dir():
                    if _dir_size(p, MAX_DIR) > MAX_DIR:
                        entry["skipped"] = "directory over 200 MB"
                    else:
                        shutil.copytree(p, copy, symlinks=True)
                        entry["copy"], entry["dir"] = copy.name, True
                elif p.stat().st_size > MAX_FILE:
                    entry["skipped"] = "file over 50 MB"
                else:
                    shutil.copy2(p, copy)
                    entry["copy"] = copy.name
            except OSError as e:
                entry["skipped"] = str(e)[:120]
        d.mkdir(parents=True, exist_ok=True)
        with open(man, "a") as f:
            private(f.fileno())
            f.write(json.dumps(entry) + "\n")
        n += 1
    return n


# ---- which paths a tool call is about to change ------------------------------------------
MUTATING = re.compile(r"^(rm|unlink|rmdir|mv|cp|trash|trash-put|gio|truncate|shred|sed|tee|install|ln|touch|chmod|dd)$")


def _from_git_bash(p: str) -> str:
    """/c/Users/x and /tmp/x, as Git Bash writes them, are C:/Users/x and the temp folder to everyone else."""
    if not WINDOWS:
        return p
    if p.startswith("/tmp/"):
        import tempfile
        return tempfile.gettempdir() + p[4:]
    return re.sub(r"^/([a-zA-Z])/", r"\1:/", p)


def paths_from_shell(cmd: str) -> list[str]:
    """Best effort: files a shell command will overwrite, move or delete."""
    out = []
    for part in re.split(r"\s*(?:&&|\|\||;|\|)\s*", cmd):
        # redirects: > file, >> file, tee file
        for m in re.finditer(r"(?<![<&0-9])>{1,2}\s*([^\s;&|]+)", part):
            if not m.group(1).startswith("/dev/"):
                out.append(m.group(1))
        try:
            words = shlex.split(part.replace("\\", "/") if WINDOWS else part, posix=True)
        except ValueError:
            continue
        if not words:
            continue
        prog = os.path.basename(words[0])
        if prog == "sudo" and len(words) > 1:
            words, prog = words[1:], os.path.basename(words[1])
        if not MUTATING.match(prog):
            continue
        args = [w for w in words[1:] if not w.startswith("-")]
        if prog == "gio":
            if not args or args[0] not in ("trash", "remove", "move", "copy"):
                continue
            args = args[1:]
        if prog == "sed" and not any(w.startswith("-i") for w in words[1:]):
            continue
        if prog == "sed":
            args = args[1:]                          # the script, then the files
        if prog in ("mv", "cp", "install", "ln") and len(args) >= 2:
            dest = args[-1]
            out.append(dest if not os.path.isdir(os.path.expanduser(dest)) else
                       os.path.join(dest, os.path.basename(args[0].rstrip("/"))))
            if prog == "mv":
                out += args[:-1]
            continue
        if prog == "dd":
            out += [w[3:] for w in words if w.startswith("of=")]
            continue
        out += args
    expanded = []
    for p in out:
        p = _from_git_bash(os.path.expanduser(p))
        hits = glob.glob(p) if any(c in p for c in "*?[") else [p]
        expanded += hits[:500]
    return expanded


POWERSHELL = {"remove-item", "ri", "rm", "rmdir", "rd", "del", "erase", "clear-content", "clc", "rename-item", "ren", "rni",
              "set-content", "sc", "add-content", "ac", "out-file", "tee-object", "tee", "new-item", "ni",
              "move-item", "mi", "mv", "move", "copy-item", "cpi", "cp", "copy"}


def paths_from_powershell(cmd: str) -> list[str]:
    """Best effort, as above. Takes every plain word of a changing command: a word that isn't a path costs
    nothing, a path that was missed can't be undone."""
    out = []
    for part in re.split(r"[;|{}\n]|&&", cmd):
        words = re.findall(r"\"[^\"]*\"|'[^']*'|[^\s,()]+", part)
        out += [words[i + 1] for i, w in enumerate(words[:-1]) if re.fullmatch(r"1?>{1,2}", w)]
        if words and words[0].lower() in POWERSHELL:
            args = [w for w in words[1:] if not re.match(r"-[A-Za-z]", w)]
            out += args
            if words[0].lower() in ("move-item", "mi", "mv", "move", "copy-item", "cpi", "cp", "copy") and len(args) > 1:
                out += [args[-1].strip("\"'") + "/" + re.split(r"[\\/]", a.strip("\"'"))[-1] for a in args[:-1]]   # into a folder
    expanded = []
    for p in out:
        p = re.sub(r"(?i)\$env:(\w+)", r"%\1%", p.strip("\"'"))
        p = os.path.expandvars(os.path.expanduser(re.sub(r"(?i)^\$home(?=[\\/]|$)", "~", p)))
        if p and "$" not in p and "\n" not in p and len(p) < 400:           # its own variables only PowerShell knows
            expanded += (glob.glob(p) if any(c in p for c in "*?[") else [p])[:500]
    return expanded


def paths_for_tool(tool: str, inp: dict) -> list[str]:
    if tool in ("Write", "Edit", "MultiEdit"):
        return [inp.get("file_path", "")] if inp.get("file_path") else []
    if tool == "NotebookEdit":
        return [inp.get("notebook_path", "")] if inp.get("notebook_path") else []
    if tool in ("Bash", "Monitor"):
        return paths_from_shell(inp.get("command", ""))
    if tool == "PowerShell":
        return paths_from_powershell(inp.get("command", ""))
    return []


# ---- undo --------------------------------------------------------------------------------
def turns() -> list[Path]:
    if not ROOT.exists():
        return []
    return sorted((d for d in ROOT.iterdir() if d.is_dir() and (d / "manifest.jsonl").exists()),
                  key=lambda d: d.stat().st_mtime)


def entries(d: Path) -> list[dict]:
    return [json.loads(l) for l in (d / "manifest.jsonl").read_text().splitlines() if l.strip()]


def progress(directory):
    try:return json.loads((directory/"recovery.json").read_text())
    except FileNotFoundError:return {"applied":[],"copies":{},"errors":[]}

def save_progress(directory,value):
    staging=directory/(".recovery-"+secrets.token_hex(6))
    try:
        with staging.open("w") as stream:
            private(stream.fileno());json.dump(value,stream,indent=2);stream.flush();os.fsync(stream.fileno())
        os.replace(staging,directory/"recovery.json")
    finally:
        if staging.exists():staging.unlink()

def own_errand(d: Path) -> bool:
    """Changed by a check or the nightly tidy-up, which nobody asked for just now: "undo that" never means these."""
    if not d.name.startswith("job-"):
        return False
    try:
        job = json.loads((HOME / "Martin/jobs" / d.name[4:] / "job.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return job.get("kind") == "check" or str(job.get("title", "")).startswith("Dream:")


def undo(turn: str | None = None, guard=None) -> dict:
    """Restore recorded paths; preserve every displaced version and retry failed paths."""
    cands=[d for d in turns() if not (d/"UNDONE").exists() and (d.name==turn if turn else not own_errand(d))]
    if not cands:return {"ok":False,"why":"There's nothing of mine to undo."}
    d=cands[-1]
    with turn_lock(d.name):
        if guard:guard()
        if (d/"UNDONE").exists():return {"ok":False,"why":"That change was already recovered."}
        state=progress(d);restored=[];removed=[];skipped=[];failed=[]
        applied=set(state["applied"])
        for entry in reversed(entries(d)):
            p=Path(entry["path"]);key=str(p)
            if key in applied:continue
            if entry.get("skipped"):
                skipped.append(f"{p} ({entry['skipped']})");continue
            keep=None
            try:
                if not entry["existed"]:
                    if p.exists() or p.is_symlink():
                        dest=d/"removed"/(hashlib.sha256(key.encode()).hexdigest()[:20]+"-"+secrets.token_hex(4))/p.name
                        dest.parent.mkdir(parents=True,exist_ok=True);shutil.move(str(p),dest)
                        state["copies"][key]=str(dest);removed.append(key)
                else:
                    if entry.get("copy") and not (d/"files"/entry["copy"]).exists():raise OSError("Saved backup is missing")
                    if p.exists() or p.is_symlink():
                        keep=d/"redo"/(hashlib.sha256(key.encode()).hexdigest()[:20]+"-"+secrets.token_hex(4))/p.name
                        keep.parent.mkdir(parents=True,exist_ok=True);shutil.move(str(p),keep)
                    p.parent.mkdir(parents=True,exist_ok=True)
                    try:
                        if "link" in entry:os.symlink(entry["link"],p)
                        elif entry.get("dir"):shutil.copytree(d/"files"/entry["copy"],p,symlinks=True)
                        else:shutil.copy2(d/"files"/entry["copy"],p)
                    except OSError:
                        if keep is not None:
                            if p.exists():shutil.rmtree(p) if p.is_dir() else p.unlink()
                            shutil.move(str(keep),p)
                        raise
                    if keep is not None:state["copies"][key]=str(keep)
                    restored.append(key)
                applied.add(key);state["applied"]=sorted(applied);state["errors"]=[];save_progress(d,state)
            except OSError as error:failed.append(f"{p} ({error})")
        state["errors"]=failed;state["skipped"]=skipped;state["at"]=time.time();save_progress(d,state)
        if not failed:(d/"UNDONE").write_text(time.strftime("%Y-%m-%d %H:%M:%S"))
        return {"ok":not failed,"partial":bool(failed or skipped),"turn":d.name,"restored":restored,"removed":removed,"skipped":skipped+failed,"retryable":bool(failed),"copies":state["copies"],"why":"Some recorded files could not be recovered. Review the remaining paths before retrying." if failed else ""}


def describe(r: dict) -> str:
    """One spoken line about an undo."""
    if not r.get("ok") and not r.get("turn"):
        return r.get("why", "I couldn't undo that.")
    name = lambda p: Path(p).name
    parts = []
    if r["restored"]:
        parts.append("restored " + (name(r["restored"][0]) if len(r["restored"]) == 1 else f"{len(r['restored'])} files"))
    if r["removed"]:
        parts.append("removed " + (name(r["removed"][0]) if len(r["removed"]) == 1 else f"{len(r['removed'])} new files"))
    if not parts:
        return r.get("why") or "That change had no supported files to restore."
    line = ("Partly recovered: " if r.get("partial") else "Undone: ") + " and ".join(parts) + "."
    if r["skipped"]:
        line += f" {len(r['skipped'])} couldn't be restored."
    if r.get("retryable"):line += " Review the remaining paths to retry. Completed files will not be changed again."
    return line


def prune():
    cut = time.time() - KEEP_DAYS * 86400
    for d in turns():
        if d.stat().st_mtime < cut:
            shutil.rmtree(d, ignore_errors=True)
