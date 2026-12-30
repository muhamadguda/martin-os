"""martin - talk to the MARTIN daemon.
  martin recall "query" | --index [memory|files|all] | --stats
  martin find "query"     local semantic file search
  martin voice list|preview|set <name>   pick a voice (alan, ryan, cori, lessac, …)
  martin name <Name>       rename the assistant (wake words follow the name)
  martin persona list|new|use|edit       separate personas with their own voice
  martin restart [--all] [--now]   restart once MARTIN is idle (never mid-answer)
  martin usage [today|week|month] [--show]   local usage; --show writes dashboard JSON
  martin transcript [-f]   the brain's step-by-step work (-f = follow live)
  martin undo [--list]     put back the files MARTIN changed in his last turn
  martin day [refresh]     your day (calendar, emails that need you, files) from your connectors
  martin open <file|url>   open in your session (safe from any sandbox)
  martin launch <app> [args]   start an app in your session
  martin remind <ISO time> <text>   MARTIN speaks up at that time
  martin history [today|yesterday|week|YYYY-MM-DD|search <words>]   conversations by day, in the panel
  martin tasks [list|add <text>|done <n>]   your to-do list, in sync with Google Tasks (Gemini on your phone)
  martin calendar [today|tomorrow|week]   your calendar, read-only, same for both brains
  martin connect calendar|spaceship|status   set up connectors for both brains
  martin helper "<task>"   run a task in a short session with every connector (the main brain stays lean)
  martin model|effort [value] [claude|codex]   pick the model or thinking effort for the active brain; `martin models` lists them
  martin context [compact|new] [claude|codex]   how full each brain is; compact or restart it (auto policy too)
  martin doctor [--deep]     self-check: services, links, config, watches, connectors
  martin skills list|sync    skills shared by Claude, Codex and agents (~/Martin/skills)
  martin hook notify|ask|token|url   webhook so scripts and CI can reach MARTIN
  martin channel token|start|stop|pending|approve CODE|status|test   chat with MARTIN on Telegram
  martin decision stats [days]               what the local decision model (Laya) handled and saved
  martin router train | test "text" | stats   the local classifier that skips the quick lane
  martin job start "<title>" "<instructions>" | list | cancel [what] | log <id>   background jobs
  martin watch add "<title>" "<what to check, and when to tell me>" [--every 1h|--daily 09:00|--at <ISO>] [--for 3d]
               list | rm <what> | pause|resume <what> | run <what>   standing checks MARTIN does on his own
  martin heartbeat [status|tick|think]   his self-invocation: senses, watches, check-ins
  martin quiet [minutes] | engaged [minutes] | auto   when he may speak up and keep listening
  martin martifact show <file.json|-> | open <id> | last | close | pin | list
  martin calibrate [--replay]   tune MARTIN's ears to your room, voice and claps
  martin remote start|stop|status|pair|devices|revoke   paired phone companion
  martin listen            start listening (again = done talking)
  martin ask "text"        ask by text; spoken reply (add --quiet for notification only)
  martin chat              a typed conversation here in the terminal (Ctrl+C stops an answer, or leaves)
  martin brain claude|codex   switch MARTIN's brain (same memory and tools)
  martin say "text"        speak text in MARTIN's voice (no AI)
  martin cancel            stop listening/thinking/speaking
  martin wake on|off       wake word "Martin"
  martin claps on|off      three claps wake MARTIN
  martin immersive on|off  fullscreen orb while MARTIN is active
  martin status            print current state as JSON
  martin unlock setup|status|off|on|check   voice unlock: a passphrase or your own
                           questions unlock the screen by voice (password still works)
"""
import asyncio, json, os, re, sys, time
from pathlib import Path
import websockets

REQUESTS = Path.home() / "Martin" / ".requests"


def queue(msg):
    """Sandboxed brains can't reach the socket (or the display); MARTIN picks this up."""
    REQUESTS.mkdir(parents=True, exist_ok=True)
    p = REQUESTS / f"{time.time_ns()}.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(msg)); tmp.rename(p)


async def answer(ws, text, show):
    """Ask in writing and pass the answer to `show` as it grows; the whole of it comes back.
    Permission questions open as MARTIN's own window."""
    await ws.send(json.dumps({"cmd": "ask", "text": text, "speak": False, "seen": True}))
    mine, doing = False, ""
    async for raw in ws:
        m = json.loads(raw)
        kind, state = m.get("type"), m.get("state")
        if kind == "state" and state == "thinking" and (m.get("heard") or "").strip() == text:
            mine = True                                  # what was still going on before is over
        if not mine:
            continue
        if kind == "activity" and m.get("activity") and m["activity"] != doing:
            doing = m["activity"]
            show("doing", doing)
        elif kind == "reply":
            show("reply", m.get("reply") or "")
        elif kind == "state" and state == "idle":
            show("done", m.get("reply") or "")
            return m.get("reply") or ""
    raise OSError("MARTIN went away")


async def chat():
    said = ""

    def show(kind, text):
        nonlocal said
        if kind == "doing":
            if not said:
                print(f"\r\x1b[2K\x1b[2m{text}…\x1b[0m", end="", flush=True)
            return
        if text.startswith(said):
            print(("" if said else "\r\x1b[2K") + text[len(said):], end="", flush=True)
        else:                                            # the finished text can differ from what streamed
            print("\n" + text, end="", flush=True)
        said = text
        if kind == "done":
            print("" if text else "\r\x1b[2K(stopped)")

    if sys.platform == "win32":
        os.system("")                                    # turns on colours in the old console
    try:
        async with websockets.connect("ws://127.0.0.1:47800", open_timeout=2, max_size=None) as ws:
            name = json.loads(await ws.recv()).get("name") or "MARTIN"
            print(f"Write to {name}. An empty line leaves, Ctrl+C stops an answer.")
            while True:
                try:
                    text = (await asyncio.to_thread(input, "\n> ")).strip()
                except (EOFError, KeyboardInterrupt, asyncio.CancelledError):
                    return 0
                if not text:
                    return 0
                said = ""
                turn = asyncio.ensure_future(answer(ws, text, show))
                try:
                    await asyncio.shield(turn)
                except asyncio.CancelledError:           # Ctrl+C: stop the answer, keep the conversation
                    asyncio.current_task().uncancel()
                    await ws.send(json.dumps({"cmd": "cancel"}))
                    await asyncio.wait([turn], timeout=5)
                    turn.cancel()
    except (OSError, websockets.exceptions.WebSocketException):
        print("MARTIN is not running (" + ("martin restart" if sys.platform == "win32" else "systemctl --user start martin") + ")", file=sys.stderr)
        return 1


async def deliver(msg):
    try:
        async with websockets.connect("ws://127.0.0.1:47800", open_timeout=1.5) as ws:
            await ws.recv(); await ws.send(json.dumps(msg))
    except Exception:
        queue(msg)

BROWSERS = re.compile(r"chrome|msedge|firefox|brave|opera|vivaldi", re.I)


async def start(msg) -> int:
    """`open` and `launch`: have the daemon do it, then say what came of it: the window that opened, or the error."""
    seen = lambda: []
    if sys.platform == "win32":
        from martin.uia import windows as seen
    before = seen()
    try:
        async with websockets.connect("ws://127.0.0.1:47800", open_timeout=3) as ws:
            await ws.recv(); await ws.send(json.dumps(dict(msg, answer=True)))
            async with asyncio.timeout(20):
                while (reply := json.loads(await ws.recv())).get("type") != "done":
                    pass
    except TimeoutError:
        print("no answer from MARTIN, so it may not have opened", file=sys.stderr); return 1
    except (OSError, websockets.WebSocketException):
        queue(msg)
        print("MARTIN isn't reachable from here; it will open this when it sees the request"); return 0
    if reply["error"]:
        print(reply["error"], file=sys.stderr); return 1
    if sys.platform != "win32":
        return 0
    old = {w["w"] for w in before}
    for _ in range(20):
        await asyncio.sleep(0.25)
        now = seen()
        # A new window, or one that was open already and came to the front, or the browser there showing another page.
        w = next((w for w in now if w["w"] not in old), None) or \
            (now[0] if now and before and (now[0]["w"] != before[0]["w"] or msg["cmd"] == "open" and
                                           now[0]["title"] != before[0]["title"] and BROWSERS.search(now[0]["exe"])) else None)
        if w:
            print(f'opened: {w["w"]} "{w["title"]}"'); return 0
    print("started, but no new window after 5 seconds"); return 0


def restart():
    if sys.platform == "win32":
        from martin.host import supervise
        supervise.restart(); return
    import subprocess
    subprocess.run(["systemctl", "--user", "restart", "martin"])


def name_check(name: str) -> tuple[bool, str]:
    """Say "Hey <name>" in the current voice and see if the offline recognizer hears it."""
    import numpy as np
    from vosk import Model, KaldiRecognizer, SetLogLevel
    from martin.daemon import Voice, load_config, DATA
    SetLogLevel(-1)
    cfg = load_config()
    v = Voice(cfg, lambda l: None)
    model = Model(str(DATA / "models/vosk-model-small-en-us-0.15"))
    heard_all = []
    ok = 0
    for phrase in (f"Hey {name}.", f"{name}.", f"Okay {name}, what time is it?"):
        pcm = np.concatenate([c.audio_int16_array for c in v.voice.synthesize(phrase, v.syn)])
        x = np.interp(np.linspace(0, len(pcm), int(len(pcm) * 16000 / v.rate), endpoint=False),
                      np.arange(len(pcm)), pcm).astype(np.int16)
        r = KaldiRecognizer(model, 16000)
        r.AcceptWaveform(x.tobytes())
        t = json.loads(r.FinalResult()).get("text", "")
        heard_all.append(t)
        ok += name.lower() in t.split()
    return ok >= 2, " | ".join(heard_all)


def persona_cmd(rest):
    from martin import persona as P
    from martin.daemon import load_config, save_setting
    cfg = load_config()
    sub = rest[0] if rest else "list"
    if sub == "list":
        cur = cfg.get("persona", "martin")
        for p in P.all_personas():
            print(f" {'*' if P.slug(p['name']) == P.slug(cur) else ' '} {p['name']:<14} voice {p.get('voice', '?')}")
        return 0
    if sub in ("use", "new") and len(rest) >= 2:
        name = rest[1]
        voice = rest[rest.index("--voice") + 1] if "--voice" in rest else None
        if sub == "new":
            from martin.voices import resolve
            vid = resolve(voice) if voice else cfg["voice"]
            if voice and not vid:
                print(f"Unknown voice '{voice}'. See: martin voice list"); return 2
            ok, heard = name_check(name)
            if not ok:
                print(f"Warning: the offline wake-word recognizer doesn't reliably hear \"{name}\" (heard: {heard}).")
                print("Pick a common English name/word, or wake it with claps, Meta+M or a click.")
            P.write(name, vid)
        p = P.find(name)
        if not p:
            print(f"No persona '{name}'. Create it: martin persona new {name}"); return 2
        save_setting("persona", P.slug(p["name"]))
        if p.get("voice"):
            save_setting("voice", p["voice"])
        print(f"{p['name']} is now active. Restarting…")
        restart(); return 0
    if sub == "edit":
        import os, subprocess
        p = P.find(rest[1]) if len(rest) > 1 else P.find(cfg.get("persona", "martin"))
        subprocess.run([os.environ.get("EDITOR", "notepad" if sys.platform == "win32" else "nano"), str(p["path"])])
        restart(); return 0
    print(__doc__.strip()); return 2


def rename_cmd(rest):
    from martin import persona as P
    from martin.daemon import load_config, save_setting
    if not rest:
        print("Usage: martin name <Name>"); return 2
    new = rest[0].strip().title()
    cfg = load_config()
    cur = P.find(cfg.get("persona", "martin")) or P.parse(P.ensure_default())
    ok, heard = name_check(new)
    if not ok:
        print(f"Warning: the offline recognizer doesn't reliably hear \"{new}\" (heard: {heard}).")
        print("Wake word may not work; claps, Meta+M and clicking still will.")
    old_path = cur["path"]
    P.write(new, cur.get("voice", cfg["voice"]), cur["personality"])
    if P.slug(new) != old_path.stem:
        old_path.unlink(missing_ok=True)
    save_setting("persona", P.slug(new))
    print(f"You'll now call me {new}. Restarting…")
    restart(); return 0


async def voice_cmd(rest, send):
    from martin import voices as V
    from martin.daemon import load_config
    sub = rest[0] if rest else "list"
    if sub == "list":
        print(V.listing(load_config()["voice"]))
        print("\n  * current   ✓ downloaded     martin voice preview <name> / martin voice set <name>")
        return 0
    if sub in ("preview", "set") and len(rest) >= 2:
        vid = V.resolve(" ".join(rest[1:]))
        if not vid:
            print("Unknown voice. See: martin voice list"); return 2
        if not V.is_downloaded(vid):
            V.download(vid)
        await send({"cmd": "voice", "id": vid, "preview": sub == "preview"})
        print(("Previewing " if sub == "preview" else "Voice set to ") + V.CATALOGUE[vid][0])
        return 0
    print(V.__doc__.strip()); return 2


async def job_rpc(msg):
    """Decision commands require an acknowledgement; never silently queue approvals."""
    async with websockets.connect("ws://127.0.0.1:47800", open_timeout=2) as ws:
        await asyncio.wait_for(ws.recv(), 3)
        await ws.send(json.dumps(dict(msg, cmd="job")))
        async with asyncio.timeout(8):
            while True:
                result = json.loads(await ws.recv())
                if result.get("type") == "job_result":
                    return result


def _inside(path: str, folder: str, cwd: str | None) -> bool:
    """Is this file in that folder, however the path is spelled?"""
    return bool(path) and Path(cwd or ".", path).resolve().is_relative_to(Path(folder).resolve())


def mark_outside(tool: str):
    """An MCP tool that brings outside text into this turn (taint.py)."""
    from martin import host, taint
    m = re.match(r"mcp__claude_ai_(\w+?)__", tool)
    if m and re.search(r"gmail|mail|outlook|calendar|drive|slack|notion|docs", m.group(1), re.I):
        taint.mark("your " + m.group(1).replace("_", " "))
    elif not m and (m := re.match(r"mcp__(.+?)__", tool)) and m.group(1) not in host.MCP_LOCAL:
        taint.mark(m.group(1).replace("_", " "))


async def gate_hook():
    """Claude Code PreToolUse hook: risky tool calls need the user's yes via MARTIN."""
    from martin.gate import classify_tool, describe
    try:
        ev = json.loads(sys.stdin.read())
        ev["tool_name"]
    except (ValueError, KeyError, TypeError):
        print("MARTIN's gate couldn't read this tool call, so it's blocked.", file=sys.stderr)
        return 2                                   # Claude Code blocks on 2 and lets everything else through
    tool, inp = ev.get("tool_name", ""), ev.get("tool_input") or {}
    from martin import guardrails, record

    def verdict(ok: bool, reason: str = "", by: str = "") -> int:
        if tool not in ("Read", "Glob", "Grep"):
            record.add(tool, inp, ok, by)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow" if ok else "deny",
                                                 "permissionDecisionReason": reason}}))
        return 0
    try:
        limit = guardrails.check(tool, inp, ev.get("cwd") or os.getcwd())
    except Exception as e:
        limit = "deny", f"MARTIN's limits couldn't be checked ({type(e).__name__}), so this is blocked."
    if limit and (limit[0] == "deny" or "--readonly" in sys.argv or os.environ.get("MARTIN_CHECK")):
        return verdict(False, limit[1] if limit[0] == "deny" else "Nobody is there to ask, and the user wants to be asked about this.", "a limit")
    if "--readonly" in sys.argv:
        # Background jobs (briefing.py): only reading verbs, and nobody to ask.
        words = set(re.split(r"[_\-]+|(?<=[a-z])(?=[A-Z])", tool.rsplit("__", 1)[-1].lower()))
        ok = bool(words & {"get", "list", "search", "read", "fetch", "query", "find", "lookup", "describe"}) \
            and not words & {"send", "reply", "forward", "draft", "create", "update", "delete", "remove", "trash",
                             "label", "unlabel", "mark", "archive", "move", "modify", "add", "set", "accept",
                             "decline", "respond", "upload", "copy", "rename", "share", "post", "write", "edit"} \
            and not classify_tool(tool, inp) or tool in ("Glob", "Grep")
        return verdict(ok, "" if ok else "Read-only job: this tool can change things, so it's blocked.")
    if os.environ.get("MARTIN_CHECK"):
        # A silent heartbeat check (heartbeat.py): read-only, and nobody to ask. Anything risky is
        # refused outright; it may only write scratch files inside its own folder.
        path = str(inp.get("file_path") or inp.get("notebook_path") or "")
        bad = classify_tool(tool, inp) or (tool in ("Write", "Edit", "MultiEdit", "NotebookEdit")
                                           and not _inside(path, os.environ["MARTIN_CHECK"], ev.get("cwd")))
        return verdict(not bad, "A silent check is read-only: this would change something, so it's blocked." if bad else "")
    if os.environ.get("MARTIN_JOB"):
        try:
            result = await job_rpc(dict(action="gate",ref=os.environ["MARTIN_JOB"],tool=tool,input=inp,cwd=ev.get("cwd") or os.getcwd(),**({"limit":limit[1]} if limit else {})))
            ok,reason=bool(result.get("ok")),result.get("reason","Denied.")
            if ok:
                from martin import checkpoints as C
                paths=C.paths_for_tool(tool,inp)
                cwd=Path(ev.get("cwd") or os.getcwd())
                paths=[str(Path(path).expanduser() if Path(path).expanduser().is_absolute() else cwd/Path(path).expanduser()) for path in paths]
                if paths:
                    try:C.save(paths,tool,turn="job-"+os.environ["MARTIN_JOB"])
                    except (OSError,ValueError):ok,reason=False,"The file checkpoint could not be saved; this action is blocked."
            if ok:mark_outside(tool)
        except Exception:ok,reason=False,"MARTIN's job gate is unreachable; this action is blocked."
        return verdict(ok, reason, "you" if ok and "approved" in reason else "")
    desc = classify_tool(tool, inp) or (limit[1] if limit else None)
    if not desc:
        mark_outside(tool)
        if tool not in ("Read", "Glob", "Grep"):
            record.add(tool, inp, True)
        return 0                                   # not risky: normal flow
    full = describe(str(inp.get("command", tool)), desc)
    ok, reason = False, "Declined: no answer from the user."
    try:
        async with websockets.connect("ws://127.0.0.1:47800", open_timeout=2) as ws:
            await ws.recv()
            await ws.send(json.dumps({"cmd": "confirm", "id": time.time_ns(), "desc": full}))
            while True:
                m = json.loads(await asyncio.wait_for(ws.recv(), 70))
                if m.get("type") == "confirm_result":
                    ok = bool(m.get("ok")); break
        reason = "The user approved this by voice." if ok else "The user declined (or didn't answer). Don't retry; ask what they'd like instead."
    except Exception:
        reason = "Declined: MARTIN's confirmation gate is unreachable, so risky actions are blocked."
    return verdict(ok, reason, "you" if "user" in reason else "")


def checkpoint_hook():
    """Claude Code PreToolUse hook: save what a tool is about to change (checkpoints.py).
    Never blocks and never decides: it only prints nothing and exits 0."""
    try:
        from martin import checkpoints as C
        ev = json.loads(sys.stdin.read() or "{}")
        paths = C.paths_for_tool(ev.get("tool_name", ""), ev.get("tool_input") or {})
        if paths:
            cwd=Path(ev.get("cwd") or os.getcwd())
            paths=[str(Path(path).expanduser() if Path(path).expanduser().is_absolute() else cwd/Path(path).expanduser()) for path in paths]
            C.save(paths, ev.get("tool_name", ""),turn="job-"+os.environ["MARTIN_JOB"] if os.environ.get("MARTIN_JOB") else None)
        if ev.get("tool_name") in ("Write", "Edit", "MultiEdit", "NotebookEdit") and not os.environ.get("MARTIN_JOB"):
            from martin import guardrails, record
            if not any(r["scope"] in ("folder", "tool") for r in guardrails.rules()):    # else the gate saw it, and wrote it down
                record.add(ev["tool_name"], ev.get("tool_input") or {}, True)
    except Exception as e:                       # a broken checkpoint must never stop the work
        print(f"checkpoint: {e!r}", file=sys.stderr)
    return 0


def undo_cmd(rest):
    """martin undo [--list | TURN]   put back what MARTIN changed in his last turn"""
    import datetime as dt
    from martin import checkpoints as C
    if rest[:1] == ["--list"]:
        for d in C.turns()[-12:]:
            es = C.entries(d)
            state = "undone" if (d / "UNDONE").exists() else "      "
            when = dt.datetime.fromtimestamp(d.stat().st_mtime).strftime("%d %b %H:%M")
            print(f"{when}  {state}  {d.name}  {len(es)} file(s): " + ", ".join(Path(e['path']).name for e in es[:4]))
        return 0
    r = C.undo(rest[0] if rest else None)
    print(C.describe(r))
    for p in r.get("skipped", []):
        print("  not restored:", p)
    return 0 if r.get("ok") else 1


def day_cmd(rest):
    """martin day [refresh]   your day from the mail/calendar/files connectors"""
    from datetime import datetime
    from martin import briefing as B
    if rest[:1] == ["refresh"]:
        print("Fetching (read-only)…", flush=True)
        B.connected_servers(refresh=True)
        d = B.fetch()
        if d.get("error") == "no-connectors":
            print("No mail/calendar connectors are connected. Add Gmail, Google Calendar and Google Drive\n"
                  "at claude.ai → Settings → Connectors, then run `martin day refresh` again.")
            return 1
        if d.get("error"):
            print("Failed:", d["error"]); return 1
    servers = B.connected_servers()
    print("Connected:", ", ".join(s.removeprefix("claude.ai ") for s in servers) or
          "nothing yet (claude.ai → Settings → Connectors: Gmail, Google Calendar, Google Drive)")
    d = B.load()
    if not d:
        print("No briefing fetched today."); return 0
    print(f"Fetched {datetime.fromtimestamp(d['fetched']):%H:%M} in {d.get('secs')} s from {', '.join(d.get('sources') or []) or '—'}")
    print("\n" + (d.get("summary") or ""))
    for e in d.get("events") or []:
        t = B.event_time(e)
        print(f"  {datetime.fromtimestamp(t):%H:%M}" if t else "  all day", "·", e.get("title", ""),
              f"({e['where']})" if e.get("where") else "")
    for m in d.get("emails") or []:
        print(f"  ✉ {m.get('from', '')}: {m.get('subject', '')} — {m.get('why', '')}")
    for f in d.get("files") or []:
        print(f"  ▤ {f.get('name', '')} ({f.get('what', '')} by {f.get('by', '')})")
    return 0


def transcript_cmd(rest):
    """martin transcript [-f] [-n N]   what the brain did and thought, step by step"""
    import datetime as dt
    d = Path.home() / "Martin/logs/transcripts"
    f = d / f"{dt.date.today():%Y-%m-%d}.jsonl"
    n = int(rest[rest.index("-n") + 1]) if "-n" in rest else 40
    icons = {"tool": "\033[36m▸\033[0m", "result": "\033[2m  ↳\033[0m", "reasoning": "\033[35m◆\033[0m", "note": "\033[33m●\033[0m"}
    def show(line):
        try:
            e = json.loads(line)
        except ValueError:
            return
        txt = e["text"] if e["kind"] != "result" else e["text"][:300]
        print(f"\033[2m{e['ts'][11:19]} {e['brain'][:6]:<6}\033[0m {icons.get(e['kind'], '·')} {txt}", flush=True)
    if f.exists():
        for line in f.read_text().splitlines()[-n:]:
            show(line)
    if "-f" in rest:
        try:
            while not f.exists():
                time.sleep(0.5)
            with open(f) as stream:
                stream.seek(0, 2)
                while True:
                    line = stream.readline()
                    show(line) if line else time.sleep(0.2)
        except KeyboardInterrupt:
            pass
    return 0


async def artifact_cmd(rest):
    """martin martifact show <file.json|->   put a finished Martifact on screen
       martin martifact new "Title" [--subtitle S] [--status S]   a live one, prints its id
       martin martifact add <id> '<block json>'|file|-          append a block, or replace the one with the same "key"
       martin martifact point <id> <key> <label> <value>...     a chart grows by a point, one value per series
       martin martifact status <id> "Reading jumia.com.eg…"     update the live status line
       martin martifact done <id>                              finished (the status goes)
       martin martifact open <id> | last | close | pin | list"""
    from martin import artifacts as A
    import sys as _sys
    sub = rest[0] if rest else "list"
    if sub == "list":
        for a in A.listing():
            print(f"  {a['created']}  {a['title']}   ({a['id']})")
        return 0
    if sub == "show" and len(rest) >= 2:
        raw = _sys.stdin.read() if rest[1] == "-" else Path(rest[1]).read_text(encoding="utf-8-sig")
        art = A.prepare(json.loads(raw))
        msg = {"cmd": "artifact", "id": art["id"]}
    elif sub == "open" and len(rest) >= 2:
        msg = {"cmd": "artifact", "id": rest[1]}
    elif sub == "last":
        a = A.latest()
        if not a:
            print("No Martifacts yet"); return 1
        msg = {"cmd": "artifact", "id": a["id"]}
    elif sub == "new" and len(rest) >= 2:
        # Live artifact: on screen at once, then filled with `add`. Prints its id.
        opt = lambda k: rest[rest.index(k) + 1] if k in rest else ""
        art = A.new(rest[1], opt("--subtitle"), opt("--status"))
        await deliver({"cmd": "artifact", "id": art["id"]})
        print(art["id"]); return 0
    elif sub == "add" and len(rest) >= 3:
        raw = _sys.stdin.read() if rest[2] == "-" else rest[2]
        if raw.strip().startswith("{") is False and Path(raw).exists():
            raw = Path(raw).read_text(encoding="utf-8-sig")
        art = A.add_block(rest[1], json.loads(raw))
        await deliver({"cmd": "artifact", "id": art["id"]}); return 0
    elif sub == "point" and len(rest) >= 5:
        A.add_point(rest[1], rest[2], rest[3], rest[4:])
        await deliver({"cmd": "artifact", "id": rest[1]}); return 0
    elif sub == "status" and len(rest) >= 3:
        A.update(rest[1], status=" ".join(rest[2:]))
        await deliver({"cmd": "artifact", "id": rest[1]}); return 0
    elif sub == "done" and len(rest) >= 2:
        A.update(rest[1], live=False, status="")
        await deliver({"cmd": "artifact", "id": rest[1]}); return 0
    elif sub == "close":
        msg = {"cmd": "artifact_close"}
    elif sub == "pin":
        msg = {"cmd": "pin"}
    else:
        print(artifact_cmd.__doc__); return 2
    await deliver(msg)
    if msg["cmd"] == "artifact":
        print(msg["id"])
    return 0


def recall_cmd(rest, kind="memory"):
    import argparse
    from martin import recall
    parser = argparse.ArgumentParser(prog="martin recall" if kind == "memory" else "martin find")
    parser.add_argument("query", nargs="*")
    parser.add_argument("--index", nargs="?", const="all", choices=["memory", "files", "all"])
    parser.add_argument("--stats", action="store_true")
    parser.add_argument("--budget", type=float)
    parser.add_argument("--since")
    parser.add_argument("-k", type=int, default=8)
    args = parser.parse_args(rest)
    try:
        if args.index:
            print(json.dumps(recall.index(args.index, args.budget), indent=2))
        elif args.stats:
            print(json.dumps(recall.stats(), indent=2))
        elif args.query:
            hits = recall.search(" ".join(args.query), kind=kind, k=args.k, since=args.since)
            for hit in hits:
                print(f"{hit['score']:.4f}  [{hit['match']}]  {hit['path']}  {hit['when']}")
                print(f"  {hit['preview']}")
            if not hits:
                print("No indexed matches. Run martin recall --index first.")
        else:
            parser.print_help()
            return 2
    except (OSError, ValueError) as exc:
        print(f"Recall: {exc}", file=sys.stderr)
        return 1
    return 0


async def job_cmd(rest):
    """martin job start "<title>" "<instructions>" | list | cancel <ref> | log <id>
    martin job tell <id|"title words"> "<text>" [<question-id>]
    martin job ask "<question>" (inside a job)
    martin job approve|deny <id|"title words"> [<approval-id>]
    martin job show <id|"title words"> | waiting
    """
    from martin import jobs as J
    act = rest[0] if rest else "list"
    if act in ("tell", "ask", "approve", "deny", "show", "waiting"):
        inside = os.environ.get("MARTIN_JOB")
        if inside and act != "ask":
            print("A job cannot answer or approve its own decisions, steer another job, or open the stage."); return 1
        if act == "ask" and (not inside or len(rest) < 2):
            print("job ask requires MARTIN_JOB and a question."); return 2
        if act in ("tell", "approve", "deny", "show") and len(rest) < (3 if act == "tell" else 2):
            print(job_cmd.__doc__); return 2
        req = dict(action=act, ref=inside if act == "ask" else rest[1] if len(rest) > 1 else "")
        if act in ("tell", "ask"):
            req["text"] = rest[2] if act == "tell" else " ".join(rest[1:])
        idx = 3 if act == "tell" else 2
        if act in ("tell", "approve", "deny") and len(rest) > idx:
            req["item"] = rest[idx]
        try:
            result = await job_rpc(req)
        except Exception as e:
            print(f"Job command not delivered: {type(e).__name__}"); return 1
        print(result.get("text") or result.get("reason", ""))
        return 0 if result.get("ok") else 1
    if act == "start" and len(rest) >= 3:
        if os.environ.get("MARTIN_JOB"):
            print("Already inside a background job: do the work here instead."); return 1
        await deliver({"cmd": "job", "action": "start", "title": rest[1], "instructions": " ".join(rest[2:])})
        print(f"Started in the background: {rest[1]}"); return 0
    if act == "cancel":
        await deliver({"cmd": "job", "action": "cancel", "ref": " ".join(rest[1:])}); return 0
    if act == "log" and len(rest) > 1:
        f = J.ROOT / rest[1] / "trace.jsonl"
        print(f.read_text() if f.exists() else "No such job."); return 0
    if act == "list":
        found = sorted(J.ROOT.glob("*/job.json"))[-15:]
        for f in found:
            d = json.loads(f.read_text())
            print(f"{d['status']:<9} {d['id']}  {d.get('activity') or d.get('summary') or d.get('error') or ''}"[:160])
        if not found:
            print("No background jobs yet.")
        return 0
    print(job_cmd.__doc__); return 2


async def rpc(msg, kind, timeout=10):
    """One command to the daemon and its typed answer."""
    async with websockets.connect("ws://127.0.0.1:47800", open_timeout=2) as ws:
        await asyncio.wait_for(ws.recv(), 3)
        await ws.send(json.dumps(msg))
        async with asyncio.timeout(timeout):
            while True:
                r = json.loads(await ws.recv())
                if r.get("type") == kind:
                    return r


async def watch_cmd(rest):
    """martin watch add "<title>" "<instructions>" [--every 1h | --daily 09:00 | --at <ISO>] [--for 3d]
                        [--notify change|always] [--silent] [--connectors] [--hours 14:00-02:00] | list | rm|pause|resume|run <id or words>
    --daily takes "09:00" or a weekday: "mon 09:00", "mon,thu 17:30". --silent: a card and chat message, never spoken."""
    from martin.heartbeat import parse_every
    act = rest[0] if rest else "list"
    if act == "list":
        f = Path.home() / "Martin/memory/watches.json"
        try:
            ws = json.loads(f.read_text())
        except (OSError, ValueError):
            ws = []
        for w in ws:
            print(f"{w['id']}  {w['title']}  [{'paused' if not w['active'] else w.get('daily') or w.get('once_at') or str(round((w.get('every') or 0) / 60)) + ' min'}]  last: {w.get('last_said') or 'nothing yet'}")
        if not ws:
            print("No standing watches.")
        return 0
    if act == "add" and len(rest) >= 3:
        flags, pos, it = {}, [], iter(rest[1:])
        for a in it:
            if a in ("--silent", "--connectors"):
                flags[a[2:]] = "1"
            elif a in ("--every", "--daily", "--at", "--for", "--notify", "--hours"):
                flags[a[2:]] = next(it, "")
            else:
                pos.append(a)
        if len(pos) < 2:
            print(watch_cmd.__doc__); return 2
        msg = dict(cmd="watch", action="add", title=pos[0], instructions=" ".join(pos[1:]),
                   every=parse_every(flags.get("every", "")), daily=flags.get("daily", ""), at=flags.get("at", ""),
                   until=time.time() + parse_every(flags["for"]) if flags.get("for") else 0,
                   notify=flags.get("notify", "change"), silent=bool(flags.get("silent")), connectors=bool(flags.get("connectors")), hours=flags.get("hours", ""))
    elif act in ("rm", "pause", "resume", "run") and len(rest) >= 2:
        msg = dict(cmd="watch", action=act, ref=" ".join(rest[1:]))
    else:
        print(watch_cmd.__doc__); return 2
    try:
        r = await rpc(msg, "watch_result")
        print(r.get("text", "")); return 0 if r.get("ok") else 1
    except Exception:
        queue(msg)                                  # sandboxed brain: MARTIN picks it up
        print("Queued; MARTIN will set it up."); return 0


async def heartbeat_cmd(rest):
    act = rest[0] if rest else "status"
    try:
        r = await rpc(dict(cmd="heartbeat", action=act), "heartbeat")
    except Exception as e:
        print(f"MARTIN isn't answering ({type(e).__name__})"); return 1
    print(json.dumps({k: v for k, v in r.items() if k != "type"}, indent=1, default=str)); return 0


async def main(argv):
    from martin import abilities
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip() + "\n\nMore:\n" + abilities.help_text()); return 0
    cmd, rest = argv[0], argv[1:]
    if cmd in abilities.ALL:
        mod = abilities.module(cmd)
        return await asyncio.to_thread(getattr(mod, "cli_" + cmd.replace("-", "_"), mod.cli), rest)
    if cmd == "helper":
        task = " ".join(rest).strip()
        if not task:
            print('martin helper "<task>"   runs it in a short session that has every connector (Gmail, Drive, Vercel, Supabase...)'); return 2
        try:
            r = await rpc(dict(cmd="helper", task=task), "helper_result", timeout=200)
            print(r.get("text", "")); return 0 if r.get("ok") else 1
        except Exception as e:
            print("Can't reach MARTIN:", e); return 1
    if cmd in ("model", "effort", "models"):
        key = "effort" if cmd == "effort" else "model"
        which = rest[1] if len(rest) > 1 and rest[1] in ("claude", "codex") else None
        try:
            if cmd == "models" or not rest or rest[0] in ("claude", "codex"):
                r = await rpc(dict(cmd="brain_options", brain=(rest[0] if rest and rest[0] in ("claude", "codex") else None)), "brain_options", timeout=40)
                print(r.get("text", "")); return 0
            r = await rpc(dict(cmd="brain_set", key=key, value=rest[0], brain=which), "brain_options", timeout=60)
            print(r.get("message") or r.get("text", "")); return 0 if r.get("ok", True) else 1
        except Exception as e:
            print("Can't reach MARTIN:", e); return 1
    if cmd == "context":
        sub = rest[0] if rest else "show"
        which = rest[1] if len(rest) > 1 and rest[1] in ("claude", "codex") else None
        try:
            if sub in ("compact", "new"):
                r = await rpc(dict(cmd="compact" if sub == "compact" else "new_session", brain=which), "context_result", timeout=200)
                print(r.get("text", "")); return 0
            if sub == "auto" and len(rest) > 1 and rest[1] in ("on", "off"):
                await rpc(dict(cmd="set", key="context_auto", value=rest[1] == "on"), "state", timeout=10)
                print("Auto-compaction " + rest[1]); return 0
            r = await rpc(dict(cmd="context"), "context", timeout=10)
            print(r.get("text", "")); return 0
        except Exception as e:
            print("Can't reach MARTIN:", e); return 1
    if cmd == "hook":
        from martin import telegram_bridge
        return telegram_bridge.hook_cli(rest)
    if cmd == "history":
        from martin import history
        a = rest[0] if rest else "today"
        if a == "search" and len(rest) > 1:
            print(history.show(query=" ".join(rest[1:])))
        else:
            print(history.show(a))
        return 0
    if cmd == "tasks":
        from martin import gtasks, telegram_commands as TC
        sub = rest[0] if rest else "list"
        if sub == "add" and len(rest) > 1:
            print(TC.h_todo(" ".join(rest[1:])))
        elif sub == "done" and len(rest) > 1:
            print(TC.h_done(rest[1]))
        else:
            print(TC.h_tasks("") if gtasks.configured() else TC.h_todos(""))
        return 0
    if cmd == "calendar":
        from martin import connect
        print(connect.agenda(" ".join(rest) or "today")); return 0
    if cmd == "connect":
        from martin import connect
        return connect.connect(rest)
    if cmd == "doctor":
        from martin import doctor
        print(doctor.text(deep="--deep" in rest)); return 0
    if cmd == "skills":
        from martin import doctor
        print(doctor.skills(rest[0] if rest else "list")); return 0
    if cmd in ("channel", "telegram"):
        from martin import telegram_bridge
        return telegram_bridge.cli(rest)
    if cmd == "decision":
        from martin import decision
        print(json.dumps(decision.stats(int(rest[1]) if len(rest) > 1 else 7), indent=2)); return 0
    if cmd == "usage":
        from martin.usage import main as usage_cmd
        return usage_cmd(rest)
    if cmd in {"recall", "find"}:
        return recall_cmd(rest, "files" if cmd == "find" else "memory")
    if cmd == "remote":
        from martin.remote import cli
        return await asyncio.to_thread(cli, rest)
    if cmd == "persona":
        return persona_cmd(rest)
    if cmd == "name":
        return rename_cmd(rest)
    if cmd in ("martifact", "artifact"):
        try:
            return await artifact_cmd(rest)
        except (ValueError, OSError) as e:
            print(f"martin martifact: {e}", file=sys.stderr); return 1
    if cmd == "day":
        return day_cmd(rest)
    if cmd == "checkpoint-hook":
        return checkpoint_hook()
    if cmd == "undo":
        return undo_cmd(rest)
    if cmd == "gate-hook":
        return await gate_hook()
    if cmd == "restart":
        # Graceful: never cut MARTIN off mid-conversation (unless --now).
        import subprocess
        if "--now" not in rest:
            deadline = time.time() + 120
            while time.time() < deadline:
                try:
                    async with websockets.connect("ws://127.0.0.1:47800", open_timeout=1.5) as ws:
                        st = json.loads(await ws.recv())
                    if st.get("state") in ("idle", "offline") and not st.get("artifact"):
                        break
                except Exception:
                    break
                await asyncio.sleep(1.0)
        units = ["martin"] + (["martin-overlay"] if "--all" in rest else [])
        if sys.platform == "win32":
            from martin.host import supervise
            supervise.restart(); return 0
        subprocess.run(["systemctl", "--user", "restart", *units]); return 0
    if cmd == "transcript":
        return transcript_cmd(rest)
    if cmd == "open" and rest:
        # Files and links open in the user's session, never inside a brain's sandbox.
        t = rest[0]
        target = t if "://" in t else str(Path(t).expanduser().resolve())
        return await start({"cmd": "open", "target": target})
    if cmd == "launch" and rest:
        return await start({"cmd": "launch", "argv": rest})
    if cmd == "router":
        from martin.router import cli as router_cli
        return await asyncio.to_thread(router_cli, rest)
    if cmd == "job":
        return await job_cmd(rest)
    if cmd == "watch":
        return await watch_cmd(rest)
    if cmd == "heartbeat":
        return await heartbeat_cmd(rest)
    if cmd in ("quiet", "engaged", "auto"):
        mins = parse_mins(rest[0]) if rest else (60 if cmd == "quiet" else 10 if cmd == "engaged" else 0)
        try:
            r = await rpc(dict(cmd="attention", mode=cmd, minutes=mins), "attention")
            print(f"{r['mode']}" + (f" until {time.strftime('%H:%M', time.localtime(r['until']))}" if r.get("until") else ""))
            return 0
        except Exception as e:
            print(f"MARTIN isn't answering ({type(e).__name__})"); return 1
    if cmd == "remind" and len(rest) >= 2:
        await deliver({"cmd": "remind", "at": rest[0], "text": " ".join(rest[1:])}); return 0
    if cmd == "voice":
        async def send(msg):
            async with websockets.connect("ws://127.0.0.1:47800", open_timeout=2) as ws:
                await ws.recv(); await ws.send(json.dumps(msg))
        return await voice_cmd(rest, send)
    if cmd == "calibrate":
        # Calibration drives its own event loop; run it outside ours.
        from martin.calibrate import main as calibrate
        return await asyncio.to_thread(calibrate, rest)
    if cmd == "unlock":
        return unlock_cmd(rest)
    if cmd == "chat":
        return await chat()
    if cmd == "ask":
        quiet = "--quiet" in rest
        text = " ".join(a for a in rest if a != "--quiet")
        msg = {"cmd": "ask", "text": text, "speak": not quiet, "notify": quiet}
    elif cmd == "notify" and sys.platform == "win32" and rest and rest[0] not in ("on", "off"):
        from martin.host import desktop             # Windows has no notify-send
        return 0 if desktop.notify(rest[0], " ".join(rest[1:])) else 1
    elif cmd in ("wake", "claps", "immersive", "chime", "notify"):
        key = {"wake": "wake_word", "claps": "clap_wake"}.get(cmd, cmd)
        msg = {"cmd": "set", "key": key, "value": (rest[:1] or ["on"])[0] in ("on", "true", "1", "yes")}
    elif cmd == "brain":
        if not rest:
            print(__doc__.strip()); return 2
        msg = {"cmd": "brain", "name": rest[0], "speak": "--speak" in rest}
    elif cmd == "say":
        msg = {"cmd": "say", "text": " ".join(rest)}
    elif cmd in ("listen", "cancel", "status"):
        msg = {"cmd": cmd}
    else:
        print(__doc__.strip()); return 2
    try:
        async with websockets.connect("ws://127.0.0.1:47800", open_timeout=2) as ws:
            first = await ws.recv()
            await ws.send(json.dumps(msg))
            if cmd == "status":
                print(json.dumps(json.loads(first), indent=2))
    except TimeoutError:
        print("MARTIN is running but doesn't answer. `martin restart` helps if this lasts.", file=sys.stderr); return 1
    except OSError:
        print("MARTIN is not running (" + ("martin restart" if sys.platform == "win32" else "systemctl --user start martin") + ")", file=sys.stderr); return 1
    return 0

def unlock_cmd(rest):
    """Voice unlock setup. Runs locally; the daemon reads the hashes when the screen locks."""
    from getpass import getpass
    from martin import unlock as U
    sub = (rest[:1] or ["status"])[0]
    d = U.load()
    if sub == "status":
        print("voice unlock:", "ON" if U.configured() else "off",
              f"({len(d.get('phrases') or [])} passphrase(s), {len(d.get('questions') or [])} question(s))")
        return 0
    if sub in ("off", "on"):
        d["enabled"] = sub == "on"
        U.save(d)
        print("voice unlock", "on" if d["enabled"] else "off"); return 0
    if sub == "check":
        said = getpass("Type what you'd say (hidden): ")
        pool = (d.get("phrases") or []) + (d.get("questions") or [])
        print("match" if any(U.matches(said, e) for e in pool) else "no match",
              f"(heard as: {len(U.normalize(said).split())} words)")
        return 0
    if sub != "setup":
        print(__doc__.strip()); return 2
    print("Voice unlock checks WHAT is said, not WHO says it: anyone who knows the answer, or a\n"
          "recording of you saying it, can unlock. Choose words you'd never say out loud otherwise.\n"
          "Numbers are fine (say them as words or digits). Filler like 'Martin, the passphrase is'\n"
          "is ignored. Nothing is stored in clear text.\n")
    phrases, questions = [], []
    while True:
        a = getpass("Passphrase (hidden, Enter to skip): ").strip()
        if not a:
            break
        if getpass("Again: ").strip() != a:
            print("  didn't match, try again"); continue
        if len(U.normalize(a).split()) < 3:
            print("  use at least three words"); continue
        phrases.append(U.entry(a)); print("  added")
        if input("Another passphrase? [y/N] ").strip().lower() != "y":
            break
    if input("Add questions MARTIN can ask instead? [y/N] ").strip().lower() == "y":
        while True:
            q = input("Question (as MARTIN will say it; Enter to finish): ").strip()
            if not q:
                break
            a = getpass("Answer (hidden): ").strip()
            if not a or getpass("Again: ").strip() != a:
                print("  answers didn't match"); continue
            e = U.entry(a); e["q"] = q
            questions.append(e); print("  added")
    if not phrases and not questions:
        print("nothing set; voice unlock unchanged"); return 1
    U.save({"enabled": True, "phrases": phrases, "questions": questions})
    print("Voice unlock is ON. Lock the screen, say \"Martin\" (or clap), and answer.\n"
          "Three wrong answers turn it off until you unlock with your password.\n"
          "Turn it off any time: martin unlock off")
    return 0


def parse_mins(text):
    from martin.heartbeat import parse_every
    return parse_every(text) / 60


def run():
    try:
        sys.exit(asyncio.run(main(sys.argv[1:])))
    except KeyboardInterrupt:
        sys.exit(130)

if __name__ == "__main__":
    run()
