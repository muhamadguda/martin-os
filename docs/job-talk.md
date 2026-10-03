# Talking to background jobs

Implemented on `codex/job-talk`. No package additions. No live services were restarted
and no requests were sent to the live MARTIN socket.

## Claude streaming experiment

The first attempt on September 30 hit the session quota before executing a tool, so it
could not establish timing. On October 3, Claude Code **2.1.284**, Sonnet, was given
`Bash: sleep 8`, then a second streaming user message while the tool was running.
The first result was **STEERED**, replacing the original requested reply. Guidance
is incorporated **during the same turn, after the running tool completes**; it does
not interrupt that tool. A second probe with `--replay-user-messages` echoed the
steering UUID before that result. The checked-in probe also passed:

```text
1.2s Claude 2.1.284
2.8s steering sent during tool execution
11.0s steering acknowledged
12.3s first result: STEERED
```

Reproduce explicitly: `python tests/job_stream_probe.py --real`. This spends a small
Claude request on synthetic text, disables hooks/MCP, and never calls MARTIN.

Jobs use streaming stdin and `--replay-user-messages`. `steer` writes immediately;
messages arriving before process creation queue until startup. UUID acknowledgements
prevent closing stdin at a result boundary while an input is still unconsumed.
Pending questions/approvals keep the worker open on a condition variable after its
result. Cancellation wakes it. The idle worker checks for process death every 30s.

## Public surface

`martin/job_talk.py` contains the `JobTalk` mixin owned by `Jobs`. Call blocking methods
from worker threads, not the asyncio event loop:

- `Jobs.steer(ref, text, item=None)`: deliver guidance; with a question item ID, resolve
  that question. Unrelated guidance does not silently answer a pending question.
- `ask(ref, question)`, `pending(job)`, `waiting()`: persistent questions and compact
  public pending items. Questions have no timeout and do not block independent work.
- `gate(ref, tool, inp, cwd)`: deny/register an unapproved action immediately; allow
  an exact approved invocation once. `decide(ref, approve, item=None)` sends the
  decision into the worker. An omitted item is accepted only for one pending approval.
- `select_answer(ref, item)`, `talk_intent(text)`: focus a question and handle local
  voice commands, including “tell it yes, use EGP”. Selecting Answer presents the
  question and asks for “tell it …”; it does not start the microphone automatically.
- `brief(job)`, `context(text)`, `details(ref)`, `show(ref)`: evidence and details
  artifact. `show_result(ref)` preserves the completed-job notice's finished answer.
- `request(dict)`: shared action dispatcher, returning `job_result` with `ok` and
  `text`/`reason`. Invalid/stale/ambiguous actions are explicit failures.

CLI:

```text
martin job tell <id|"title words"> "<guidance>"
martin job tell <id|"title words"> "<answer>" <question-id>
martin job ask "<question>"                 # requires MARTIN_JOB
martin job approve <id|"title words"> [<approval-id>]
martin job deny <id|"title words"> [<approval-id>]
martin job show <id|"title words">
martin job waiting
```

New decision commands wait for an acknowledgement, return nonzero on failure, and
never silently spool approvals for later replay. CLI workers cannot approve their
own requests or steer other jobs. This follows the existing trusted local socket
model; it is not a new security isolation boundary against arbitrary same-user code.

## Exact integration points (already wired in this branch)

- `martin/jobs.py`: `Jobs(JobTalk)` initialization/cache load, `_run_claude` stream
  lifecycle, `RULES`, `list()` public pending snapshots, `cancel()` wakeup, and
  `show()` details. Trace stores activity/decision summaries, not steering answers
  or raw approval commands. `pending.json` is atomically replaced with mode 0600.
- `martin/cli.py`: `job_cmd`, `job_rpc`, and the `MARTIN_JOB` branch in `gate_hook`.
  Existing foreground `confirm()` / voice timeouts and `gate.classify_tool` remain
  the foreground path. Job approval identity is the full tool name, JSON input
  (including any Bash description/options), and hook cwd; retries must match all.
- `martin/daemon.py`: `jobs_intent` calls `talk_intent`; `with_context` adds job
  evidence; WebSocket dispatch routes job actions through `asyncio.to_thread` and
  returns `job_result`; `chip kind=job-ask` decodes `action:job-id:item-id`.
  `handle_request` shares the dispatcher. Shared brain instructions document the CLI.
- `qml/Island.qml`: pending item on the job card, Details/Approve/Deny/Answer in the
  existing strip, and a tightly bounded card input window for opening details.
  `qml/MartinLink.qml` turns failed `job_result` actions into visible notices.

Claude should review/merge, then reload the daemon/Island through the normal deployment
workflow and validate real Wayland positioning, speech when idle, voice answers, and
one approved push against a disposable repository. Existing Claude PreToolUse settings
must continue pointing to `martin gate-hook`; no hook installation change is required.

## Evidence and remaining limits

Offline:

```text
PYTHONPATH=. python tests/job_talk_check.py
PASS: job talk
PYTHONPATH=. python tests/gate_check.py
PASS: gate
PYTHONPATH=. ~/.local/share/martin/venv/bin/python tests/island_fake_daemon.py --test --output /tmp/job-talk-ui
PASS: 33 UI checks; cancel/show/approve/deny/answer/positive/negative commands verified; 13 PNGs saved.
```

The job checks cover real fake-worker pipes, immediate delivery, acknowledgements,
late-input completion races, pending worker wake/cancel, private persistence, exact
one-use grants under concurrent retries, changed cwd/input rejection, denial,
ambiguous references, failed delivery, real temporary git status, and CLI gate routing.
The Qt harness uses an ephemeral socket, a nonexistent session bus and the software
offscreen backend. Its expected “not a wayland window” diagnostics are not live tests.

Read-only evidence from five existing `~/Martin/jobs` records: Cairo weather (4 recent
steps), date check (1), two cancelled Horus reports (8 each), espresso shortlist (4).
Each produced a five-block details artifact structure without invoking worker recovery
or writing into `~/Martin`. Older raw tool traces are converted to plain activity on
read; no old logs were rewritten.

The one-shot Codex fallback cannot receive live steering or answer deferred decisions;
those commands return an explicit error. If Claude becomes unavailable after an interactive exchange, the job fails explicitly
instead of silently retrying with a fresh conversation that has lost the guidance. A daemon restart still marks previously running jobs failed;
this change does not resume their conversations. Detail files reflect `git status`
of the last inferred working directory, may include other work, and are labelled as
such. Existing records without a cwd report it unavailable. Details are a snapshot,
not a continuously refreshed stage. The card exposes the first pending item; other
items remain available through notices, voice, details IDs and the CLI.
