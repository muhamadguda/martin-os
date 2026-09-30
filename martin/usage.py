"""Local usage accounting and a payload-free dashboard; no daemon or network needed.

collect(period, root, today) reads day logs and transcripts, render(report) formats
text, artifact(report) returns ordinary artifact JSON. Periods are today, trailing
7 days, and trailing 30 days (inclusive, local dates). No config keys or packages.
Missing telemetry stays unknown: costs are reported USD, never estimated bills.
TurnCapture is the worker-thread hook: one best-effort numeric event per ask.
Codex total counters are differenced across turns; cache reads are part of input.
Claude usage is per result; total_cost_usd is cumulative within its process.
"""

import json
import math
import re
import statistics
import tempfile
import time
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0 else None


class TurnCapture:
    """Retain only accounting fields. finish must run in the ask's finally block."""
    def __init__(self, brain, model, baseline=None):
        self.started = time.monotonic()
        self.baseline = baseline or {}
        self.total = dict(self.baseline)
        self.event = dict(event="usage", brain=brain, model=model or "unknown",
                          tokens={}, cost_usd=None, turns=None, tool_count=0)

    def claude(self, result):
        usage = result.get("usage") or {}
        self.event["tokens"] = {k: number(usage.get(k)) for k in (
            "input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")}
        cost = number(result.get("total_cost_usd"))
        if cost is not None:
            self.event["cost_usd"] = max(0, cost - self.baseline.get("cost", 0))
            self.total["cost"] = cost
        self.event["turns"] = number(result.get("num_turns"))
        self.event["duration_ms"] = number(result.get("duration_ms"))

    def codex(self, params):
        usage = (params.get("tokenUsage") or {}).get("total") or {}
        fields = {"inputTokens": "input_tokens", "outputTokens": "output_tokens",
                  "cachedInputTokens": "cache_read_input_tokens",
                  "cacheWriteInputTokens": "cache_creation_input_tokens",
                  "reasoningOutputTokens": "reasoning_output_tokens"}
        for source, target in fields.items():
            value = number(usage.get(source))
            if value is not None:
                self.total[source] = value
                self.event["tokens"][target] = max(0, value - self.baseline.get(source, 0))
        self.event["turns"] = 1

    def finish(self, write, error=None):
        self.event["status"] = ("interrupted" if type(error).__name__ == "Interrupted" else
                                "failed" if error else "success")
        if self.event.get("duration_ms") is None:
            self.event["duration_ms"] = round((time.monotonic() - self.started) * 1000)
        try:
            write(self.event)
        except Exception:
            pass  # Observability must never break the user's answer (e.g. disk full).


def _rows(directory, start, end, issues):
    for path in sorted(Path(directory).glob("*.jsonl")):
        try:
            day = date.fromisoformat(path.stem)
        except ValueError:
            continue
        if not start <= day <= end:
            continue
        try:
            with path.open(encoding="utf-8", errors="replace") as stream:
                for line in stream:
                    try:
                        row = json.loads(line)
                        if not isinstance(row, dict):
                            raise ValueError()
                    except ValueError:
                        issues["malformed"] += 1
                        continue
                    yield day.isoformat(), row
        except OSError:
            issues["unreadable"] += 1


def _label(value):
    # Never echo arbitrary transcript strings or terminal escape sequences.
    return value if isinstance(value, str) and re.fullmatch(r"[\w./-]{1,100}", value) else "unknown"


def collect(period="today", root=None, today=None):
    """Read logs without retaining prompts, replies, tool arguments or results."""
    end = today or date.today()
    start = end - timedelta(days={"today": 1, "week": 7, "month": 30}[period] - 1)
    root = Path(root) if root is not None else Path.home() / "Martin/logs"
    issues, sources, tools, outcomes = Counter(), Counter(), Counter(), Counter()
    daily = Counter({(start + timedelta(days=n)).isoformat(): 0 for n in range((end-start).days + 1)})
    routes, brains, slow = defaultdict(list), {}, []
    requests = Counter()
    for day, row in _rows(root, start, end, issues):
        if row.get("event") == "usage":
            brain = _label(row.get("brain"))
            b = brains.setdefault(brain, {"records": 0, "tokens": Counter(), "token_records": 0,
                                          "cost": 0, "cost_records": 0, "tools": 0})
            b["records"] += 1
            tokens = row.get("tokens")
            if isinstance(tokens, dict):
                valid = {k: v for k, v in tokens.items() if k in (
                    "input_tokens", "output_tokens", "cache_read_input_tokens",
                    "cache_creation_input_tokens", "reasoning_output_tokens") and number(v) is not None}
                b["tokens"].update(valid)
                b["token_records"] += bool(valid)
            cost = number(row.get("cost_usd"))
            if cost is not None:
                b["cost"] += cost
                b["cost_records"] += 1
            b["tools"] += number(row.get("tool_count")) or 0
            outcomes[_label(row.get("status"))] += 1
        elif not row.get("event") and "heard" in row and "route" in row:
            route = _label(row["route"])
            requests[route] += 1
            daily[day] += 1
            source = row.get("source")
            sources[source if source in ("voice", "typed", "internal") else "unknown"] += 1
            if isinstance(row.get("timed_out"), bool):
                outcomes["timeout_coverage"] += 1
            if row.get("timed_out") is True:
                outcomes["timeout_requests"] += 1
            latency = number(row.get("secs"))
            if latency is not None:
                routes[route].append(latency)
                ts = row.get("ts", "")
                stamp = ts[:19] if isinstance(ts, str) and re.fullmatch(r"[0-9T: .+\-]+", ts) else day
                slow.append({"ts": stamp, "route": route, "secs": latency})
    for _, row in _rows(root / "transcripts", start, end, issues):
        if row.get("kind") == "tool":
            text = row.get("text")
            if isinstance(text, str):
                name = "Shell" if text.startswith("$ ") else _label(text.split(":", 1)[0])
                tools[name] += 1
    latency = {}
    for route, count in requests.items():
        values = sorted(routes[route])
        latency[route] = dict(count=count, samples=len(values),
                              median=statistics.median(values) if values else None,
                              p90=values[math.ceil(.9 * len(values))-1] if values else None)
    return dict(period=period, start=str(start), end=str(end), requests=sum(requests.values()),
                routes=latency, daily=dict(daily), sources=dict(sources), brains=brains,
                tools=dict(tools.most_common(8)), slowest=sorted(slow, key=lambda r: r["secs"], reverse=True)[:5],
                outcomes=dict(outcomes), issues=dict(issues))


def _seconds(value):
    return "—" if value is None else f"{value:.2f}s"


def _tables(report):
    routes = [[r, str(v["count"]), _seconds(v["median"]), _seconds(v["p90"]), str(v["samples"])]
              for r, v in sorted(report["routes"].items(), key=lambda item: -item[1]["count"])]
    brains = []
    for name, b in sorted(report["brains"].items()):
        t = b["tokens"]
        brains.append([name, str(b["records"]),
                       str(t.get("input_tokens", "—")), str(t.get("output_tokens", "—")),
                       str(t.get("cache_read_input_tokens", "—")), str(t.get("cache_creation_input_tokens", "—")),
                       f"${b['cost']:.4f}" if b["cost_records"] else "unknown",
                       f"{b['token_records']}/{b['records']}", f"{b['cost_records']}/{b['records']}"])
    return [("Routes", ["Route", "Requests", "Median", "P90", "Timed"], routes),
            ("Brain turns", ["Brain", "Turns", "Input", "Output", "Cache read", "Cache write", "USD", "Tokens known", "Cost known"], brains),
            ("Top tools (transcript calls)", ["Tool", "Calls"], [[k, str(v)] for k,v in report["tools"].items()]),
            ("Slowest requests", ["Time", "Route", "Latency"], [[r["ts"], r["route"], _seconds(r["secs"])] for r in report["slowest"]])]


def _overview(r):
    s, o = r["sources"], r["outcomes"]
    failures = str(o.get("failed", 0)) if r["brains"] else "unknown"
    interrupted = str(o.get("interrupted", 0)) if r["brains"] else "unknown"
    timeouts = str(o.get("timeout_requests", 0)) if o.get("timeout_coverage") else "unknown"
    return (f"{r['requests']} requests · voice {s.get('voice', 0)} · typed {s.get('typed', 0)} · "
            f"internal {s.get('internal', 0)} · unknown {s.get('unknown', 0)}\n"
            f"Recorded brain failures {failures} · interrupted {interrupted} · "
            f"request timeouts {timeouts} ({o.get('timeout_coverage', 0)}/{r['requests']} observed)")


NOTE = ("Missing telemetry is unknown, not zero. Historical failures/source cannot be inferred.\n"
        "USD = reported cost, not a bill; quick-lane tokens are not captured.\n"
        "Cache reads are separate Claude input, but included in Codex input. P90: nearest rank.")


def render(report):
    lines = [f"MARTIN usage · {report['start']} → {report['end']}", _overview(report)]
    for title, headers, rows in _tables(report):
        lines.extend(["", title])
        if not rows:
            lines.append("  No recorded data")
            continue
        widths = [max(len(str(row[i])) for row in [headers, *rows]) for i in range(len(headers))]
        lines.extend("  " + "  ".join(str(v).ljust(w) for v, w in zip(row, widths)).rstrip() for row in [headers, *rows])
    lines.extend(["", "Daily requests: " + " · ".join(f"{d[5:]} {n}" for d,n in report["daily"].items()), NOTE])
    if report["issues"]:
        lines.append(f"Skipped data: {report['issues']}")
    return "\n".join(lines)


def artifact(report):
    """Return JSON for `martin artifact show`; never contacts the daemon."""
    blocks = [{"type": "text", "text": _overview(report)},
              {"type": "chart", "kind": "bar", "title": "Requests per day", "unit": "requests",
               "labels": list(report["daily"]), "series": [{"name": "Requests", "values": list(report["daily"].values())}]}]
    for title, columns, rows in _tables(report):
        blocks.append({"type": "text", "text": title})
        blocks.append({"type": "table", "columns": columns, "rows": rows})
    blocks.append({"type": "text", "text": NOTE + (f"\nSkipped data: {report['issues']}" if report['issues'] else "")})
    return {"title": "MARTIN usage", "subtitle": f"{report['start']} → {report['end']}", "blocks": blocks}


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(prog="martin usage")
    parser.add_argument("period", nargs="?", choices=("today", "week", "month"), default="today")
    parser.add_argument("--show", action="store_true", help="write dashboard JSON and print its path (does not display)")
    args = parser.parse_args(argv)
    report = collect(args.period)
    if args.show:
        with tempfile.NamedTemporaryFile(mode="w", prefix="martin-usage-", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(artifact(report), f, ensure_ascii=False, indent=2)
        print(f.name)
    else:
        print(render(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
