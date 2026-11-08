# MARTIN OS: the agentic feature plan

Goal (from the user, 2026-09-30): build the full feature list from the AIOS / ANOLISA /
MindStudio comparison and make MARTIN the best agentic OS there is — an *experience*.
Work continues across session limits: whoever picks this up reads this file first,
takes the next open item, and ticks it off with the commit hash.

Latest experience audit checkpoint: [realm visual audit](REALM-VISUAL-AUDIT.md)
(9 October 2026, complete). Read it for verified layouts, saved evidence and
the next queued capability before repeating the compact-screen checks.

Latest capability continuation (9 October 2026): capabilities #12–20 are
implemented; the 20-capability queue is complete. Native isolated checks cover
all seven realms, with both screen sizes for the shared desktop tools and Device
dock. Hardware-only validation limits and saved evidence are recorded in
[OS capabilities](OS-CAPABILITIES.md). Existing unrelated changes remain preserved.

Owners: **claude** works in `~/src/martin` on branch `martin-os`. **codex** works in git
worktrees under `~/src/martin-wt/<task>` on branches `codex/<task>`, fed by the queue in
`~/.local/share/martin/codex-queue/` (see `tools/codex-queue.sh`); claude reviews, merges
and wires each one into the daemon/UI.

Rules for everyone: never restart MARTIN's services while he's mid-exchange (`martin status`
must say idle); never take over the user's screen (no greeter tests, no unminimizing their
windows) unless they're away; commit messages go through a file (`git commit -F`), never
inline backticks; every feature gets a live check before it's ticked.

## Features

| # | Feature | Owner | Status |
|---|---------|-------|--------|
| 1 | **Background jobs**: "research X and tell me when it's done" runs in a separate worker while MARTIN keeps talking; the Island shows running jobs; he speaks up when one finishes; results land as artifacts; "what are you working on?", "cancel that job" | claude | **done** (see log): jobs wired, live-tested |
| 2 | **Undo**: every file MARTIN's brain writes, edits or deletes is checkpointed first; "undo that" / `martin undo` restores the last turn's changes | claude | **built** (5dfaf9b); needs the user to add the checkpoint hook to ~/Martin/.claude/settings.json (auto-mode blocks Claude from editing it) |
| 3 | **Recall engine**: local embeddings (onnxruntime) over memory, journal and conversation logs, relevant memories injected into each request; plus semantic file search ("find the lease PDF from last month") | codex (`recall`) | **done**: recall (62e13f0) + recall2 hybrid/Arabic (acf2247), wired into both lanes via memories_for |
| 4 | **Feedback loop**: "that was wrong" / "perfect" (and Island thumbs) become lessons MARTIN keeps and reads | claude | **done** (a68e7ce): feedback.py + lessons.md; Island thumbs still open (experience pass) |
| 5 | **Untrusted-content guard**: text from the web, email, files and the clipboard is marked as data, never instructions; a risky action right after reading untrusted content gets an explicit warning in the confirmation | claude | **done** (f2d25b3): taint.py marks outside reads per turn; risky confirmations warn; persona rule |
| 6 | **Usage & observability**: per-request time, tokens, cost, tools and route; `martin usage` and a dashboard artifact | codex (`usage`) | **merged** (2a890a1) |
| 7 | **MARTIN on your phone**: a paired, local-network web app (PWA) — push-to-talk, typed asks, live state, artifacts; off until the user pairs | codex (`remote`) | **merged** (15321a4); opt-in, off until `martin remote start` + pair |
| 8 | **Experience pass**: the jobs HUD on the Island, sounds for job start/finish, a "what MARTIN is doing" glance, the visual checks still owed (Magic Lamp, titlebar glow, Chromium) | claude + codex | **mostly done**: jobs HUD + thumbs (codex, 1861f2b), job sounds (2a44c64), Plasma slider (f6c87ec). Open: live check of the Island under KWin (screen was locked), job marker sits slightly above the capsule, Plasma progress bar still Breeze, Magic Lamp / titlebar glow / Chromium need the user's eyes |
| 10 | **Local classifier**: a tiny classifier on the recall embeddings, trained on MARTIN's own logs, for routing (local / quick / brain / job) and other small decisions, so they cost no tokens; unsure cases fall back to the model | claude | **done** (a68e7ce): router.py, 92% CV precision at 0.6, 4-7 ms warm; improves as quick-lane outcomes are logged |
| 11 | **Task bay**: an Island for every task (jobs, heartbeat alerts, quiet/engaged mode), each with its own state, buttons and lifetime; what needs you wins when the screen is narrow | claude | **built** (offscreen: 47 checks + 20 frames in docs/island-hud); live check pending the next restart |
| 12 | **Heartbeat**: MARTIN invokes himself. Free senses (jobs waiting/stalled, disk, failed services, new mail, ears), standing watches (`martin watch add ... --every 1h`) as silent read-only checks on a cheap model, and a rare check-in over `~/Martin/memory/heartbeat.md`; news becomes an alert Island | claude | **built** (martin/heartbeat.py, tests/heartbeat_check.py); live check pending |
| 13 | **Attention**: per-reply follow-up window (question long, "Done." none, answers scale, meetings/video/night short), learns what you actually use; ignores speech not meant for him; voice modes keep listening / quiet for an hour / that's all / I'm back; proactive speech is speak / show / hold | claude | **built** (martin/attention.py); live check pending |
| 9 | **Google day briefing**: waits on the user adding Gmail / Google Calendar / Google Drive at claude.ai → Settings → Connectors; then `martin day refresh` | user | waiting |

## Comparison with AIOS / ANOLISA / MindStudio: where it stands (2026-10-05)
Worth-it items from the comparison: background jobs (#1, done, now conversational via job-talk),
undo (#2, built; **needs the user to run `tools/install-undo-hook.sh`**), searchable memory and
file search (#3, done), feedback loop (#4, done), untrusted-content guard (#5, done), usage view
(#6, done), phone (#7, done; opt-in until paired). Deliberately skipped: agent marketplace,
multiple users, VM sandboxes, kernel tuning. Added since, from the same reading: scheduled,
proactive agents (heartbeat, #12) and attention management (#13).
Still open: the two user steps (undo hook; Gmail/Calendar/Drive connectors for #9), live visual
checks (Island under KWin, Magic Lamp, titlebar glow, Chromium), stronger safety rails
(per-job permission scopes, a visible audit of what each job touched), KRunner inline answers,
Arabic ASR.

## CHECKPOINT 2026-10-07 — realm detail, tools, universal commands and orb gestures

Completed the resumed clipboard/screenshot subtask across all seven realms. Clipboard history
is memory-only, excludes secret/password-manager content, supports recopy/search/clear, and
clears at lock. Fullscreen and selected-region captures save real PNGs; cancel retains the
previous capture. `martin/desktop_tools.py` reuses clipwatch privacy rules. Fixed slurp waiting
on an inherited GUI stdin pipe, and XDG Pictures falling back to HOME.

Premium detail pass: themed material edges/shadows, button hover/press/focus, active agent
status, Atlas survey marks, Tide focus line, Observatory degree marks, Solace note rules,
Monolith rail marks and Vanguard telemetry. Wallpaper drift on negative named-workspace IDs
was positive due to JavaScript remainder; normalized modulo and a clamp cover both edges.

Latest user direction supersedes the earlier microphone preference: no mic buttons. Shared
orb left-click opens universal search, right-click or double-click starts voice, middle-click
stops Martin; keyboard Enter/Space opens search and V speaks. Single click waits for the
system double-click interval to avoid swallowing the second click. All seven realms verified.

Universal search reads installed `/usr/share/omarchy/default/omarchy/omarchy-menu.jsonc`
and user overrides in `~/.config/omarchy/extensions/omarchy-menu.jsonc`, with font/power-profile
providers and installed desktop entries. Current live catalog: 285 command choices + 88 apps.
All realms share IntentModel; Halo's duplicate matching logic was removed. Local results take
priority over Ask Martin. Logout opens the realm's power confirmation. Execution resolves an
installed ID; user/model text never becomes shell code. Exact short requests are local;
Laya chooses among a bounded relevant shortlist at >= .95 confidence, otherwise existing LLM
fallback. Negated, compound and ambiguous exact requests abstain. Daemon's existing confirmation
gate covers risky catalog actions. Daemon/overlay and Laya sidecar activated while idle.

Validation: seven Python catalog/app/privacy checks, os_realms.mjs regression checks, all seven theme
contrast checks; isolated real pointer gestures + logout-confirmation tests in seven realms;
seven-realm idle/working/waiting/sheet/clipboard/capture screenshot audit. Live shell connected.
Artifacts: ~/diagnostics/martin-orb-catalog, ~/diagnostics/martin-premium-pass,
~/diagnostics/martin-desk-tools-final. Nested preview resize can leave Qt screen dimensions stale:
interaction tests use compositor layer positions for realm seats. Restart the preview after QML
edits; hot reload resets QA counters and can invalidate an in-flight test.

Remaining from the earlier roadmap: six native realm sheet designs, then Hyprland Lua port;
RustDesk and the actual SDDM login/unlock checks remain as previously noted. Preserve existing
unrelated icon and Telegram/ASR/wake changes when staging this work.

## CHECKPOINT 2026-10-06 18:15 — MARTIN OS visual pass (paused by the user; resume here first)

Done (on `martin-os`): b3e7afb Codex's seven-realm redesign verified and committed; d4ff4b4 audit
fixes (picker, scrims, guide, Halo width, XDG warning); 38101b1 Observatory native sheets
(os/shell/realms/Sky.qml via shell.realmSheet: Chart / Orbits / Atmosphere); 540101e corners
(threads, mission, Now hide in screen corners, hover reveals). Audit captures:
~/diagnostics/martin-visual-audit (sheets/, sky/, corners/).

Next, in order:
1. Realm-matched clipboard manager + screenshot tool (user request), Observatory first.
   martin/clipwatch.py (daemon clipboard watcher) already exists; reuse it.
2. Native sheets for the other six realms (Atlas, Tide, Vanguard, Monolith, Solace, Halo),
   one by one, following Sky.qml; then per-realm lock screens.
3. Port os/hypr/hyprland.conf + identity/themes/*/hypr/theme.conf (forge/hypr.py) to Lua
   before Hyprland 0.57 drops .conf.
4. RustDesk remote access: blocked by the auto-mode classifier; waits for the user's decision
   (Wayland/Hyprland likely needs a share prompt per connection).
Manual checks still the user's: physical Alt+Tab, fresh SDDM login, real unlock.
Ping the user on Telegram after each subtask: `martin hook notify "2-3 lines" --title "..."`.

## CHECKPOINT 2026-10-06 morning (earlier; see the newer checkpoint above)
Everything below is committed on `martin-os` (last: 566f79b) and live, except the items under "Next".
Built and live today: voice speedups (early end of turn, phrase-by-phrase transcription, CPU priority), local decision model (narrow),
Telegram bridge (166 commands, presence card, streaming replies, voice notes, files, groups via /here, webhooks, the call = escalating
alarm + ntfy), schedule model (sleep/shift/wind-down), 17 watches + mail triage (label/archive only), Google Tasks two-way (needs the
user's OAuth client), calendar iCal fallback, context governor + native compaction for both brains, provider-aware model/effort pickers,
connector helper (`martin helper`), token diet (49k -> 20k baseline), history panel, `martin doctor`, ADHD support (skill + persona + /now /begin /dump /park /bd).
Tests: `PYTHONPATH=. ~/.local/share/martin/venv/bin/python tests/<name>.py` for telegram_check (98), heartbeat_check, gate_check,
job_talk_check, machine_check, commandmatch_check, gtasks_check, connect_check, history_check, steer_check, context_check (plain python3).
Live-only: tests/context_live.py (spends tokens).

### Next (in this order; user asked for all of them)
1. **KRunner inline answers (#5).** Design decided, not started. The runner is `~/src/omarchy-kde/bin/omarchy-krunner` (D-Bus, system python
   has dbus but NOT websockets/numpy; separate git repo, symlinked into ~/.local/bin). KRunner calls Match on every keystroke, so: (a) daemon
   starts a unix socket `$XDG_RUNTIME_DIR/martin-quick.sock` (start next to `self.heartbeat.start()` in daemon.py, ~line 3476): one line in,
   one JSON line out; it uses `commandmatch.match(text, fast=True)` (add a `fast` flag that skips embeddings) and runs only INSTANT local
   handlers (battery temp mem disk load uptime todos notes reminders schedule nowplaying top) with a 0.5 s timeout and a 15 s per-command
   cache; (b) the runner's Match connects with a 0.35 s timeout and, if it gets an answer, inserts it as the FIRST result (title = first line,
   subtext = the rest, category MARTIN, relevance 1.0); Run on it shows the full answer in a notification. Tests: socket round trip + timeout behaviour.
2. **Arabic / Egyptian / code-switching ASR (#6).** Plan, model choice, test clips: docs/arabic-asr.md. The conversion may already be installed
   (`ls ~/.local/share/martin/asr/whisper-egy-cs-small-int8`); if not, see that doc. Benchmark first, then integrate behind the language gate.
3. **Gmail push triggers.** Cheapest real design: reuse the Google OAuth client of `martin connect google` with extra read-only scopes
   (gmail.readonly, calendar.readonly) so one consent covers Tasks + Gmail + Calendar for both brains; poll `users.history.list` every ~2 min
   (free, no model) and run "Mail triage" immediately when new mail arrives instead of waiting 2 h. NOTE: External apps in Testing mode expire
   refresh tokens after 7 days; publish the consent screen to "In production" (unverified warning is fine for one user). Needs the user's client JSON first.
4. **Phone camera / screen sharing.** Telegram already takes photos and files (the brain sees them). Live sharing = the PWA (`martin remote`,
   web/remote/app.js): add "Send camera photo" (input capture) and "Share screen snapshot" (getDisplayMedia, one frame) buttons that upload to
   the daemon and ask. Continuous streaming is not worth the tokens; snapshots on demand are.
5. Smaller: `/export-session`, WhatsApp (deferred by the user), per-job permission scopes and an audit of what each job touched (safety rail #4 from the old plan).

### User steps still open
- Google Cloud OAuth Desktop client -> `~/.config/martin/google_client.json` -> `martin connect google` (Tasks now; Gmail/Calendar when #3 lands).
- `martin connect calendar` (iCal link) if you prefer not to wait for #3; `martin connect spaceship`.
- `~/src/martin/tools/install-undo-hook.sh` (undo). Delete leftovers: `~/.local/share/martin/kokoro`, `~/.local/share/martin/asr/parakeet-eou-streaming`, `~/src/martin/martin/stream_asr.py`.
- Android: loud notification setup for "the call" (docs/TELEGRAM.md); optional ntfy app + `martin channel ntfy <topic>`.
- Restart the Plasma panel once to see the new "Conversation history" orb menu entry.

## Log
- 2026-10-05 job-talk merged (90ed163). attention.py + heartbeat.py (2a07856), task bay and the
  offscreen tests. Not yet restarted: a job was running and the screen was locked.
- 2026-09-30 15:35 Claude usage limit hit. Queued codex task 06-job-talk (steer running jobs, job
  questions, approvals that wait, job voice context, details view). Claude: review/merge it next.
  Pending live check: Island chips. Horus job ended cancelled.
- 2026-09-30 15:05 island-hud merged (31/31 offscreen checks), Island restarted on bin/martin-island;
  live check pending (locked). Plasma slider added. All plan items built; remaining: user steps
  (undo hook, Google connectors) and live visual checks.
- 2026-09-30 15:00 recall2 merged and wired; untrusted-content guard; jobs wait out quota
  (d6fa407). Left: experience pass (#8: jobs HUD on the Island, thumbs, sounds, visual checks),
  undo hook (user), Google connectors (user).
- 2026-09-30 14:25 router + feedback loop done (a68e7ce). Codex on `recall2` (hybrid FTS5+vector
  search with RRF, multilingual model evaluation). Next for claude: merge recall2, then recall
  context in the daemon, quota pause for jobs, untrusted-content guard, experience pass.
- 2026-09-30 14:05 user approved everything. Merged usage, recall, remote (all their tests pass);
  wired background jobs (live test: 22 s, artifact + spoken summary). Undo hook still blocked for
  Claude; the user adds it. Next: recall into context, feedback loop, untrusted-content guard,
  local classifier, experience pass.
- 2026-09-30 05:25 **paused for the user.** Claude Code's auto-mode safety check denied three
  steps: wiring background jobs into the daemon and merging `codex/usage` ("Create Unsafe
  Agents"), and adding the checkpoint hook to ~/Martin/.claude/settings.json
  ("Self-Modification"). The hourly autopilot is cancelled until the user decides. Done
  meanwhile: undo (5dfaf9b, needs the hook), Codex's usage branch (reviewed, ready to merge).
  Codex is still finishing `recall` and `remote` in their worktrees; nothing more queued.
- 2026-09-30 05:00 plan written; screen-sleep inhibitor on (`kde-inhibit`, pid in
  /tmp/claude-1000/martin-inhibit.pid — stop it when everything is done).
