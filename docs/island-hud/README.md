# Island jobs and answer feedback

The existing chamfered glass capsule now carries queued/running jobs, a quiet job
count during conversation or stage mode, and answer-rating chips. No new shader,
package or daemon dependency. All screenshots below are from the real Island QML
hosted offscreen, using synthetic WebSocket data and a disabled session bus.

## Surface and files

- `qml/MartinLink.qml`: `jobs` reads both state snapshots and jobs messages;
  `serverUrl` is overridable; `stateReceived()` fires after a whole snapshot is applied.
  Uses the inherited Item `state` property instead of shadowing it.
- `qml/Island.qml`: filters queued/running jobs; reuses one visual chip strip and
  one click-through input window for notices, Cancel and feedback. The input window
  also survives delegate replacement and stage/fold transitions (its visibility no
  longer depends on the temporarily empty row width). `activateChip(index)`
  dispatches only the currently available action. No commands run from timers.
- `bin/martin-island`: shell launcher forwards `MARTIN_WS` to QML through
  `--martin-ws=URL`. Default remains `ws://127.0.0.1:47800`. Native QML has no getenv;
  use this launcher for environment overrides, or set `MartinLink.serverUrl` in a host.
- `units/martin-island.service`: starts that launcher.
- `tests/island_fake_daemon.py`: scripted preview server and integration runner.
- `tests/island_capture.cpp`: temporary-build Qt host; loads Island.qml directly,
  renders with `QQuickWindow::grabWindow`, and clicks its actual chip input window.
  Layer-shell did not prevent offscreen rendering, so no duplicate capsule or
  alternate visual implementation was needed.

## Interaction decisions

Ambient priority is **notice → six-second media flash → final-minute countdown →
jobs → longer countdown**. A notice retains its existing priority. Track changes
remain brief peripheral events; imminent timers stay urgent. A long countdown
should not hide ongoing work. Conversation and stage ownership remain above all
ambient cards.

The newest live job is shown with the total count, instead of rotating. This keeps
the title and cancellation target stable between updates. A new job can replace it;
that disarms any pending cancellation. First Cancel press arms that exact job for
three seconds; the second sends cancellation. Leaving the working card also disarms
it. While awaiting the daemon's status update, the chip reads “Cancelling…” and
cannot send again.

Elapsed time uses `started || created`, including queue/quota wait time. The sweep
advances once per second through short 350 ms native animations. The shared elapsed
clock and chip placement poll at most once per second; there is no added per-frame
JavaScript. Existing voice waveform/typewriter animation is unchanged.

The working shell is retained for up to 900 ms after the final live job disappears,
bridging the separate completion notice. It is noninteractive during this gap.
The notice keeps the capsule open, fades its content in over 260 ms, and uses the
existing size and tint animations. A cancelled job without a notice simply folds.

Feedback appears for eight seconds after an observed active → idle answer on the
Island. Hover renews the window; a new active state, stage promotion or disconnect
retires it. One press sends feedback, briefly acknowledges with a small contraction
and checkmark, and removes the controls. Repeated idle snapshots cannot offer the
same answer again; identical text in a new exchange can be rated. Startup/reconnect
idle snapshots do not offer stale answers. No route filtering is possible with this
protocol. The checkmark acknowledges sending, not confirmed server persistence.

## Protocol and integration

Expected inbound data:

- `{type: "state", state, reply, jobs, immersive, presence, ...}`: complete snapshots;
  the final idle snapshot includes the answer. The active state was seen first.
- `{type: "jobs", jobs: [...]}`: replaces the job list, not a delta. Stable string IDs,
  numeric epoch-second `created`/`started`, and the documented status strings.
- Existing `{type: "notice", kind: "job", title, body, sub, actions, ttl}` for completion.
  `actions` includes `{id: "show:<id>", label: "Show"}`.

Outbound messages are exactly:

```json
{"cmd":"job","action":"cancel","ref":"train"}
{"cmd":"chip","kind":"job","action":"show:espresso"}
{"cmd":"feedback","kind":"positive"}
{"cmd":"feedback","kind":"negative"}
```

Claude's hook points:

1. Merge the QML, launcher and service unit. Install the updated unit and restart the
   Island during integration; no service installation/reload/restart was performed here.
2. `martin/daemon.py`, `Martin._serve()` WebSocket command dispatch: this checkout has
   job/cancel and job/Show handling, but **no `c == "feedback"` handler**. Add/confirm it
   accepts only positive/negative and records against `last_exchange`, without calling
   `handle_text`, opening the stage or speaking. The existing `Martin._feedback(text)`
   helper can be reused with known verdict strings (`perfect` / `that was wrong`),
   off the event loop because recording performs file I/O. It already invokes
   `feedback.record(...)` and schedules lesson distillation.
3. Confirm live layer-shell chip alignment, hover and the quiet stage marker under
   KWin. Offscreen tests cannot prove compositor stacking or input-region positioning.
   `build.sh` also copies MartinLink.qml to the plasmoid when integrating its shared copy.

Feedback targets the daemon's last answer, as specified; the protocol has no answer
ID or persistence acknowledgement. No changes were made to daemon feedback storage.

## Reproduce without the desktop

```sh
/usr/lib/qt6/bin/qmllint qml/Island.qml qml/MartinLink.qml
~/.local/share/martin/venv/bin/python tests/island_fake_daemon.py --test
```

The test binds an ephemeral loopback port, rejects port 47800, forces the offscreen
platform/software renderer, and disables the session bus (including MPRIS). Qt
compiler libraries and websockets were already present. The binary is built in a
temporary directory and removed afterward. There is no live daemon connection,
service operation, desktop grab, or write outside the worktree and temporary files.

For a separate scripted preview, run the fake daemon with no arguments (port 47801),
then `MARTIN_WS=ws://127.0.0.1:47801 bin/martin-island` in an appropriate test session.
It prints every received command. Preview playback is synthetic and does not cancel
real jobs, persist feedback or open artifacts.

Recorded validation:

```text
qmllint qml/Island.qml qml/MartinLink.qml: exit 0, no warnings
PASS: 30 UI checks; cancel/show/positive/negative commands verified; 11 PNGs saved.
```

Checks cover both jobs message forms, terminal-job filtering, live activity,
newest-job selection, cancellation expiry/target changes, conversation and stage
priority, completion grace, Show/dismiss, feedback hover/expiry/interruption,
both verdicts, duplicate idle snapshots, repeated answer text, ambient priorities,
startup/disconnect hiding, and actual native chip-window visibility before clicks.
Qt prints the expected “not a wayland window” layer-shell diagnostic offscreen;
there are no QML reference/type errors or binding loops. A direct offscreen load
through `bin/martin-island` also ran until the deliberate timeout without QML errors.
No live desktop validation or daemon feedback persistence was attempted.

## Review frames

The PNGs have transparent backgrounds; the idle frame is intentionally empty.

| Frame | Scenario |
| --- | --- |
| [00-idle.png](00-idle.png) | Idle, capsule folded |
| [01-one-job.png](01-one-job.png) | One running job, elapsed time, Cancel |
| [02-live-activity.png](02-live-activity.png) | Activity update on the same card |
| [03-two-jobs.png](03-two-jobs.png) | Newest job and total count |
| [04-cancel-confirm.png](04-cancel-confirm.png) | Deliberate second-press confirmation |
| [05-conversation-job.png](05-conversation-job.png) | Conversation with a quiet job marker |
| [06-stage-indicator.png](06-stage-indicator.png) | Stage ownership, only the marker remains |
| [07-done-notice.png](07-done-notice.png) | Existing DONE notice and Show action |
| [08-answer-thumbs.png](08-answer-thumbs.png) | Idle answer with both rating chips |
| [09-feedback-thanks.png](09-feedback-thanks.png) | Local acknowledgement after rating |
| [10-quota-wait.png](10-quota-wait.png) | Queued job waiting for quota |

## The task bay (one Island per task)

Jobs no longer share one card: each task has its own Island in a row above the orb (above the
conversation capsule while it is open). Frames from the same offscreen test:

| Frame | Scenario |
| --- | --- |
| [01-one-job.png](01-one-job.png), [03-two-jobs.png](03-two-jobs.png) | Running jobs: pulsing dots, elapsed, ✕ (tap twice to cancel) |
| [05-conversation-job.png](05-conversation-job.png) | The bay lifts above an open conversation |
| [07-done-island.png](07-done-island.png), [07b-failed-island.png](07b-failed-island.png) | A finished job's own DONE / FAILED card, with Show or Details |
| [11-job-approval.png](11-job-approval.png), [12-job-question.png](12-job-question.png) | A job waiting on you: amber, Approve / Deny / Answer on its card |
| [13-alert.png](13-alert.png) | A heartbeat alert, with the request it offers |
| [14-quiet-mode.png](14-quiet-mode.png) | "Quiet until…" is an Island too; tap to end it |
| [15-silent-check.png](15-silent-check.png) | A silent check, only drawn once it runs longer than a few seconds |
| [16-crowded-bay.png](16-crowded-bay.png), [17-crowded-idle.png](17-crowded-idle.png) | A crowd: what needs you is kept when the width runs out |
