# Brief for Codex: working on MARTIN OS

You're joining Claude on MARTIN OS, the user's "agentic AI operating system": a voice-first
assistant (MARTIN; the active persona is named Kristin) woven into KDE Plasma 6.7 (Wayland)
on an Arch/Omarchy laptop — Intel HD 520 iGPU, 4 cores, 31 GB RAM, often on battery. The
user wants it to be the best agentic OS that exists, and above all an *experience*: fast,
beautiful, alive, trustworthy. Claude reviews and merges your branch, then wires it into the
daemon and the UI, so build clean, self-contained modules with a small, documented surface.

## Where things are
- Repo: `~/src/martin` (branch `martin-os`). You work in a git worktree of it (your cwd) on
  branch `codex/<task>`. Commit there when done; don't push, don't touch other branches.
- `martin/daemon.py`: the daemon (asyncio + threads). WebSocket on `ws://127.0.0.1:47800`:
  clients send `{"cmd": ...}`, the daemon broadcasts `{"type": "state"|"reply"|"notice"|...}`.
  Brains: Claude Code (`claude -p` stream-json) and Codex (`codex app-server`), a fast
  "quick lane", local intents. `handle_text(text, speak, notify_reply, shown)` is the entry
  for every request; `with_context()` / `situation()` build the context line prepended to it.
- `martin/cli.py`: `martin <cmd>` (launcher `bin/martin` runs the venv python with
  `PYTHONPATH=~/src/martin`). Add subcommands here; keep each one a small function.
- `martin/gate.py` + `martin gate-hook`: the confirmation gate (risky shell/tool calls need a
  spoken yes). `martin/persona.py`: renders the persona into `~/Martin/CLAUDE.md` (the brain's
  instructions). `martin/artifacts.py`: the on-screen answer format (JSON blocks: text, image,
  gallery, chart, table, options, sources — see its docstring); show one with
  `martin artifact show file.json`.
- `martin/ambient.py`, `clipwatch.py`, `screen.py`, `briefing.py`: examples of recent,
  well-shaped modules (docstring on top explaining what/why/config; small classes; no magic).
- UI: `qml/Island.qml` (capsule over the dock), `qml/Overlay.qml` (fullscreen stage),
  `qml/MartinLink.qml` (the WebSocket client every QML surface uses).
- MARTIN's home: `~/Martin/` — `memory/` (markdown notes, `journal/` daily summaries,
  `day.json`), `logs/YYYY-MM-DD.jsonl` (one line per exchange: ts, heard, reply, route,
  brain, secs; plus `event` lines), `logs/transcripts/YYYY-MM-DD.jsonl` (the brain's steps:
  ts, brain, kind tool|result|reasoning|note, text), `artifacts/`.
- Runtime: venv `~/.local/share/martin/venv` (Python 3.12; has numpy, onnxruntime, tokenizers,
  websockets). Models/data: `~/.local/share/martin/`. Config: `~/.config/martin/config.toml`
  (`[martin]` table; defaults live in `DEFAULTS` in daemon.py).

## Conventions
- Match the surrounding code: module docstring first (what it does, why, config keys), plain
  functions and small classes, comments only where the why isn't obvious, no frameworks.
- Prefer the standard library + what the venv already has. If you truly need a new package,
  say so in your report instead of installing it into the live venv.
- Performance matters (weak iGPU, battery): no busy loops, no polling faster than needed,
  index work at low priority (`os.nice`), never block the daemon's event loop.
- Privacy: everything stays local unless the user asks. Never log secrets or clipboard/email
  contents; logs keep summaries, not payloads.
- Tests: plain `python -m pytest`-free scripts are fine; put quick checks under `tests/` and
  run them. Show that your code works on real data from `~/Martin` where it makes sense
  (read-only).

## Never
- Restart, stop or reload MARTIN's services (`martin*.service`, plasmashell, KWin) or run
  `install.sh` / `identity/apply.sh`: the user is using the live system. Claude integrates.
- Send anything to the daemon that makes MARTIN speak, lock, or open windows.
- Modify files outside your worktree, except downloading models into
  `~/.local/share/martin/models/`.
- Use inline backticks in shell-quoted commit messages (write the message to a file and
  `git commit -F` it).

## When you're done
Commit on your branch, then finish with a short report: what you built, the files, the public
functions/CLI, how you tested it (with real output), what Claude needs to wire in (the exact
hook points), and anything left open.
