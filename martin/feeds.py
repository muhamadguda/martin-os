"""Martifacts that keep themselves up to date while they are on screen, without the brain.

A chart, stats or progress block may carry a feed:

  {"type": "chart", "key": "pc", "title": "Processor", "feed": {"system": ["cpu", "memory"]}}
  {"type": "stats", "key": "btc", "feed": {"url": "https://api.example.com/spot", "values": {"Bitcoin": "data.amount"}, "every": 30}}

system: cpu, memory, disk (per cent), download, upload (MB/s); one block takes one unit.
url:    a public https address that answers with JSON; `values` names what to take from it, as a dotted
        path ("rates.EGP", "0.price"). Only numbers ever leave the answer, so a page cannot put words on screen.
A chart gets a point per reading (`keep` of them, 60 by default), stats and progress show the latest one.
Feeds stop when the Martifact is closed or another one takes its place, and rest while the PC is locked.
"""

import copy
import ipaddress
import json
import math
import socket
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

SYSTEM = {"cpu": ("Processor", "%"), "memory": ("Memory", "%"), "disk": ("Disk", "%"),
          "download": ("Download", " MB/s"), "upload": ("Upload", " MB/s")}
KINDS = ("chart", "stats", "progress")


def every(feed: dict) -> float:
    """Seconds between readings: a second for this PC, at least five for somebody else's server."""
    least, usual = (5.0, 30.0) if feed.get("url") else (1.0, 1.0)
    try:
        return min(max(float(feed.get("every") or usual), least), 3600.0)
    except (TypeError, ValueError):
        return usual


def _public(url: str) -> str:
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname:
        raise ValueError("a feed needs an https address")
    for info in socket.getaddrinfo(u.hostname, u.port or 443, type=socket.SOCK_STREAM):
        if not ipaddress.ip_address(info[4][0].split("%")[0]).is_global:
            raise ValueError(f"{u.hostname} is not on the public internet")
    return url


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, _public(newurl))


def number(v) -> float:
    if isinstance(v, bool):
        raise ValueError("not a number")
    n = float(v.replace(",", "") if isinstance(v, str) else v)
    if not math.isfinite(n):
        raise ValueError("not a number")
    return n


def pick(data, path: str) -> float:
    for part in [p for p in str(path).split(".") if p]:
        data = data[int(part)] if isinstance(data, list) else data[part]
    return number(data)


def fetch(url: str, values: dict) -> dict:
    req = urllib.request.Request(_public(url), headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urllib.request.build_opener(_Redirects()).open(req, timeout=10) as r:
        data = json.loads(r.read(2_000_000))
    return {str(name)[:60]: pick(data, path) for name, path in list(values.items())[:4]}


class System:
    """This PC, measured since the last reading."""

    def __init__(self):
        import psutil
        self.ps = psutil
        psutil.cpu_percent(None)
        self.net, self.at = psutil.net_io_counters(), time.monotonic()

    def read(self, names) -> dict:
        from pathlib import Path
        net, at = self.ps.net_io_counters(), time.monotonic()
        took = max(at - self.at, 0.05)
        get = {"cpu": lambda: self.ps.cpu_percent(None),
               "memory": lambda: self.ps.virtual_memory().percent,
               "disk": lambda: self.ps.disk_usage(Path.home().anchor).percent,
               "download": lambda: round((net.bytes_recv - self.net.bytes_recv) / took / 1e6, 2),
               "upload": lambda: round((net.bytes_sent - self.net.bytes_sent) / took / 1e6, 2)}
        self.net, self.at = net, at
        return {SYSTEM[n][0]: max(0.0, get[n]()) for n in names}


def check(block: dict):
    """Says what is wrong with a block's feed, before it goes on screen."""
    feed = block.get("feed")
    if feed is None:
        return
    if not isinstance(feed, dict) or block.get("type") not in KINDS:
        raise ValueError("a feed belongs in a chart, stats or progress block")
    if feed.get("url"):
        if not str(feed["url"]).startswith("https://") or not isinstance(feed.get("values"), dict) or not feed["values"]:
            raise ValueError('a web feed needs an https "url" and "values": {"Name": "path.in.the.json"}')
        return
    names = [feed["system"]] if isinstance(feed.get("system"), str) else feed.get("system")
    if not names or not isinstance(names, list) or any(n not in SYSTEM for n in names):
        raise ValueError(f"a system feed takes: {', '.join(SYSTEM)}")
    if len({SYSTEM[n][1] for n in names}) > 1:
        raise ValueError("per cent and MB/s don't share a scale: make two blocks")
    feed["system"] = names[:4]
    unit = SYSTEM[names[0]][1]
    if unit == "%":
        block.setdefault("max", 100)
    block.setdefault("unit", unit)
    if block["type"] == "chart":
        block.setdefault("kind", "line")


def add_point(block: dict, label: str, values: dict, keep: int = 60) -> dict:
    """A copy of the chart with one more point; series that got no value repeat their last one."""
    b = copy.deepcopy(block)
    labels, series = b.setdefault("labels", []), b.setdefault("series", [])
    for name in values:
        if name not in [s.get("name") for s in series]:
            series.append({"name": name, "values": [values[name]] * len(labels)})
    labels.append(label)
    for s in series:
        old = s.setdefault("values", [])
        old.append(values.get(s.get("name"), old[-1] if old else 0))
        s["values"] = old[-keep:]
    b["labels"] = labels[-keep:]
    return b


def _say(v: float) -> str:
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:,.2f}".rstrip("0").rstrip(".") if v % 1 else f"{v:.0f}"


def with_unit(v, unit) -> str:
    """-$5, 40%, 12 km"""
    u, s = str(unit or "").strip(), v if isinstance(v, str) else _say(v)
    if u in ("$", "€", "£"):
        return f"-{u}{s[1:]}" if s.startswith("-") else u + s
    return f"{s} {u}" if u[:1].isalpha() and u != "x" else s + u


def apply(block: dict, values: dict) -> dict:
    """The block with a new reading in it."""
    feed = block["feed"]
    if block["type"] == "chart":
        try:
            keep = min(max(int(feed.get("keep") or 60), 2), 240)
        except (TypeError, ValueError):
            keep = 60
        return add_point(block, time.strftime("%H:%M:%S" if every(feed) < 60 else "%H:%M"), values, keep)
    b = copy.deepcopy(block)
    items, unit = b.setdefault("items", []), str(b.get("unit") or "")
    for name, v in values.items():
        it = next((i for i in items if i.get("label") == name), None)
        if it is None:
            items.append(it := {"label": name})
        if b["type"] == "progress":
            it.update(value=v, max=b.get("max", 100), text=with_unit(v, unit))
            continue
        first = it.setdefault("first", v)
        it["value"] = with_unit(v, unit)
        if first and v != first:
            it["delta"] = f"{(v - first) / abs(first) * 100:+.2f}%"
        else:
            it.pop("delta", None)
    return b


class Feeds:
    """Runs the feeds of the Martifact that is on screen. `m` is the daemon."""

    def __init__(self, m):
        self.m, self.lock, self.running = m, threading.RLock(), {}

    def adopt(self, art: dict | None) -> dict | None:
        """Called with what is about to be shown: keeps the readings it already has and starts what is new."""
        with self.lock:
            now = self.m.artifact if art and self.m.artifact and self.m.artifact.get("id") == art["id"] else None
            wanted = {}
            for i, b in enumerate((art or {}).get("blocks", [])):
                if b.get("feed"):
                    key = (art["id"], str(b.get("key") or i), json.dumps([b["type"], b["feed"]], sort_keys=True))
                    wanted[key] = i
                    old = next((o for o in (now or {}).get("blocks", []) if key in self.running and o.get("live_key") == key[1]
                                and o.get("feed") == b["feed"] and o["type"] == b["type"]), None)
                    art["blocks"][i] = {**b, **{k: old[k] for k in ("labels", "series", "items") if k in (old or {})}, "live_key": key[1]}
            for key in [k for k in self.running if k not in wanted]:
                self.running.pop(key).set()
            for key in wanted:
                if key not in self.running:
                    stop = self.running[key] = threading.Event()
                    threading.Thread(target=self._run, args=(key, art["blocks"][wanted[key]], stop), daemon=True).start()
            if wanted:
                art["live"], art["status"] = True, art.get("status") or "Live"
            return art

    def _run(self, key, block, stop):
        feed = block["feed"]
        system = None if feed.get("url") else System()
        stop.wait(0.3)
        while not stop.is_set():
            if not self.m.locked():
                try:
                    self._put(key, fetch(feed["url"], feed["values"]) if feed.get("url") else system.read(feed["system"]), stop)
                except Exception as e:
                    if isinstance(e, (KeyError, IndexError, TypeError)):
                        why = "the answer has no such number"
                    else:
                        why = f"HTTP {e.code}" if isinstance(e, urllib.error.HTTPError) else "no answer" if isinstance(e, OSError) else str(e)
                    host = urlsplit(feed.get("url") or "").hostname or "this PC"
                    self._put(key, None, stop, f"Can't read {host}: {why}. Trying again.")
            stop.wait(every(feed))

    def _put(self, key, values, stop, status="Live"):
        with self.lock:
            art = self.m.artifact
            if stop.is_set() or not art or art.get("id") != key[0]:
                return
            blocks = [apply(b, values) if values and b.get("live_key") == key[1] and b.get("feed") else b for b in art["blocks"]]
            # What the brain says about its work goes before "Live".
            said = art.get("status") or ""
            mine = said == "Live" or said.startswith("Can't read ")
            self.m.artifact = art = dict(art, blocks=blocks, status=status if mine else said)
            self.m.push({"type": "artifact", "artifact": art, "choice": self.m.choice})
