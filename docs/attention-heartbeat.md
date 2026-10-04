# Attention and heartbeat

MARTIN decides for himself when to keep listening, when to fold away, and when to speak up.
Code: `martin/attention.py`, `martin/heartbeat.py`; Island: `qml/TaskBay.qml`.
Tests: `tests/heartbeat_check.py` (offline), `tests/island_fake_daemon.py --test` (offscreen UI).

## Attention
After a spoken reply the mic stays open for a follow-up (no wake word) for a window that depends on the reply:

| reply | window |
|---|---|
| options on screen | 22 s |
| a question or offer ("want me to...") | 14 s |
| "Done." after a command | none; 4 s for tweakable things (volume, next track...) |
| an explanation | 5-10 s, by length |
| a conversation in full swing (3+ exchanges in 2.5 min) | at least 10 s, 13 s from five |
| in a meeting, over video, late at night | none / 4 s / 5 s (questions are still waited for) |

It learns: per kind of reply it keeps the share of follow-ups you used (`~/Martin/memory/attention.json`)
and widens or narrows the window. Speech of 24+ words in the open window with no question, request
or his name is treated as the room (a call, a video) and ignored.

Modes, by voice or `martin quiet [minutes] | engaged [minutes] | auto`:
- **engaged** ("keep listening"): 30 s windows until "that's all" or ten minutes.
- **quiet** ("quiet for an hour", "I'm in a meeting"): nothing spoken unprompted, no follow-ups; urgent things show silently.
- "I'm back" / "you can talk" returns to auto. Both modes show as an Island.

Proactive output asks `attention.delivery(urgency)`: `speak`, `show` (Island only) or `hold` (locked, meeting, quiet: kept and released when the moment clears).

Config: `attention = true`, `quiet_hours = "23:00-07:00"`.

## Heartbeat
A loop once a minute (`heartbeat = true`):
1. **Senses** every `heartbeat_minutes` (5): jobs waiting for you or stalled, long-running job updates (spoken, at most every 10 min), disk, failed user services, new mail from the day brief, ears alive. Each has a cooldown.
2. **Watches**: `martin watch add "<title>" "<what to check and when to tell me>" --every 1h | --daily 09:00 | --at <ISO> [--for 3d] [--notify change|always]`; `list`, `rm`, `pause`, `resume`, `run`. Each run is a silent check (jobs `kind: "check"`, own lane, `heartbeat_model = "haiku"`, read-only through `MARTIN_CHECK`) that answers `NOTHING` or a line plus `URGENCY:` and `ACTION: label | request`.
3. **Check-in** every `heartbeat_think_minutes` (120), only while you are around, not quiet, and only if something is open (held alerts, finished jobs, your checklist `~/Martin/memory/heartbeat.md`). Costs nothing when nothing is open. `martin heartbeat think` forces one.

News becomes an alert Island until dismissed; its buttons run the check's `ACTION` requests through the normal path (and the gate).
`martin heartbeat [status|tick|think]`; say "check in" or "what are you watching".
