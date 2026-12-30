"""The swiss-army-knife command set for the Telegram bot (and anything else that wants slash commands).

Three kinds of command, in one table:
  local   runs right here on the laptop, instantly, for free (system cards, screenshot, volume, notes, todos,
          reminders, GitHub, files, dice...). Read-only unless it says so; the few that change things
          (reboot, restart, unwatch) ask for a tap first.
  ask     turns into a request to MARTIN's brain with a template ("/define x" -> "Define x in under 80 words...").
  daemon  talks to the daemon (listening mode, cancel).

`CMDS` is the table, `lookup(name)` finds one, `menu()` is what Telegram shows (max 100), `help_text()` /
`all_text()` are the /help and /commands screens. Handlers return a `Reply` (text, photo, document, buttons,
confirm) or a plain string.
"""

from __future__ import annotations

import json
import os
import random
import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from martin import host

HOME = Path.home()
MEM = HOME / "Martin" / "memory"
NOTES = MEM / "notes.md"
INBOX = MEM / "inbox.md"
PARKED = MEM / "parked.md"
WINS = MEM / "wins.md"
GOAL = MEM / "goal.md"
JOURNAL = MEM / "journal"
SKILL_DIRS = (HOME / "Martin" / "skills", HOME / ".claude" / "skills")
TODOS = MEM / "todo.md"
SHOTS = HOME / "Downloads" / "Telegram"
MAX_FILE = 45 * 1024 * 1024
DENY = (".ssh", ".gnupg", ".aws", ".config/martin/telegram", ".config/martin/unlock", ".claude", ".codex", ".netrc",
        ".local/share/keyrings", ".password-store", ".env", "id_rsa", "id_ed25519", ".git-credentials")


@dataclass
class Reply:
    text: str = ""
    photo: str | None = None
    document: str | None = None
    ask: str | None = None                  # hand this to MARTIN's brain instead
    daemon: dict | None = None              # a command for the daemon, e.g. {"cmd": "set", "key": "effort", "value": "high"}
    setting: dict | None = None             # a bridge setting to persist, e.g. {"voice": True}
    confirm: tuple | None = None            # (question, handler name, args): the bridge shows Yes / No buttons
    remind: dict | None = None              # {"at": ts, "text": str, "repeat": [...]}: the bridge schedules it


@dataclass
class Cmd:
    name: str
    cat: str
    help: str
    kind: str                               # local | ask | daemon
    spec: str = ""                          # local: handler name; ask: template; daemon: command
    args: str = "none"                      # none | opt | req
    usage: str = ""
    aliases: tuple = ()


def run(cmd, timeout: float = 15, input: str | None = None) -> str:
    try:
        r = subprocess.run(host.shell(cmd) if isinstance(cmd, str) else cmd, capture_output=True, text=True,
                           timeout=timeout, input=input)
        return (r.stdout or r.stderr or "").strip()
    except subprocess.TimeoutExpired:
        return "(timed out)"
    except OSError as e:
        return f"({e.strerror or e})"


def _clip(text: str, n: int = 3800) -> str:
    return text if len(text) <= n else text[:n - 20] + "\n... (cut)"


# ----------------------------------------------------------------------------------------------- local handlers
def h_sys(_a):
    from martin import machine as M
    return M.report(M.readings())


def _only(prefix: str):
    def f(_a):
        from martin import machine as M
        lines = M.report(M.readings()).splitlines()
        return "\n".join(l for l in lines if l.lower().startswith(prefix)) or "No reading."
    return f


def h_top(_a):
    cpu = run("ps -eo pcpu,pmem,comm --sort=-pcpu | head -6")
    mem = run("ps -eo pmem,pcpu,comm --sort=-pmem | head -6")
    return f"By CPU (cpu%, mem%, name)\n{cpu}\n\nBy memory (mem%, cpu%, name)\n{mem}"


def h_uptime(_a):
    return run(["uptime", "-p"]) + "\n" + run("uptime | sed 's/.*load/load/'")


def h_net(_a):
    ssid = run("nmcli -t -f ACTIVE,SSID,SIGNAL dev wifi | grep '^yes' | head -1")
    addr = run("ip -4 -o addr show scope global | awk '{print $2, $4}'")
    ping = run("ping -c1 -W2 1.1.1.1 | grep -o 'time=[0-9.]* ms'") or "no reply from 1.1.1.1"
    return f"Wi-Fi: {ssid or 'not on Wi-Fi'}\nAddresses:\n{addr}\nInternet: {ping}"


def h_ip(_a):
    pub = run(["curl", "-s", "--max-time", "6", "https://api.ipify.org"]) or "unknown"
    local = run("ip -4 -o addr show scope global | awk '{print $2, $4}'")
    return f"Public IP: {pub}\nLocal:\n{local}"


def h_updates(_a):
    out = run(["checkupdates"], 90)
    if not out or "(" == out[:1]:
        return "Everything is up to date." if not out else out
    lines = out.splitlines()
    return f"{len(lines)} updates waiting:\n" + "\n".join(lines[:15]) + ("\n..." if len(lines) > 15 else "")


def h_services(_a):
    a = run("systemctl --failed --no-legend --plain | awk '{print $1}'")
    b = run("systemctl --user --failed --no-legend --plain | awk '{print $1}'")
    return "Failed units:\n" + ("\n".join(x for x in (a, b) if x) or "none. All services are healthy.")


def h_errors(_a):
    out = run("journalctl -p err --since -1h -o cat --no-pager | sort | uniq -c | sort -rn | head -8", 20)
    return "System errors in the last hour:\n" + (out or "none")


def h_ps(a):
    return _clip(run(["pgrep", "-a", "-i", a.strip()]) or f"No process matching '{a.strip()}'.")


def h_shot(_a):
    SHOTS.mkdir(parents=True, exist_ok=True)
    path = SHOTS / f"screen-{datetime.now():%Y%m%d-%H%M%S}.png"
    run(["spectacle", "-b", "-n", "-f", "-o", str(path)], 25)
    if not path.exists():
        return "I couldn't capture the screen."
    return Reply(text="", photo=str(path))


def h_lock(_a):
    run(["loginctl", "lock-session"])
    return "Locked."


def h_reboot(_a):
    return Reply(confirm=("Reboot the laptop? Running jobs will be lost.", "do_reboot", ""))


def do_reboot(_a):
    subprocess.Popen(["systemctl", "reboot"])
    return "Rebooting. I'll be back in a minute or two."


def h_restartmartin(_a):
    return Reply(confirm=("Restart MARTIN's daemon? Running jobs will be lost.", "do_restartmartin", ""))


def do_restartmartin(_a):
    subprocess.Popen(["systemctl", "--user", "restart", "martin"])
    return "Restarting. Back in about 20 seconds."


def h_vol(a):
    a = a.strip().rstrip("%")
    if not a:
        return run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"]).replace("Volume:", "Volume").strip()
    if re.fullmatch(r"[+-]\d{1,2}", a):
        run(["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", f"{a[1:]}%{a[0]}"])
    elif a.isdigit():
        run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{min(100, int(a))}%"])
    else:
        return "Usage: /vol 40, /vol +10, /vol -10"
    return "Volume " + run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"]).split()[-1]


def h_mute(_a):
    run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1"]); return "Muted."


def h_unmute(_a):
    run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"]); return "Unmuted."


def h_brightness(a):
    a = a.strip().rstrip("%")
    if not a:
        return "Brightness " + run("brightnessctl -m | cut -d, -f4")
    if not a.isdigit():
        return "Usage: /brightness 60"
    run(["brightnessctl", "set", f"{max(1, min(100, int(a)))}%"])
    return "Brightness " + run("brightnessctl -m | cut -d, -f4")


def h_notify(a):
    run(["notify-send", "-a", "From your phone", "Message from your phone", a[:300]])
    return "Shown on the laptop."


def h_say(a):
    run(["martin", "say", a[:400]], 30)
    return "Said it out loud."


def h_clip(_a):
    out = run(["wl-paste", "-n"], 5)
    return _clip("Clipboard:\n" + out) if out else "The clipboard is empty."


def h_copy(a):
    subprocess.run(["wl-copy"], input=a, text=True, timeout=5)
    return "Copied to the laptop's clipboard."


def h_open(a):
    a = a.strip()
    if not re.match(r"https?://", a):
        return "Usage: /open https://example.com"
    run(["martin", "open", a], 20)
    return "Opened on the laptop."


def _safe_path(raw: str) -> Path | None:
    p = Path(os.path.expanduser(raw.strip())).resolve()
    try:
        rel = p.relative_to(HOME.resolve())
    except ValueError:
        return None
    s = str(rel)
    return None if any(d in s for d in DENY) else p


def h_get(a):
    p = _safe_path(a)
    if p is None:
        return "I only send files from your home folder, and never keys or credentials."
    if not p.is_file():
        return f"No such file: {a.strip()}"
    if p.stat().st_size > MAX_FILE:
        return "That file is over 45 MB, which is Telegram's limit for me."
    return Reply(document=str(p))


def h_nowplaying(_a):
    names = [n for n in run(["qdbus6"], 4).split() if n.startswith("org.mpris.MediaPlayer2.")]
    for n in names:
        meta = run(["qdbus6", n, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties.Get",
                    "org.mpris.MediaPlayer2.Player", "Metadata"], 4)
        status = run(["qdbus6", n, "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player.PlaybackStatus"], 3)
        title = re.search(r"xesam:title:\s*(.+)", meta)
        artist = re.search(r"xesam:artist:\s*(.+)", meta)
        if title:
            return f"{status or 'Playing'}: {title.group(1).strip()}" + (f" by {artist.group(1).strip()}" if artist else "")
    return "Nothing is playing."


# --- notes, todos, reminders
def _append(path: Path, line: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(line.rstrip("\n") + "\n")


def h_note(a):
    _append(NOTES, f"- {datetime.now():%Y-%m-%d %H:%M} {a.strip()}")
    return "Noted."


def h_notes(a):
    try:
        lines = [l for l in NOTES.read_text().splitlines() if l.strip()]
    except OSError:
        return "No notes yet. /note <text> adds one."
    n = int(a) if a.strip().isdigit() else 10
    return "Latest notes:\n" + "\n".join(lines[-n:])


def _todos():
    try:
        return [l for l in TODOS.read_text().splitlines() if l.strip()]
    except OSError:
        return []


def h_todo(a):
    from martin import gtasks
    line = f"- [ ] {a.strip()}"
    mk = gtasks.add(a) if gtasks.configured() else None             # also lands in Google Tasks (and on your phone)
    if mk:
        line += f" <!--gt:{mk}-->"
    _append(TODOS, line)
    return f"Added{' (and in Google Tasks)' if mk else ''}. You have {sum(1 for l in _todos() if '[ ]' in l)} open."


def h_todos(_a):
    from martin import gtasks
    items = _todos()
    open_ = [(i + 1, l) for i, l in enumerate(items) if "[ ]" in l]
    if not open_:
        return "Nothing on your list. /todo <text> adds one."
    return "To do:\n" + "\n".join(f"{i}. {gtasks.clean(l).replace('- [ ] ', '')}" for i, l in open_)


def h_done(a):
    from martin import gtasks
    items = _todos()
    if not a.strip().isdigit() or not (1 <= int(a) <= len(items)):
        return "Usage: /done <number from /todos>"
    i = int(a) - 1
    mk = gtasks.marker(items[i])
    items[i] = items[i].replace("[ ]", "[x]", 1)
    TODOS.write_text("\n".join(items) + "\n")
    ticked = " Ticked in Google Tasks too." if mk and gtasks.configured() and gtasks.complete(*mk) else ""
    return "Done: " + gtasks.clean(items[i]).replace("- [x] ", "") + "." + ticked


def h_tasks(_a):
    """Pull Google Tasks now, then show the list."""
    from martin import gtasks
    if not gtasks.configured():
        return "Google Tasks isn't connected yet. On the laptop: martin connect google"
    try:
        r = gtasks.sync()
    except Exception as e:
        return "I couldn't reach Google Tasks: " + re.sub(r"https?://\S+", "<link>", str(e))[:100]
    head = f"{len(r['new'])} new from Google Tasks.\n" if r["new"] else ""
    return head + h_todos("")


def h_triage(_a):
    return run(["martin", "watch", "run", "Mail triage"], 20) or "Triaging now; I'll message you if anything needs you."


_UNITS = {"s": 1, "sec": 1, "second": 1, "m": 60, "min": 60, "minute": 60, "h": 3600, "hr": 3600, "hour": 3600,
          "d": 86400, "day": 86400}
_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def parse_when(text: str, now: float | None = None):
    """"in 20m call mom" / "at 18:30 tea" / "tomorrow 9:00 gym" / "fri 17:00 x" / "2026-10-12 09:00 x"
    -> (timestamp, remaining text) or None."""
    now = now or time.time()
    t = text.strip()
    m = re.match(r"^in\s+(\d+(?:\.\d+)?)\s*([a-z]+?)s?\b\s*(.*)$", t, re.I)
    if m and m.group(2).lower() in _UNITS:
        return now + float(m.group(1)) * _UNITS[m.group(2).lower()], m.group(3).strip()
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(s|sec|m|min|h|hr|d)\b\s*(.*)$", t, re.I)
    if m:
        return now + float(m.group(1)) * _UNITS[m.group(2).lower()], m.group(3).strip()
    base = datetime.fromtimestamp(now)

    def at(day, hh, mm, ap):
        hh = int(hh)
        if ap:
            hh = hh % 12 + (12 if ap.lower() == "pm" else 0)
        return day.replace(hour=hh, minute=int(mm), second=0, microsecond=0)

    m = re.match(r"^(?:at\s+)?(\d{1,2}):(\d{2})\s*(am|pm)?\s*(.*)$", t, re.I)
    if m:
        d = at(base, m.group(1), m.group(2), m.group(3))
        if d.timestamp() <= now:
            d += timedelta(days=1)
        return d.timestamp(), m.group(4).strip()
    m = re.match(r"^tomorrow\s+(?:at\s+)?(\d{1,2}):(\d{2})\s*(am|pm)?\s*(.*)$", t, re.I)
    if m:
        return at(base + timedelta(days=1), m.group(1), m.group(2), m.group(3)).timestamp(), m.group(4).strip()
    m = re.match(r"^(mon|tue|wed|thu|fri|sat|sun)[a-z]*\s+(?:at\s+)?(\d{1,2}):(\d{2})\s*(am|pm)?\s*(.*)$", t, re.I)
    if m:
        ahead = (_DAYS.index(m.group(1).lower()) - base.weekday()) % 7
        d = at(base + timedelta(days=ahead), m.group(2), m.group(3), m.group(4))
        if d.timestamp() <= now:
            d += timedelta(days=7)
        return d.timestamp(), m.group(5).strip()
    m = re.match(r"^(\d{4}-\d{2}-\d{2})[ T](\d{1,2}):(\d{2})\s*(.*)$", t)
    if m:
        d = datetime.fromisoformat(m.group(1)).replace(hour=int(m.group(2)), minute=int(m.group(3)))
        return d.timestamp(), m.group(4).strip()
    return None


def h_remind(a):
    got = parse_when(a)
    if not got:
        return ("When? Try: /remind in 20m call mom, /remind at 18:30 tea, /remind tomorrow 9:00 gym, "
                "/remind fri 17:00 send invoice")
    at, what = got
    if not what:
        return "Remind you about what? /remind in 20m <text>"
    return Reply(text=f"Okay. I'll ping you {datetime.fromtimestamp(at):%a %H:%M}: {what}", remind={"at": at, "text": what})


def h_timer(a):
    m = re.match(r"^\s*(?:in\s+)?(\d+(?:\.\d+)?)\s*(s|sec|m|min|h|hr|d)?[a-z]*\b\s*(.*)$", a, re.I)
    if not m:
        return "Usage: /timer 25 (minutes), /timer 90s tea, /timer 2h laundry"
    secs = float(m.group(1)) * _UNITS[(m.group(2) or "m").lower()]
    what = m.group(3).strip()
    at = time.time() + secs
    return Reply(text=f"Timer set for {datetime.fromtimestamp(at):%H:%M}.",
                 remind={"at": at, "text": "Timer done" + (f": {what}" if what else "")})


def h_pomodoro(a):
    n = int(a) if a.strip().isdigit() else 4
    now, steps = time.time(), []
    t = now
    for i in range(1, n + 1):
        t += 25 * 60
        steps.append({"at": t, "text": f"Pomodoro {i} done. Take 5." if i < n else f"Pomodoro {i} done. That's the set. Take a real break."})
        if i < n:
            t += 5 * 60
            steps.append({"at": t, "text": "Break over. Back to it."})
    return Reply(text=f"{n} pomodoros: 25 on, 5 off. I'll ping at each switch. First one ends {datetime.fromtimestamp(now + 1500):%H:%M}.",
                 remind={"seq": steps})


def h_callme(a):
    """A reminder that doesn't let go: it repeats, with a voice note, until you tap Got it."""
    got = parse_when(a)
    if not got or not got[1]:
        return "Usage: /callme in 30m take the pills, /callme at 14:00 wake up, /callme tomorrow 9:00 call the bank"
    at, what = got
    return Reply(text=f"I'll call you {datetime.fromtimestamp(at):%a %H:%M}: {what}", remind={"at": at, "text": what, "alarm": True})


def h_reminders(_a):
    from martin import telegram_bridge as T
    with T.store() as d:
        rs = sorted(d.get("reminders", []), key=lambda r: r["at"])
    if not rs:
        return "No reminders pending."
    return "Pending:\n" + "\n".join(f"{i + 1}. {datetime.fromtimestamp(r['at']):%a %H:%M} {r['text']}" for i, r in enumerate(rs))


def h_unremind(a):
    from martin import telegram_bridge as T
    with T.store() as d:
        rs = sorted(d.get("reminders", []), key=lambda r: r["at"])
        if not a.strip().isdigit() or not (1 <= int(a) <= len(rs)):
            return "Usage: /unremind <number from /reminders>"
        gone = rs.pop(int(a) - 1)
        d["reminders"] = rs
    return "Cancelled: " + gone["text"]


# --- MARTIN control
def h_status(_a):
    jobs = run("martin job list | head -6")
    return "Recent jobs:\n" + (jobs or "none")


def h_quiet(a):
    out = run(["martin", "quiet", a.strip()] if a.strip().isdigit() else ["martin", "quiet", "60"], 10)
    return out or f"Quiet for {a.strip() or 60} minutes. Only urgent things get through."


def h_engaged(_a):
    return run(["martin", "engaged"], 10) or "Back to normal."


def h_schedule(_a):
    cfg = {}
    try:
        for line in (HOME / ".config/martin/config.toml").read_text().splitlines():
            m = re.match(r'^(\w+)\s*=\s*"?([^"#]*)"?', line)
            if m:
                cfg[m.group(1)] = m.group(2).strip()
    except OSError:
        pass
    return ("Your week, as I understand it:\n"
            f"Sleep: {cfg.get('quiet_hours', 'not set')}\nWake: {cfg.get('wake', 'not set')}\n"
            f"Shift: {cfg.get('shift', 'not set')} on {cfg.get('shift_days', 'weekdays')}\n"
            f"Wind-down: {cfg.get('social_hours', 'not set')}\nWeekend: Saturday and Sunday")


def h_jobs(_a):
    return _clip(run("martin job list | head -12 | cut -c1-160") or "No jobs.")


def h_job(a):
    return _clip(run(["martin", "job", "log", a.strip()], 15) or "No such job.")


def running_jobs() -> list[tuple[str, str]]:
    """[(id, title)] of jobs that are running or waiting on you."""
    out = []
    for line in run("martin job list").splitlines():
        parts = line.split(None, 2)
        if len(parts) >= 2 and parts[0] in ("running", "waiting", "queued"):
            out.append((parts[1], parts[2][:60] if len(parts) > 2 else parts[1]))
    return out


def h_steer(a):
    """Redirect a running job without stopping it: /steer also check the German sources, or /steer research: skip Reddit."""
    text = a.strip()
    jobs = running_jobs()
    if not jobs:
        return "Nothing is running right now. /jobs lists what finished."
    ref = None
    if ":" in text:
        head, _, rest = text.partition(":")
        hits = [j for j in jobs if head.strip().lower() in (j[0] + " " + j[1]).lower()]
        if len(hits) == 1:
            ref, text = hits[0][0], rest.strip()
        elif len(hits) > 1:
            return "That matches several jobs: " + "; ".join(j[1] for j in hits) + ". Use a more specific name before the colon."
    if ref is None:
        if len(jobs) > 1:
            return "More than one job is running. Say which: /steer <part of its name>: <what to change>\n" + "\n".join(f"- {j[1]}" for j in jobs)
        ref = jobs[0][0]
    out = run(["martin", "job", "tell", ref, text], 20)
    return out or f"Passed to the job: {text}"


def h_canceljob(a):
    return run(["martin", "job", "cancel", a.strip()], 15) or "Cancelled."


def h_watches(_a):
    return _clip(run("martin watch list | cut -c1-140") or "No watches.")


def _watch(act):
    def f(a):
        return run(["martin", "watch", act, a.strip()], 20)
    return f


def h_unwatch(a):
    return Reply(confirm=(f"Stop watching '{a.strip()}'?", "do_unwatch", a.strip()))


def do_unwatch(a):
    return run(["martin", "watch", "rm", a], 20)


def h_digest(_a):
    out = [run(["martin", "watch", "run", t], 20) for t in ("World news", "AI and engineering", "Business and startups")]
    return "Running today's digests now; they'll arrive here in a few minutes.\n" + "\n".join(out)


def h_brain(a):
    a = a.strip().lower()
    if a in ("claude", "codex"):
        return run(["martin", "brain", a], 20) or f"Switched to {a}."
    return "Usage: /brain claude or /brain codex. Same memory, persona and tools either way."


# --- GitHub (read-only, through the authenticated gh CLI)
def _gh(cmd, timeout=30):
    return run(cmd, timeout)


def h_prs(_a):
    mine = _gh("gh search prs --author @me --state open --json number,title,repository --jq '.[] | \"\\(.repository.nameWithOwner)#\\(.number) \\(.title)\"' --limit 10")
    rev = _gh("gh search prs --review-requested @me --state open --json number,title,repository --jq '.[] | \"\\(.repository.nameWithOwner)#\\(.number) \\(.title)\"' --limit 10")
    return f"Your open PRs:\n{mine or 'none'}\n\nWaiting on your review:\n{rev or 'none'}"


def h_issues(_a):
    return "Issues assigned to you:\n" + (_gh("gh search issues --assignee @me --state open --json number,title,repository --jq '.[] | \"\\(.repository.nameWithOwner)#\\(.number) \\(.title)\"' --limit 12") or "none")


def h_ci(a):
    repo = a.strip() or "muhamadguda/horusrepair"
    out = _gh(["gh", "run", "list", "-R", repo, "--limit", "5", "--json", "conclusion,status,name,headBranch,displayTitle",
               "--jq", '.[] | "\\(.conclusion // .status)  \\(.headBranch)  \\(.displayTitle)"'])
    return f"Latest CI runs for {repo}:\n{out or 'none'}"


def h_ghnotify(_a):
    out = _gh("gh api notifications --jq '.[] | \"\\(.repository.full_name): \\(.subject.title)\"' | head -10")
    return "GitHub notifications:\n" + (out or "none unread")


# --- find
def h_find(a):
    return _clip(run(["martin", "recall", a.strip()], 40) or "Nothing found.")


def h_files(a):
    return _clip(run(["martin", "find", a.strip()], 40) or "No matching files.")


# --- tiny fun, all local
def h_coin(_a):
    return random.choice(["Heads.", "Tails."])


def h_dice(a):
    m = re.fullmatch(r"\s*(\d{1,2})?d(\d{1,4})\s*", a or "d6")
    n, s = (int(m.group(1) or 1), int(m.group(2))) if m else (1, 6)
    rolls = [random.randint(1, s) for _ in range(n)]
    return f"{n}d{s}: {', '.join(map(str, rolls))}" + (f" = {sum(rolls)}" if n > 1 else "")


def h_pick(a):
    opts = [x.strip() for x in re.split(r",|\bor\b|\|", a) if x.strip()]
    return "Pick: " + random.choice(opts) if len(opts) >= 2 else "Usage: /pick pizza, koshari, sushi"


def h_random(a):
    m = re.fullmatch(r"\s*(-?\d+)\s*[- ,]\s*(-?\d+)\s*", a or "1 100")
    lo, hi = (int(m.group(1)), int(m.group(2))) if m else (1, 100)
    return str(random.randint(min(lo, hi), max(lo, hi)))


def h_eightball(_a):
    return random.choice(["It is certain.", "Without a doubt.", "Yes, definitely.", "Most likely.", "Signs point to yes.",
                          "Ask again later.", "Cannot predict now.", "Don't count on it.", "My sources say no.", "Very doubtful."])


def h_id(_a):
    return "Your Telegram id is in the pairing record; I only talk to paired users."


def h_ping(_a):
    return "pong"


def h_time(a):
    if a.strip():
        return Reply(ask=f"What time is it in {a.strip()} right now? One line.")
    return f"{datetime.now():%A %d %B, %H:%M} (laptop time, Cairo)"


def h_commands(_a):
    return all_text()


def h_help(_a):
    return help_text()


def h_about(_a):
    return ("I'm MARTIN, the AI that runs this laptop: always on, on your schedule, with a brain on Claude or Codex "
            "(same memory, same tools). Text or voice-note me anything, or use /commands for the shortcuts.")


# --- brain controls (OpenClaw-style /think /model /fast), diagnostics, skills
def h_think(a):
    """No argument: show the active brain's effort levels as buttons. With one: set it (Claude or Codex)."""
    if not a.strip():
        return Reply(daemon={"cmd": "brain_options", "picker": "effort"})
    lv = {"off": "low", "min": "low", "med": "medium", "hard": "high"}.get(a.strip().lower(), a.strip().lower())
    return Reply(daemon={"cmd": "brain_set", "key": "effort", "value": lv})


def h_model(a):
    """No argument: show the active brain's models as buttons. With one: switch to it."""
    if not a.strip():
        return Reply(daemon={"cmd": "brain_options", "picker": "model"})
    return Reply(daemon={"cmd": "brain_set", "key": "model", "value": a.strip()})


def h_fast(a):
    on = a.strip().lower() not in ("off", "no", "0", "false")
    return Reply(text="Quick lane " + ("on: simple questions get a first word in under a second." if on else "off: everything goes to the full brain."),
                 daemon={"cmd": "set", "key": "fast_lane", "value": on})


def h_usage(_a):
    return _clip(run(["martin", "usage", "today"], 20) or "No usage recorded yet.")


def h_doctor(_a):
    from martin import doctor
    return doctor.text()


def h_voice(a):
    v = a.strip().lower()
    if v not in ("on", "off"):
        return "Usage: /voice on or /voice off. On: I send my answers as voice notes too (in my voice)."
    return Reply(text="Voice replies " + ("on. I'll talk back." if v == "on" else "off."), setting={"voice": v == "on"})


def h_goal(a):
    if a.strip().lower() in ("clear", "none", "done"):
        GOAL.unlink(missing_ok=True)
        return "Goal cleared."
    if a.strip():
        GOAL.parent.mkdir(parents=True, exist_ok=True)
        GOAL.write_text(f"# Current goal\n{a.strip()}\n(set {datetime.now():%Y-%m-%d %H:%M})\n")
        return "Goal set. I'll keep it in front of you: " + a.strip()
    try:
        return GOAL.read_text().replace("# Current goal\n", "Goal: ").strip()
    except OSError:
        return "No goal set. /goal <what matters most right now>"


def h_journal(a):
    day = a.strip() if re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.strip()) else f"{datetime.now():%Y-%m-%d}"
    f = JOURNAL / f"{day}.md"
    if not f.exists():
        return f"No journal for {day}."
    if f.stat().st_size < 3500:
        return f.read_text()
    return Reply(text=f"Journal for {day}:", document=str(f))


def h_loop(a):
    m = re.match(r"^\s*(\d+\s*[smhd])\s+(.+)$", a, re.I)
    if not m:
        return "Usage: /loop 30m check if the build is green   (repeats on that interval; also 2h, 1d)"
    every, task = m.group(1).replace(" ", ""), m.group(2).strip()
    out = run(["martin", "watch", "add", "Loop: " + task[:40],
               task + " (This repeats. Reply NOTHING unless something is new or needs me.)", "--every", every], 20)
    return out or "Loop set."


def h_cal(a):
    from martin import connect
    if connect.configured():
        return connect.agenda(a.strip() or "today and tomorrow")
    return Reply(ask=f"What's on my calendar {a.strip() or 'today and tomorrow'}? Use the Google Calendar connector if you have it; short list.")


def h_context(_a):
    return run(["martin", "context"], 15) or "I can't reach MARTIN's daemon."


def h_compact(a):
    which = a.strip().lower() if a.strip().lower() in ("claude", "codex") else ""
    return run(["martin", "context", "compact"] + ([which] if which else []), 220) or "Nothing to compact."


def h_newsession(a):
    which = a.strip().lower() if a.strip().lower() in ("claude", "codex") else ""
    return run(["martin", "context", "new"] + ([which] if which else []), 30) or "Fresh start."


def h_helper(a):
    return _clip(run(["martin", "helper", a.strip()], 200) or "The helper didn't answer.")


def h_history(a):
    from martin import history
    n = int(a) if a.strip().isdigit() else 8
    return _clip(history.text(min(n, 15)))


def h_skills(_a):
    names = []
    for d in SKILL_DIRS:
        if d.is_dir():
            names += [f"{p.name}" for p in sorted(d.iterdir()) if (p / "SKILL.md").exists()]
    names = sorted(set(names))
    return ("Skills I can use (shared by Claude and Codex):\n" + "\n".join(names[:40])) if names else "No skills installed."


# --- ADHD-friendly tools: capture, park, start, body-double, celebrate
def h_dump(a):
    _append(INBOX, f"- {datetime.now():%Y-%m-%d %H:%M} {a.strip()}")
    n = sum(1 for _ in open(INBOX))
    return f"Captured. It's safe ({n} in your inbox). /sort when you want me to sort it into todos, notes and ideas."


def h_inbox(_a):
    try:
        lines = [l for l in INBOX.read_text().splitlines() if l.strip()]
    except OSError:
        return "Inbox is empty. /dump <anything on your mind>"
    return "Inbox:\n" + "\n".join(lines[-12:]) + ("\n..." if len(lines) > 12 else "")


def h_park(a):
    _append(PARKED, f"- {datetime.now():%Y-%m-%d %H:%M} {a.strip()}")
    return "Parked. It's safe, and we'll come back to it. Back to what you were doing?"


def h_parked(_a):
    try:
        lines = [l for l in PARKED.read_text().splitlines() if l.strip()]
    except OSError:
        return "Nothing parked."
    return "Parked thoughts:\n" + "\n".join(lines[-12:])


def h_bd(a):
    m = re.match(r"^\s*(\d{1,3})?\s*(.*)$", a)
    mins = int(m.group(1)) if m and m.group(1) else 25
    task = (m.group(2).strip() if m else "") or "your task"
    now = time.time()
    steps = [{"at": now + 2, "text": f"Body double on for {mins} min. I'm here. Task: {task}. Start with the smallest first step."}]
    t = 10
    while t < mins:
        steps.append({"at": now + t * 60, "text": f"{t} min in. Still on {task}? One line: what's done?"})
        t += 10
    steps.append({"at": now + mins * 60, "text": f"{mins} min up. What did you finish? /win it. Then /break."})
    return Reply(text=f"Body double set: {mins} minutes on {task}. I'll check in every 10.", remind={"seq": steps})


_CHEER = ["Logged. That counts.", "Win logged. Nice work.", "Done and counted.", "That's a win. Logged.", "Another one in the books.", "Good. That's real progress."]


def h_win(a):
    _append(WINS, f"- {datetime.now():%Y-%m-%d %H:%M} {a.strip()}")
    n = sum(1 for l in open(WINS) if l.startswith(f"- {datetime.now():%Y-%m-%d}"))
    return f"{random.choice(_CHEER)} {n} today."


def h_wins(_a):
    today = f"{datetime.now():%Y-%m-%d}"
    try:
        mine = [l[2:] for l in WINS.read_text().splitlines() if l.startswith("- " + today)]
    except OSError:
        mine = []
    return ("Today's wins:\n" + "\n".join(mine[-10:])) if mine else "No wins logged today yet. /win <what you did>"


def h_break(_a):
    return Reply(text="Stand up, drink some water, look away from the screen. Two minutes.",
                 remind={"at": time.time() + 120, "text": "Break's over when you are. Ready for the next small step?"})


# ----------------------------------------------------------------------------------------------- the table
C = Cmd
CMDS: list[Cmd] = [
    # --- Machine (local, instant, free)
    C("sys", "Machine", "Health card: temp, memory, battery, disk, load", "local", "h_sys"),
    C("battery", "Machine", "Battery level, health and charge limit", "local", "h_battery"),
    C("temp", "Machine", "CPU temperature", "local", "h_temp"),
    C("mem", "Machine", "Memory and swap", "local", "h_mem"),
    C("disk", "Machine", "Disk space", "local", "h_disk"),
    C("load", "Machine", "CPU load", "local", "h_load"),
    C("top", "Machine", "Top processes by CPU and memory", "local", "h_top"),
    C("uptime", "Machine", "How long the laptop has been up", "local", "h_uptime"),
    C("net", "Machine", "Wi-Fi, IP and internet check", "local", "h_net"),
    C("ip", "Machine", "Public and local IP", "local", "h_ip"),
    C("updates", "Machine", "Pending system updates", "local", "h_updates"),
    C("services", "Machine", "Failed system services", "local", "h_services"),
    C("errors", "Machine", "Recent system errors", "local", "h_errors"),
    C("ps", "Machine", "Find a process by name", "local", "h_ps", "req", "/ps firefox"),
    C("shot", "Machine", "Screenshot of the laptop", "local", "h_shot", aliases=("screenshot", "screen")),
    C("lock", "Machine", "Lock the laptop", "local", "h_lock"),
    C("reboot", "Machine", "Reboot (asks first)", "local", "h_reboot"),
    C("restartmartin", "Machine", "Restart my daemon (asks first)", "local", "h_restartmartin"),
    C("vol", "Machine", "Volume: /vol 40, /vol +10", "local", "h_vol", "opt", "/vol 40"),
    C("mute", "Machine", "Mute the laptop", "local", "h_mute"),
    C("unmute", "Machine", "Unmute the laptop", "local", "h_unmute"),
    C("brightness", "Machine", "Screen brightness: /brightness 60", "local", "h_brightness", "opt", "/brightness 60"),
    C("notify", "Machine", "Pop a notification on the laptop", "local", "h_notify", "req", "/notify call dad"),
    C("say", "Machine", "Make me say something out loud on the laptop", "local", "h_say", "req", "/say dinner is ready"),
    C("clip", "Machine", "Read the laptop's clipboard", "local", "h_clip"),
    C("copy", "Machine", "Put text on the laptop's clipboard", "local", "h_copy", "req", "/copy text"),
    C("open", "Machine", "Open a link on the laptop", "local", "h_open", "req", "/open https://..."),
    C("get", "Machine", "Send me a file from the laptop", "local", "h_get", "req", "/get ~/Documents/cv.pdf"),
    # --- Music
    C("nowplaying", "Music", "What's playing", "local", "h_nowplaying", aliases=("np",)),
    C("play", "Music", "Resume playback", "ask", "play"),
    C("pausemusic", "Music", "Pause the music", "ask", "pause", aliases=("pm",)),
    C("next", "Music", "Next track", "ask", "next track"),
    C("prev", "Music", "Previous track", "ask", "previous track"),
    C("music", "Music", "Play something: /music <song, artist or mood>", "ask", "Play this on Spotify: {args}", "req"),
    C("recommend", "Music", "Music picks that fit your taste", "ask",
      "Recommend 5 tracks or albums I haven't heard that fit my taste (see memory/self/tastes.md and my Spotify). One line each, with a sharp opinion. || "
      "Recommend 5 tracks or albums I haven't heard that fit my taste (see memory/self/tastes.md and my Spotify) for this mood: {args}. One line each, with a sharp opinion.", "opt"),
    C("playlist", "Music", "Make a Spotify playlist for a mood", "ask", "Create a Spotify playlist: {args}", "req"),
    # --- MARTIN
    C("status", "MARTIN", "What I'm doing and how I look right now", "local", "h_status"),
    C("stop", "MARTIN", "Stop what I'm doing", "daemon", "cancel"),
    C("quiet", "MARTIN", "Quiet for N minutes (urgent only)", "local", "h_quiet", "opt", "/quiet 90", aliases=("focus", "dnd")),
    C("engaged", "MARTIN", "Back to normal", "local", "h_engaged"),
    C("schedule", "MARTIN", "Your week as I understand it", "local", "h_schedule"),
    C("jobs", "MARTIN", "Background jobs", "local", "h_jobs"),
    C("job", "MARTIN", "Follow a job", "local", "h_job", "req", "/job <id>"),
    C("canceljob", "MARTIN", "Cancel a job", "local", "h_canceljob", "req", "/canceljob <id>"),
    C("steer", "MARTIN", "Redirect a running job: /steer skip Reddit", "local", "h_steer", "req", "/steer research: also check the Arabic sources"),
    C("do", "MARTIN", "Run a task in the background", "ask", "Run this as a background job and tell me when it's done: {args}", "req", "/do compare 3 laptops for me"),
    C("watches", "MARTIN", "Everything I'm watching for you", "local", "h_watches"),
    C("runwatch", "MARTIN", "Run a watch now", "local", "h_runwatch", "req", "/runwatch world news"),
    C("pausewatch", "MARTIN", "Pause a watch", "local", "h_pausewatch", "req"),
    C("resumewatch", "MARTIN", "Resume a watch", "local", "h_resumewatch", "req"),
    C("unwatch", "MARTIN", "Stop a watch (asks first)", "local", "h_unwatch", "req"),
    C("watch", "MARTIN", "Add a watch: /watch <what to keep an eye on, and when>", "ask",
      "Add a standing watch for me with `martin watch add` (pick a sensible title, schedule and whether it should be --silent): {args}", "req"),
    C("digest", "MARTIN", "Send today's digests now", "local", "h_digest"),
    C("brief", "MARTIN", "My day: calendar, mail, what needs me", "ask", "Give me my day brief: calendar, emails that need me, and anything waiting. Short."),
    C("undo", "MARTIN", "Undo the last file change you made", "ask", "Undo the files you changed in your last turn."),
    C("brain", "MARTIN", "Switch brain: /brain claude or codex", "local", "h_brain", "opt"),
    C("model", "MARTIN", "Pick the model for the active brain (buttons)", "local", "h_model", "opt", "/model opus"),
    C("think", "MARTIN", "Pick the thinking effort for the active brain (buttons)", "local", "h_think", "opt", "/think high", aliases=("effort",)),
    C("fast", "MARTIN", "Quick lane on or off", "local", "h_fast", "opt", "/fast on"),
    C("usage", "MARTIN", "My token and quota usage today", "local", "h_usage"),
    C("doctor", "MARTIN", "Self-check: services, links, config, watches", "local", "h_doctor"),
    C("voice", "MARTIN", "Voice-note replies: /voice on|off", "local", "h_voice", "req", "/voice on"),
    C("btw", "MARTIN", "A side question that won't derail what we're doing", "ask",
      "Side question (answer in two lines, then drop it so we can get back to what we were doing): {args}", "req", "/btw what's the capital of Peru"),
    C("goal", "MARTIN", "Set or show the one goal that matters now", "local", "h_goal", "opt", "/goal ship the intake fix"),
    C("history", "MARTIN", "The last few exchanges of today: /history 10", "local", "h_history", "opt"),
    C("journal", "MARTIN", "Your journal for today, or /journal 2026-10-05", "local", "h_journal", "opt"),
    C("loop", "MARTIN", "Repeat a check: /loop 30m is the build green", "local", "h_loop", "req"),
    C("skills", "MARTIN", "Skills I have (shared by Claude and Codex)", "local", "h_skills"),
    C("makeskill", "MARTIN", "Turn something into a reusable skill", "ask",
      "Turn this into a reusable skill in ~/Martin/skills (a SKILL.md with name, description, steps), then say what you made in two lines: {args}", "req"),
    C("dream", "MARTIN", "Tidy my memory now (normally nightly)", "ask",
      "Dream: consolidate my memory. Read today's journal and logs, update memory/user.md, preferences.md, projects and self/history.md (true events only), merge duplicates, remove stale or wrong entries, keep entries short and dated, touch nothing outside ~/Martin/memory, and write a three-line summary of what changed to memory/dreams.md."),
    # --- ADHD-friendly (Guda has ADHD: capture fast, start small, park tangents, celebrate)
    C("now", "Focus", "The ONE thing to do right now", "ask",
      "What is the one thing I should do right now? Look at my todos (memory/todo.md), my goal (memory/goal.md), my calendar and the time of day (my shift is 16:00-01:00 Mon-Fri). Give ONE action with a time estimate and the smallest first step. Nothing else."),
    C("begin", "Focus", "Get me started: the smallest first step", "ask",
      "Help me start: {args}. Give the smallest first step doable in two minutes, then at most three more steps with time estimates. No preamble.", "req", "/begin the invoice email"),
    C("unstuck", "Focus", "I'm stuck", "ask",
      "I'm stuck on: {args}. Name what's blocking in one line, then the smallest next action (under two minutes). If it's really a decision, give your pick.", "req"),
    C("breakdown", "Focus", "Break it into tiny steps", "ask",
      "Break this into at most five tiny steps, each with a time estimate and a done-when: {args}", "req"),
    C("dump", "Focus", "Brain dump: capture anything instantly", "local", "h_dump", "req", "/dump call bank, idea for intake, buy milk"),
    C("inbox", "Focus", "Your captured dumps", "local", "h_inbox"),
    C("sort", "Focus", "Sort the inbox into todos, notes and ideas", "ask",
      "Sort my inbox (memory/inbox.md) into todos (memory/todo.md), notes (memory/notes.md) and ideas; empty the inbox; reply with a three-line summary."),
    C("park", "Focus", "Park a tangent so it's safe", "local", "h_park", "req", "/park idea: voice orders for Horus"),
    C("parked", "Focus", "Everything parked", "local", "h_parked"),
    C("bd", "Focus", "Body double: I sit with you. /bd 25 the report", "local", "h_bd", "opt", "/bd 25 the report"),
    C("win", "Focus", "Log a win", "local", "h_win", "req", "/win sent the invoice"),
    C("wins", "Focus", "Today's wins", "local", "h_wins"),
    C("break", "Focus", "A 2-minute reset, then I call you back", "local", "h_break"),
    C("new", "MARTIN", "Fresh conversation (any brain): /new, /new codex", "local", "h_newsession", "opt"),
    C("context", "MARTIN", "How full each brain's context is", "local", "h_context"),
    C("compact", "MARTIN", "Compact the conversation: /compact, /compact codex", "local", "h_compact", "opt"),
    # --- Notes, time, reminders
    C("remind", "Time", "Reminder: /remind in 20m tea", "local", "h_remind", "req", "/remind at 18:30 tea"),
    C("callme", "Time", "A reminder that rings until you answer: /callme at 14:00 wake up", "local", "h_callme", "req", "/callme in 30m take the pills", aliases=("call",)),
    C("reminders", "Time", "Pending reminders", "local", "h_reminders"),
    C("unremind", "Time", "Cancel a reminder", "local", "h_unremind", "req"),
    C("timer", "Time", "Timer in minutes: /timer 25", "local", "h_timer", "req", "/timer 25 tea"),
    C("pomodoro", "Time", "Pomodoros: 25 on, 5 off", "local", "h_pomodoro", "opt"),
    C("note", "Time", "Save a note", "local", "h_note", "req", "/note idea: ..."),
    C("notes", "Time", "Your latest notes", "local", "h_notes", "opt"),
    C("todo", "Time", "Add a to-do (also in Google Tasks)", "local", "h_todo", "req"),
    C("todos", "Time", "Your to-do list", "local", "h_todos"),
    C("done", "Time", "Tick off a to-do by number (also in Google Tasks)", "local", "h_done", "req"),
    C("tasks", "Time", "Pull your Google Tasks (what Gemini saved) and show the list", "local", "h_tasks"),
    C("triage", "Work", "Triage my email now: label, archive, tell me what needs me", "local", "h_triage"),
    C("time", "Time", "The time, or in another place: /time Tokyo", "local", "h_time", "opt"),
    C("remember", "Time", "Teach me something about you", "ask", "Remember this about me, in the right memory file: {args}", "req"),
    C("forget", "Time", "Make me forget something", "ask", "Forget this from your memory: {args}", "req"),
    C("find", "Time", "Search my memory and past chats", "local", "h_find", "req"),
    C("files", "Time", "Find files on the laptop", "local", "h_files", "req"),
    # --- Work
    C("ci", "Work", "Latest CI runs (default: Horus Repair)", "local", "h_ci", "opt", "/ci owner/repo"),
    C("prs", "Work", "Your open PRs and reviews waiting", "local", "h_prs"),
    C("issues", "Work", "Issues assigned to you", "local", "h_issues"),
    C("ghnotify", "Work", "Unread GitHub notifications", "local", "h_ghnotify"),
    C("helper", "Work", "Run a task with every connector: Gmail, Drive, Vercel, Supabase...", "local", "h_helper", "req", "/helper unread mail from Anthropic"),
    C("deploys", "Work", "Vercel deployments and any failures", "ask", "Check my Vercel projects: latest deployments, any failed or building. Short summary."),
    C("db", "Work", "Supabase project status", "ask", "Check my Supabase projects: status, anything paused or unhealthy, and recent errors. Short summary."),
    C("mail", "Work", "Unread mail that needs me", "ask", "Check my Gmail for email that needs a reply or action from the last 2 days. Short list.", aliases=("gmail",)),
    C("cal", "Work", "Calendar: /cal, /cal tomorrow, /cal week", "local", "h_cal", "opt"),
    C("standup", "Work", "A standup from yesterday's commits", "ask", "Write my standup (done, doing, blockers) from yesterday's git activity in ~/src/horusrepair and ~/src/martin. Three short lines."),
    # --- Know
    C("ask", "Know", "Ask me anything", "ask", "{args}", "req"),
    C("search", "Know", "Search the web", "ask", "Search the web for: {args}. Give the answer, then at most 2 sources.", "req"),
    C("news", "Know", "News now, or on a topic", "ask", "Top news right now, 5 short items. || Top news right now about {args}, 5 short items.", "opt"),
    C("define", "Know", "Define a word or term", "ask", "Define '{args}' in under 60 words, with a short example.", "req"),
    C("explain", "Know", "Explain it simply", "ask", "Explain this simply, like I'm smart but new to it, in under 120 words: {args}", "req"),
    C("translate", "Know", "Translate (English <-> Arabic by default)", "ask", "Translate this (to Arabic if it's English, to English otherwise, or to the language I name): {args}", "req"),
    C("summarize", "Know", "Summarize a link or text", "ask", "Summarize this in 5 bullet points: {args}", "req", aliases=("tldr",)),
    C("wiki", "Know", "Quick encyclopedia answer", "ask", "Give a short, accurate overview of {args}, like a good encyclopedia lead.", "req"),
    C("calc", "Know", "Calculate", "ask", "Calculate: {args}. Show the result and one line of working.", "req"),
    C("convert", "Know", "Convert units or currency", "ask", "Convert: {args}. Use live rates if it's currency.", "req"),
    C("weather", "Know", "Weather: /weather or /weather Alexandria", "ask", "Weather in Cairo now, today and tomorrow, in 2 lines. || Weather in {args} now, today and tomorrow, in 2 lines.", "opt"),
    C("fx", "Know", "Exchange rates: /fx usd egp", "ask", "Current USD to EGP rate, and how it moved this week. || Current exchange rate: {args}.", "opt"),
    C("crypto", "Know", "Crypto price", "ask", "Current price and 24h move for Bitcoin and Ethereum. || Current price and 24h move for {args}.", "opt"),
    C("stock", "Know", "Stock price and what moved it", "ask", "Current price and what moved {args} today, in 2 lines.", "req"),
    C("prayer", "Know", "Prayer times for Cairo today", "ask", "Today's prayer times in Cairo, one line."),
    C("flight", "Know", "Flight status", "ask", "Status of flight {args}: departure, arrival, delays.", "req"),
    C("track", "Know", "Track a package", "ask", "Track this package: {args}. Say where it is and the ETA.", "req"),
    # --- Build
    C("code", "Build", "Write code for something", "ask", "Write the code for: {args}. Just the code with a one-line note, no essay.", "req"),
    C("cmd", "Build", "Suggest a shell command (doesn't run it)", "ask", "What single shell command does this on my Arch/KDE laptop: {args}? Show the command and a one-line explanation; do not run it.", "req"),
    C("regex", "Build", "Write a regex", "ask", "Write a regex for: {args}. Give it, then 2 example matches.", "req"),
    C("sql", "Build", "Write SQL", "ask", "Write the SQL for: {args}. Postgres unless I say otherwise.", "req"),
    C("fix", "Build", "Diagnose an error", "ask", "Diagnose this error and give the most likely fix first: {args}", "req"),
    C("review", "Build", "Review a PR or snippet", "ask", "Review this for bugs, security and simplicity, most important first: {args}", "req"),
    # --- Write
    C("write", "Write", "Write something", "ask", "Write this, in my voice, tight and clear: {args}", "req"),
    C("rewrite", "Write", "Rewrite text better", "ask", "Rewrite this to be clearer and sharper, same meaning: {args}", "req"),
    C("proofread", "Write", "Fix grammar and typos", "ask", "Proofread this and return only the corrected text, then a one-line list of what changed: {args}", "req"),
    C("email", "Write", "Draft an email", "ask", "Draft an email (subject and body, concise, professional): {args}", "req"),
    C("reply", "Write", "Draft a reply", "ask", "Draft a reply to this, in my voice: {args}", "req"),
    C("post", "Write", "Draft a social post", "ask", "Draft a post (LinkedIn style, human, no cringe) about: {args}", "req"),
    # --- Think
    C("idea", "Think", "Brainstorm ideas", "ask", "Give me 7 ideas for: {args}. Mix safe and wild; one line each, best first.", "req"),
    C("startup", "Think", "Critique a startup idea", "ask", "Critique this startup idea like a tough, fair investor: who pays, why now, what kills it, and the cheapest test: {args}", "req"),
    C("pitch", "Think", "Turn it into a pitch", "ask", "Turn this into a 30-second pitch: {args}", "req"),
    C("decide", "Think", "Help me decide", "ask", "Help me decide: {args}. Give your pick and the reason first, then the strongest case against it.", "req"),
    C("plan", "Think", "Make a plan", "ask", "Make a practical plan to: {args}. Steps with rough time, first step doable today.", "req"),
    C("prioritize", "Think", "Rank my list", "ask", "Prioritize this list by impact and effort, and say what to drop: {args}", "req"),
    C("pros", "Think", "Pros and cons", "ask", "Pros and cons of: {args}. Then your verdict in one line.", "req"),
    C("debate", "Think", "Argue the other side", "ask", "Take the opposite side of this and argue it as hard as you honestly can, then say which side you actually believe: {args}", "req"),
    C("premortem", "Think", "How could this fail?", "ask", "Run a premortem: it's a year from now and this failed. Why? Top 5 causes and how to prevent each: {args}", "req"),
    # --- Learn
    C("learn", "Learn", "A mini-lesson", "ask", "Teach me {args} in 5 minutes: the core idea, one example, one common mistake, one thing to try.", "req"),
    C("quiz", "Learn", "Quiz me", "ask", "Quiz me on {args}: ask one question at a time and wait for my answer.", "req"),
    C("course", "Learn", "Find free courses with certificates", "ask", "Find 4 good courses on {args} where the course and the certificate are both free. Name, provider, what you get.", "req"),
    C("book", "Learn", "Book picks", "ask", "Recommend 3 books on {args}, one line each on why. Include one surprising pick.", "req"),
    C("vocab", "Learn", "Word help (Arabic and English)", "ask", "Explain this word or phrase in English and Arabic with an example in each: {args}", "req"),
    # --- Fun
    C("joke", "Fun", "A joke", "ask", "Tell me one good joke, your style. Fresh, not a dad pun."),
    C("fact", "Fun", "A surprising fact", "ask", "Tell me one genuinely surprising fact, with where it comes from."),
    C("quote", "Fun", "A good quote", "ask", "Give me one quote worth keeping, with the author, and why it fits today."),
    C("roast", "Fun", "A light roast", "ask", "Roast this lightly and affectionately, two lines max: {args}", "req"),
    C("riddle", "Fun", "A riddle", "ask", "Give me a riddle. Don't give the answer until I ask."),
    C("trivia", "Fun", "A trivia question", "ask", "Ask me one trivia question and wait for my answer."),
    C("story", "Fun", "A tiny story", "ask", "Tell me a 100-word story. Surprise me. || Tell me a 100-word story about: {args}.", "opt"),
    C("haiku", "Fun", "A haiku", "ask", "Write a haiku about: {args}", "req"),
    C("coin", "Fun", "Flip a coin", "local", "h_coin"),
    C("dice", "Fun", "Roll dice: /dice 2d6", "local", "h_dice", "opt"),
    C("pick", "Fun", "Pick one: /pick a, b, c", "local", "h_pick", "req"),
    C("random", "Fun", "Random number: /random 1 100", "local", "h_random", "opt"),
    C("eightball", "Fun", "Ask the magic 8-ball", "local", "h_eightball", aliases=("8ball",)),
    # --- Meta
    C("ping", "Meta", "Are you there?", "local", "h_ping"),
    C("about", "Meta", "About me", "local", "h_about"),
    C("help", "Meta", "The short guide", "local", "h_help", aliases=("start",)),
    C("commands", "Meta", "Every command", "local", "h_commands", aliases=("cmds",)),
]

_ALIASES = {}
for _c in CMDS:
    _ALIASES[_c.name] = _c
    for _a in _c.aliases:
        _ALIASES[_a] = _c

# handlers built from factories
h_battery = _only("battery")
h_temp = _only("temp")
h_mem = _only("memory")
h_disk = _only("disk")
h_load = _only("load")
h_runwatch = _watch("run")
h_pausewatch = _watch("pause")
h_resumewatch = _watch("resume")


if host.WINDOWS:
    from martin.host import commands as _windows
    globals().update({k: v for k, v in vars(_windows).items() if k.startswith(("h_", "do_"))})


def lookup(name: str) -> Cmd | None:
    return _ALIASES.get(name.lower().lstrip("/").split("@")[0])


def handler(name: str):
    return globals().get(name)


def menu() -> list[tuple[str, str]]:
    """What Telegram shows in its command menu (limit 100): the first 100 in the table."""
    order = {cat: i for i, cat in enumerate(_ORDER)}
    ranked = sorted(CMDS, key=lambda c: order.get(c.cat, 99))          # Focus first, then MARTIN, Time, Machine...
    return [(c.name, c.help[:120]) for c in ranked][:100]


def render_ask(cmd: Cmd, args: str) -> str:
    """Templates may have two forms, "without args || with args"."""
    spec = cmd.spec
    if " || " in spec:
        without, with_ = spec.split(" || ", 1)
        spec = with_ if args.strip() else without
    text = spec.replace("{args}", args.strip())
    return re.sub(r"\s+([.?!,])", r"\1", re.sub(r"\s{2,}", " ", text)).strip()


_ORDER = ["Focus", "MARTIN", "Time", "Machine", "Music", "Work", "Know", "Build", "Write", "Think", "Learn", "Fun", "Meta"]


def all_text() -> str:
    out = []
    for cat in _ORDER:
        rows = [c for c in CMDS if c.cat == cat]
        out.append(f"{cat}\n" + "\n".join(f"/{c.name}{' <...>' if c.args == 'req' else ''}: {c.help}" for c in rows))
    return "\n\n".join(out)


def help_text() -> str:
    return ("I'm your swiss army knife. Talk to me normally (text or voice notes), or use a shortcut:\n\n"
            "/sys  how the laptop is doing\n/shot  see the screen\n/jobs  what I'm working on\n/watches  what I'm watching\n"
            "/remind in 20m tea  reminders\n/todo, /todos, /note  your lists\n/news, /weather, /fx  quick facts\n"
            "/do <task>  run something in the background\n/quiet 90  hush for 90 minutes\n\n"
            "/commands lists all " + str(len(CMDS)) + " of them. Send me a photo or a file and I'll look at it.")
