"""A practice run: MARTIN goes through a job and shows what would happen, without doing any of it.

  martin practice "<title>" "<instructions>"

It is a background job with the policy "practice" (job_boundaries.py): reading works as usual, and everything that would
change, send or start something is written down and turned back with "practice: assume it worked and go on". The result is
the list of those steps. Running it for real is a new, ordinary job, so its own questions are asked then.
"""
from __future__ import annotations

import json
import time

RULES = """This is a PRACTICE RUN. Work out and go through every step as if it were real. Anything that would change something is
caught and written down for the user; the answer you get then says so: treat it as if it had worked and go on with the next
step. Don't look for another way to do a caught step. Read as much as you need, so that the steps and figures are the real ones.
Your last message: one or two plain sentences on what would happen, and what could go wrong."""
CAUGHT = "Practice run: written down, not done. Treat it as if it had worked, and go on with the next step."


def note(job, tool: str, inp: dict) -> str:
    from martin import record
    with open(job.dir / "practice.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": time.time(), "what": record.what(tool, inp)}, ensure_ascii=False) + "\n")
    return CAUGHT


def steps(job) -> list[str]:
    from martin import record
    return [r["what"] for r in record.lines(job.dir / "practice.jsonl")]


def result(job) -> dict:
    all_ = steps(job)
    list_ = {"type": "steps", "items": [{"title": s} for s in all_[:40]]} if all_ else \
        {"type": "callout", "tone": "good", "title": "It would change nothing", "text": "Every step only read something."}
    more = [{"type": "text", "text": f"And {len(all_) - 40} more."}] if len(all_) > 40 else []
    return {"title": job.title, "subtitle": "Practice run: nothing was changed", "blocks": [
        {"type": "text", "text": job.summary or "The practice run is finished."}, list_, *more,
        {"type": "options", "prompt": "Run it for real?", "items": [{"title": "Run it for real", "subtitle": job.title}, {"title": "Leave it"}]}]}


def call(m, cmd):
    text = str(cmd.get("instructions", "")).strip()
    if not text:
        raise ValueError("A practice run needs instructions.")
    j = m.jobs.start(str(cmd.get("title") or "Practice run"), text, policy="practice", connectors=True)
    return {"text": f"Practising: {j['title']}. Nothing will be changed.", "id": j["id"]}


def cli(rest):
    from martin import abilities
    if len(rest) < 2:
        print(__doc__.strip())
        return 2
    return abilities.ask_cli("practice", title=rest[0], instructions=" ".join(rest[1:]))
