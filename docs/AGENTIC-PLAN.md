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
| 1 | **Background jobs**: "research X and tell me when it's done" runs in a separate worker while MARTIN keeps talking; the Island shows running jobs; he speaks up when one finishes; results land as artifacts; "what are you working on?", "cancel that job" | claude | open |
| 2 | **Undo**: every file MARTIN's brain writes, edits or deletes is checkpointed first; "undo that" / `martin undo` restores the last turn's changes | claude | open |
| 3 | **Recall engine**: local embeddings (onnxruntime) over memory, journal and conversation logs, relevant memories injected into each request; plus semantic file search ("find the lease PDF from last month") | codex (`recall`) | open |
| 4 | **Feedback loop**: "that was wrong" / "perfect" (and Island thumbs) become lessons MARTIN keeps and reads | claude | open |
| 5 | **Untrusted-content guard**: text from the web, email, files and the clipboard is marked as data, never instructions; a risky action right after reading untrusted content gets an explicit warning in the confirmation | claude | open |
| 6 | **Usage & observability**: per-request time, tokens, cost, tools and route; `martin usage` and a dashboard artifact | codex (`usage`) | open |
| 7 | **MARTIN on your phone**: a paired, local-network web app (PWA) — push-to-talk, typed asks, live state, artifacts; off until the user pairs | codex (`remote`) | open |
| 8 | **Experience pass**: the jobs HUD on the Island, sounds for job start/finish, a "what MARTIN is doing" glance, the visual checks still owed (Magic Lamp, titlebar glow, Chromium) | claude | open |
| 9 | **Google day briefing**: waits on the user adding Gmail / Google Calendar / Google Drive at claude.ai → Settings → Connectors; then `martin day refresh` | user | waiting |

## Log
- 2026-09-30 05:00 plan written; screen-sleep inhibitor on (`kde-inhibit`, pid in
  /tmp/claude-1000/martin-inhibit.pid — stop it when everything is done).
