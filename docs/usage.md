# Usage observability

`martin usage [today|week|month]` reads local logs without a running daemon.
Periods are inclusive local dates: 1, 7, or 30 days, not calendar weeks/months.
`martin usage week --show` writes a private temporary artifact JSON file and prints
only its path. It deliberately does not deliver a WebSocket message. Claude can
later display that file with `martin artifact show <path>`.

## Public surface

- `collect(period="today", root=None, today=None)` returns an aggregate dictionary.
  `root` is the logs directory, `today` is a `datetime.date` for deterministic tests.
- `render(report)` returns terminal text; `artifact(report)` returns artifact JSON.
- `TurnCapture(brain, model, baseline=None)`: `claude(result)` / `codex(params)`
  consume provider accounting, `finish(write, error=None)` emits one usage record.
  `total` retains cumulative counters for the next turn. No new dependencies/config.

The usage event contains `brain`, `model`, `tokens`, `cost_usd`, `duration_ms`,
`turns`, `tool_count`, and `status`; the daemon logger adds `ts`. Tokens retain
input/output, cache read/write, and Codex reasoning-output counts when reported.
Missing values stay null/absent. Provider cost is reported USD, not an invoice or
an estimate of subscription spend. Cache reads are additional to Claude input;
Codex includes cached input in input and reasoning output in output.

## Exact integration points (already patched, review before merging)

- `ClaudeBrain._spawn`: reset cumulative cost baseline for the new process.
- `ClaudeBrain.ask`: start capture, count `tool_use`, retain the assistant model,
  consume final `result` before error handling, and write in `finally`.
  Claude result usage is per turn; `total_cost_usd` is differenced against the
  previous result from the same process.
- `CodexBrain._spawn`: retain the `thread/start` model and reset token baseline.
- `CodexBrain.ask`: start capture and write in `finally` (including errors/EOF).
- `CodexBrain._turn`: consume `thread/tokenUsage/updated` for the active thread;
  difference `tokenUsage.total`, not `last` (a turn may involve several model calls).
  Repeated updates overwrite the snapshot rather than add it. Count tool items
  at `item/started`. Cost is unknown because this notification has no cost field.
- `Martin._handle_audio`: explicitly pass `source="voice"`.
- WebSocket `ask` dispatch: explicitly pass `source="typed"`, even for spoken replies.
- `Martin.handle_text`: new optional `source="unknown"`; persist it and the existing
  watchdog's `timed_out` flag on exchanges. Reset that flag at request entry.
- CLI `main`: dispatch `usage` locally before any daemon interaction.

No daemon/UI wiring is required for the CLI. To add a UI action, run collect and
artifact in a worker, then hand the result to `show_artifact` using the existing
UI path. Existing spoken `usage_report()` reports subscription quotas and is left
alone. Other callers of `handle_text` can pass `source="internal"` or an explicit
input source; unknown is preferable to guessing from whether a reply was spoken.

Capture runs in existing brain worker threads; logging failures do not affect
answers. No service was restarted, no provider invoked, no live logs modified.
The Codex schema was checked with the installed executable's offline
`app-server generate-json-schema`; the official documentation fetch failed.

## Limits

Historical logs contain no token/cost/source/failure metadata. There is no
backfill or inference from private prompts/replies. Top tools come from existing
transcript tool labels only; slow requests show timestamp, route and duration.
The new report and artifact retain no request/reply/tool payloads.

Failures count captured brain attempts (including fallback attempts), while
requests and timeouts count exchanges. Explicit interruptions are separate.
Startup errors before a turn starts and offline requests do not create usage
records. Hard process death may leave usage unknown; a later cumulative snapshot
can include previously unreported work. Quick-lane token capture is not included.
A turn spanning midnight is attributed to its completion day's log, just like
exchanges. Live files are read best effort; truncated/invalid records are skipped
and counted. P90 uses nearest rank; missing latencies do not become zero.

## Validation

`~/.local/share/martin/venv/bin/python tests/usage_check.py`:

```text
Ran 3 tests in 0.044s

OK
```

Tests execute the actual brain class AST against fake stream transports, plus
fixture aggregation/privacy/counter tests. Python 3.12 compileall and
`git diff --check` passed. The CLI was run from this worktree with the venv:
`python -m martin.cli usage week`; the installed launcher hardcodes the main
checkout and was not used. `--show` wrote `/tmp/martin-usage-dj386zo_.json` without
calling the daemon. Its JSON is also saved as `docs/usage-dashboard.json` for review.

Real read-only weekly output on 2026-09-30:

```text
MARTIN usage · 2026-09-24 → 2026-09-30
216 requests · voice 0 · typed 0 · internal 0 · unknown 216
Recorded brain failures unknown · interrupted unknown · request timeouts unknown (0/216 observed)

Routes
  Route         Requests  Median  P90     Timed
  brain         196       9.27s   54.45s  196
  quick         8         1.94s   2.57s   8
  brain-switch  6         0.00s   0.00s   6
  local         5         0.00s   0.01s   5
  fast          1         0.06s   0.06s   1

Brain turns
  No recorded data

Top tools (transcript calls)
  Tool         Calls
  Shell        197
  Bash         51
  webSearch    14
  fileChange   6
  Write        5
  mcpToolCall  5
  ToolSearch   2
  WebSearch    1

Slowest requests
  Time                 Route  Latency
  2026-09-28T04:07:37  brain  443.91s
  2026-09-28T23:09:10  brain  360.06s
  2026-09-29T16:54:00  brain  349.30s
  2026-09-28T04:14:00  brain  263.89s
  2026-09-28T22:16:40  brain  197.37s

Daily requests: 09-24 0 · 09-25 0 · 09-26 0 · 09-27 0 · 09-28 160 · 09-29 22 · 09-30 34
Missing telemetry is unknown, not zero. Historical failures/source cannot be inferred.
USD = reported cost, not a bill; quick-lane tokens are not captured.
Cache reads are separate Claude input, but included in Codex input. P90: nearest rank.
```
