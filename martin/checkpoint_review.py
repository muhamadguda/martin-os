"""Explicit, short-lived file-undo previews for the desktop activity view."""
import hashlib
import secrets
import stat
import threading
import time
from pathlib import Path
from martin import checkpoints as cp

_lock = threading.RLock()
_previews = {}


def fingerprint(path):
    path = Path(path)
    if path.is_symlink():
        return ("link", str(path.readlink()))
    if not path.exists():
        return ("missing",)
    if path.is_dir():
        if cp._dir_size(path, cp.MAX_DIR) > cp.MAX_DIR:
            raise ValueError("A folder exceeds the supported recovery size.")
        return ("directory", path.stat().st_mode, tuple((str(child.relative_to(path)), fingerprint(child))
                                   for child in sorted(path.iterdir())))
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > cp.MAX_FILE:
        raise ValueError("A path is not a supported regular file.")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    info = path.stat()
    return ("file", info.st_mode, digest.hexdigest())


def recent():
    return [dict(id=d.name, at=d.stat().st_mtime, undone=(d / "UNDONE").exists(),
                 recoveryPath=str(d),files=len(cp.entries(d)),recovered=len(cp.progress(d)["applied"]),errors=cp.progress(d).get("errors",[])) for d in reversed(cp.turns()[-12:])]


def preview(turn):
    with _lock:
        directory = next((d for d in cp.turns() if d.name == turn), None)
        if directory is None or (directory / "UNDONE").exists():
            raise ValueError("That file change is no longer available to undo.")
        entries = cp.entries(directory)
        done=set(cp.progress(directory)["applied"])
        supported = [e for e in entries if not e.get("skipped") and e["path"] not in done]
        if not supported:
            raise ValueError("This change has no supported file backups.")
        for entry in supported:
            if entry.get("copy") and not (directory / "files" / entry["copy"]).exists():
                raise ValueError("A file backup is missing; nothing will be restored.")
        state = {e["path"]: fingerprint(e["path"]) for e in supported}
        state[str(directory / "manifest.jsonl")] = fingerprint(directory / "manifest.jsonl")
        state[str(directory / "recovery.json")] = fingerprint(directory / "recovery.json")
        for entry in supported:
            if entry.get("copy"):
                backup = directory / "files" / entry["copy"]
                state[str(backup)] = fingerprint(backup)
        # Expire and bound previews; tokens never grant authority over arbitrary paths.
        now = time.monotonic()
        for token in list(_previews):
            if _previews[token][0] < now or len(_previews) >= 20:
                del _previews[token]
        token = secrets.token_urlsafe(24)
        _previews[token] = (now + 120, turn, state)
        return dict(turn=turn, token=token,recoveryPath=str(directory), files=[dict(path=e["path"],
                    action="already recovered" if e["path"] in done else "skipped" if e.get("skipped") else "restore" if e["existed"] else "move to recovery",
                    reason=e.get("skipped", "")) for e in entries],
                    scope="Recorded file changes only. App actions and external changes are not covered.")


def apply(token,can_recover=None):
    with _lock:
        selected = _previews.pop(str(token), None)
        if not selected or selected[0] < time.monotonic():
            raise ValueError("The preview expired. Review the files again.")
        _, turn, state = selected
        def guard():
            if can_recover:can_recover(turn)
            if any(fingerprint(path) != before for path, before in state.items()):
                raise ValueError("A file changed after your preview. Nothing was undone; review again.")
        return cp.undo(turn,guard=guard)


def _request(command,jobs=None):
    def can_recover(turn):
        if jobs and str(turn).startswith("job-"):
            job=jobs.jobs.get(str(turn)[4:]);process=jobs.procs.get(str(turn)[4:])
            if job and job.status in ("running","queued") or process and process.poll() is None:
                raise ValueError("This task is still active. Stop it and wait for the worker to exit before reviewing recovery.")
    try:
        action = command.get("action")
        if action == "list":
            return dict(type="checkpoint_result", ok=True, action=action, turns=recent())
        if action == "preview":
            can_recover(str(command.get("turn","")))
            return dict(type="checkpoint_result", ok=True, action=action,
                        preview=preview(str(command.get("turn", ""))))
        if action == "undo":
            result = apply(command.get("token"),can_recover)
            return dict(type="checkpoint_result", action=action, **result, text=cp.describe(result))
        raise ValueError("Unknown file-recovery action.")
    except (ValueError, OSError, KeyError) as error:
        return dict(type="checkpoint_result", ok=False, action=command.get("action"), text=str(error))


def request(command,jobs=None):
    result=_request(command,jobs)
    if command.get("requestId"):result["requestId"]=str(command["requestId"])
    if result.get("turn"):result["recoveryPath"]=str(cp.ROOT/result["turn"])
    return result
