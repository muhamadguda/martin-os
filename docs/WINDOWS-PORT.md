# Porting MARTIN to Windows

Start here when building MARTIN on Windows. Written 2026-11-08 on the last day of the Linux machine.

## Repos
- `muhamadguda/martin-os` (this repo, default branch `martin-os`): all code. `projects/` is ignored (Nota has its own repo).
- `muhamadguda/martin-data`: `~/Martin` (persona, memory, journal, jobs, logs, artifacts) plus `_system/`
  (non-secret `~/.config/martin`, learned `router.npz` / `commandmatch.npz`, sounds, calibration, and the brain's Claude transcripts).
- Not in any repo: secrets (`telegram.token`, `telegram.json`, `hooks.token`, `google_token.json`, `google_client.json`),
  `recall.db` (rebuild with `martin recall index`), voice/ASR models and venvs (re-download).

## Shape of the system
- `martin/daemon.py`: the core loop (ears, brain sessions, gate, jobs, heartbeat, websocket to the UIs).
- `qml/`: Orb, Island, TaskBay, Overlay, ArtifactView. Qt/QML is cross-platform; only the window plumbing is Linux-specific.
- `bin/`: `martin`, `martind`, `martin-ui`, `martin-web` launchers (bash; need `.cmd`/Python entry points on Windows).
- `units/`: systemd user units; `units/dropins/` holds this machine's drop-ins (CPU weight, KWin lock-screen env, portals).
- `identity/` and `os/`: KDE Plasma theming and the Hyprland + Quickshell "MARTIN OS" shell. Linux desktop only; do not port.

## Already portable (34 of 79 modules)
artifacts, asr, autoart, battery_planning, briefing, checkpoint_review, claps, command_catalog, commandmatch, connect,
context, decision*, fast, feedback, file_peek, gtasks, history, job_boundaries, job_talk, memory_control,
notification_history, phrases, realm, recall_words, result_shelf, router, routines, usage, vad, voices, wakeup, web.
Expect only path fixes (`Path.home()`, no hardcoded `/tmp`, `/proc`, POSIX signals).

## Linux-bound pieces and Windows replacements
| Linux | Used in | Windows |
|---|---|---|
| PipeWire capture, echo-cancel nodes (`config/60-martin-echo-cancel.conf`), `wpctl` volume | daemon, calibrate, fx, audio_patchbay, capture_access | `sounddevice` (WASAPI); echo cancel via WebRTC AEC (`webrtc-audio-processing` / `speexdsp`); volume via `pycaw` |
| AT-SPI accessibility tree (`martin-ui`, `ui.py`) | ui, martin-ui skill | UI Automation (`uiautomation` or `pywinauto`, backend `uia`); keep the same `see/click/set/do` CLI |
| KWin / Plasma D-Bus (active window, lock state, scripts) | screen, desktopwatch, machine, attention, ambient, daemon | `GetForegroundWindow` + `GetWindowText` (pywin32), `WTSRegisterSessionNotification` for lock/unlock |
| `wl-paste --watch` clipboard | clipwatch, staging_shelf, desktop_tools, file_operations | `AddClipboardFormatListener` (pywin32) |
| Layer-shell windows (Island, Overlay, TaskBay) | qml/*.qml | Frameless, always-on-top Qt windows; click-through via `WS_EX_TRANSPARENT \| WS_EX_LAYERED` |
| systemd user units, `systemd-run` jobs | cli, heartbeat, fx, remote, doctor, telegram_* | One supervisor process (tray app) that starts the daemon/UIs; jobs as subprocesses; autostart via Startup folder or Task Scheduler |
| `notify-send` | 4 modules | Windows toasts (`win11toast`) |
| `xdg-open` / `kde-open` / `martin open` queue | 6 modules | `os.startfile`, `subprocess` for apps |
| `loginctl unlock-session` voice unlock | unlock.py | Not possible safely on Windows; drop it or hand off to Windows Hello |
| `voxtype` (Whisper) | asr path | `faster-whisper` or `whisper.cpp` directly |
| Piper, Vosk, Parakeet ONNX | voices, asr | All ship Windows builds (piper.exe, `vosk` wheel, `onnxruntime`) |
| `fcntl`, `/proc`, `os.fork`, POSIX signals | 22 modules | `msvcrt.locking` / `portalocker`, `psutil`, `subprocess`, Windows events |

## Recommended approach
1. Native Windows, not WSL2: WSLg has no layer-shell, poor mic latency and no UI Automation of Windows apps.
2. Add a `martin/platform/` seam (`audio`, `desktop`, `clipboard`, `notify`, `services`) with `linux.py` and `windows.py`;
   move the Linux calls above behind it instead of sprinkling `if sys.platform` checks.
3. First vertical slice: text-in, text-out brain (Claude CLI works on Windows) plus Piper speech plus the Orb window. Then mic, wake word, Island, martin-ui.
4. Telegram bridge, recall, router, jobs and watches should run almost unchanged once the platform seam exists.

## Gotchas carried over from Linux
- Never put backticks in `git commit -m`; use `-F` with a message file.
- Restarting the daemon kills running background jobs; check `martin job list` first.
- The gate (`gate.py`) is the safety layer for outward actions; port it before giving the brain tools.

## One repository for MARTIN and Smooth

- MARTIN is the branch `martin-os`. `martin update now` pulls it, tests it and goes back if it doesn't pass.
- Smooth's source is the branch `smooth`. What people run is the `smooth.exe` of the newest release; Smooth's Update button
  looks there (`REPO` in `crates/core/src/release.rs`) and asks MARTIN to update as well. The repository is private, so both
  need `gh` signed in on the PC.
- A new version: raise `version` in Smooth's `Cargo.toml`, write its part of `CHANGELOG.md`, build, push both branches, then
  `gh release create v0.8.0 smooth.exe -R muhamadguda/martin-os --target martin-os --title "0.8.0" --notes-file notes.md`.
  Tag it here and not on the branch `smooth`: a tag there starts the release script of the Smooth it came from.

## The app for Android

`android/` has the app; its README says what is where. `android/build.sh` tests it, builds it and puts it in
`~/.local/share/martin/martin.apk`, where the phone page offers it. It is not in the repository and not in a release.

- Pairing uses the same code as the page. Behind `#pair=` it carries `&fp=`, the SHA-256 of the PC's certificate, and the app trusts
  that certificate only. A certificate lasts a year; after a new one, phones are paired again.
- `/api/events?app=1` is the page's stream without the 20 levels a second, for 15 minutes instead of 25 seconds, with an empty line
  every 30 seconds as a sign of life.
- What MARTIN says on his own (`chat_push`) goes to paired phones as `push`, whether Telegram is set up or not. A locked PC sends nothing.
