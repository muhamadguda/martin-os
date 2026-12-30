"""Google Tasks, two-way, for both brains: what Gemini on your phone saves lands in MARTIN, and ticking it off here ticks it there.

Gemini creates tasks and reminders in Google Tasks (notes go to Keep, which has no API for personal accounts, so tell
Gemini "add it to my tasks"). This reads that list every few minutes, brings new tasks into ~/Martin/memory/todo.md (the
same list as /todo and /todos), tells you about them, mirrors completions both ways, and pushes /todo additions back.

  martin tasks [list|sync|add <text>|done <n>]      martin connect google      (one-time sign-in)

Setup (about five minutes, once): Google Cloud console -> new project -> enable "Google Tasks API" -> OAuth consent screen
(External, Testing, add your own account as a test user) -> Credentials -> OAuth client ID, type Desktop -> download the JSON to
~/.config/martin/google_client.json -> `martin connect google` (a browser tab asks you to allow Tasks; nothing else is requested).
The token lives in ~/.config/martin/google_token.json (mode 600). The scope is Tasks only.

Every task line in todo.md carries a hidden marker <!--gt:LIST/TASK--> so the two sides stay matched. The first sync is a
baseline: your existing open tasks are imported quietly, and only tasks that appear afterwards ping you.
"""

from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from martin.host import private

HOME = Path.home()
CONF = HOME / ".config/martin"
CLIENT = CONF / "google_client.json"
TOKEN = CONF / "google_token.json"
MEM = HOME / "Martin" / "memory"
TODOS = MEM / "todo.md"
NOTES = MEM / "notes.md"
STATE = MEM / "google-tasks-state.json"
SCOPES = ["https://www.googleapis.com/auth/tasks"]
BASE = "https://tasks.googleapis.com/tasks/v1"
MARK = re.compile(r"\s*<!--gt:([^/]+)/([^>]+)-->")


def configured() -> bool:
    return TOKEN.exists()


def _creds():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    c = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if not c.valid and c.refresh_token:
        c.refresh(Request())
        with TOKEN.open("w") as f:
            f.write(c.to_json())
            private(f.fileno())
    return c


def api(method: str, path: str, params: dict | None = None, body: dict | None = None):
    """One call to the Tasks REST API. Returns the JSON (or {})."""
    import requests
    r = requests.request(method, BASE + path, params=params, json=body, timeout=20,
                         headers={"Authorization": f"Bearer {_creds().token}"})
    if r.status_code == 204:
        return {}
    r.raise_for_status()
    return r.json()


def setup() -> int:
    if not CLIENT.exists():
        print(__doc__.split("Setup", 1)[1].split("Every task", 1)[0].strip().replace("(about", "Setup (about", 1))
        print(f"\nThen save the file as {CLIENT} and run: martin connect google")
        return 1
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT), SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", open_browser=True,
                                  authorization_prompt_message="A browser tab opens: allow MARTIN to manage your Google Tasks.")
    CONF.mkdir(parents=True, exist_ok=True)
    with TOKEN.open("w") as f:
        f.write(creds.to_json())
        private(f.fileno())
    lists = api("GET", "/users/@me/lists").get("items", [])
    print(f"Connected. {len(lists)} task list(s): " + ", ".join(l["title"] for l in lists))
    return 0


# ---- the local list (todo.md) ----
def _read_lines() -> list[str]:
    try:
        return TODOS.read_text().splitlines()
    except OSError:
        return []


def _write_lines(lines: list[str]):
    TODOS.parent.mkdir(parents=True, exist_ok=True)
    TODOS.write_text("\n".join(lines) + ("\n" if lines else ""))


def clean(line: str) -> str:
    """A todo line without its hidden marker."""
    return MARK.sub("", line)


def marker(line: str):
    m = MARK.search(line)
    return (m.group(1), m.group(2)) if m else None


def _state() -> dict:
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def _save(st: dict):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, indent=1))


def _due(t: dict) -> str:
    d = t.get("due")
    if not d:
        return ""
    try:
        return " (due " + datetime.fromisoformat(d.replace("Z", "+00:00")).strftime("%a %d %b") + ")"
    except ValueError:
        return ""


def sync(on_new=None, call=None) -> dict:
    """Pull Google Tasks into todo.md, mirror completions, return {"new": [...], "completed": [...], "baseline": bool}.
    `on_new(title, due_text, notes)` is called for each task that appeared since the last sync (not on the first run)."""
    call = call or api
    st = _state()
    baseline = not st.get("synced")
    known: dict = st.get("known", {})
    lines = _read_lines()
    by_id = {marker(l)[1]: i for i, l in enumerate(lines) if marker(l)}
    out = {"new": [], "completed": [], "baseline": baseline}
    for lst in call("GET", "/users/@me/lists").get("items", []):
        lid = lst["id"]
        params = {"showCompleted": "true", "showHidden": "true", "maxResults": 100}
        for t in call("GET", f"/lists/{lid}/tasks", params).get("items", []):
            tid, title = t["id"], (t.get("title") or "").strip()
            if not title:
                continue
            done = t.get("status") == "completed"
            if tid in by_id:                                                    # a task we already have: mirror completion
                i = by_id[tid]
                if done and "[ ]" in lines[i]:
                    lines[i] = lines[i].replace("[ ]", "[x]", 1)
                    out["completed"].append(title)
                continue
            if done or tid in known:
                known[tid] = {"title": title, "done": done}
                continue
            lines.append(f"- [ ] {title}{_due(t)} <!--gt:{lid}/{tid}-->")      # new open task: bring it in
            known[tid] = {"title": title, "done": False}
            out["new"].append(title)
            if t.get("notes"):
                with open(NOTES, "a") as f:
                    f.write(f"- {datetime.now():%Y-%m-%d %H:%M} (note on task '{title}') {t['notes'].strip()[:300]}\n")
            if on_new and not baseline:
                on_new(title, _due(t).strip(" ()"), t.get("notes") or "")
    _write_lines(lines)
    st.update(known=known, synced=time.time())
    _save(st)
    return out


def add(title: str, call=None) -> str | None:
    """Create a task in the default list; returns its marker id ("LIST/TASK") or None."""
    if not configured():
        return None
    call = call or api
    try:
        t = call("POST", "/lists/@default/tasks", body={"title": title.strip()[:1000]})
        lid = "@default"
        st = _state(); st.setdefault("known", {})[t["id"]] = {"title": title, "done": False}; _save(st)
        return f"{lid}/{t['id']}"
    except Exception:
        return None


def complete(lid: str, tid: str, call=None) -> bool:
    call = call or api
    try:
        call("PATCH", f"/lists/{lid}/tasks/{tid}", body={"status": "completed"})
        return True
    except Exception:
        return False
