# MARTIN OS: the agentic feature plan

Goal (from the user, 2026-09-30): build the full feature list from the AIOS / ANOLISA /
MindStudio comparison and make MARTIN the best agentic OS there is — an *experience*.
Work continues across session limits: whoever picks this up reads this file first,
takes the next open item, and ticks it off with the commit hash.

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
