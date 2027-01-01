#!/usr/bin/env python3
"""steerwright: drive every project to done, tabled or abandoned. Stdlib only.

Registry: ~/.steerwright/projects.json (STEERWRIGHT_HOME moves it). Read-only over askwright, chainwright and
grindwright state: this script never writes their files.

  sw.py discover [--root DIR ...] [--apply]   propose registry entries from sibling state (askwright projects,
                                              chain ledgers, grind states, ai-docs/HANDOFF.md); --apply adds them
  sw.py add NAME --path DIR [--kind K] [--goal G] [--done-when D] [--target YYYY-MM-DD]   register a project
  sw.py set NAME [--goal G] [--done-when D] [--target YYYY-MM-DD|none] [--kind K] [--path DIR]   change what `add` recorded
  sw.py status [NAME] [--json] [--all]        portfolio or one project: health, activity, open asks, flow
  sw.py item NAME add TITLE | done ID | drop ID   steerwright's own remaining-items list (for projects with no grind ledger)
  sw.py forecast NAME [--trials 10000]        Monte Carlo finish range from past throughput (50/85/95 %)
  sw.py review NAME [--weeks N] [--no-serve]  weekly review: progress, stalls, next actions, keep/table/abandon check
                                              written as an askwright set under ~/.steerwright/reviews and served
  sw.py apply-review [NAME]                   carry out answered weekly reviews: keep, table, abandon or done
  sw.py milestone NAME add|done|drop TITLE [--date YYYY-MM-DD]   milestones of a project
  sw.py risk NAME add|close TEXT [--likelihood L] [--impact I] [--plan P]   risks of a project
  sw.py table NAME [--revisit YYYY-MM-DD] [--wake TEXT]   put a project aside (no --revisit: indefinitely)
  sw.py park NAME --lot LOT [--note TEXT]   parking lot: finished-enough work you may pick up again
  sw.py traffic [PATH|--off]   show a repo-traffic dashboard.html at /traffic
  sw.py abandon NAME --why TEXT [--keep TEXT]  close a project with a short post-mortem
  sw.py done NAME [--note TEXT]               close a finished project
  sw.py activate NAME                         take a tabled, parked or closed project up again
  sw.py rename NAME NEW                       new name and key; the old name still finds its askwright sets
  sw.py wip [N]                               show or set the WIP limit on active projects (default 8)
  sw.py stall [WEEKS]                         show or set the stall rule for reviews (default 8 weeks)
  sw.py merge NAME... --into NAME             fold projects into one (a group counts once against the WIP limit)
  sw.py serve [--port P] [--own] [--detach] [--open]  pages inside askwright's server when installed, else its own
  sw.py inbox [--json] [--fresh] [--source S] [--metrics]  everything waiting on you across tools (read-only, cached 15 min)
  sw.py tidy [--json] [--all] [--only K]      dry run: leftover worktrees, branches, servers, scratch, each safe/ask/keep with why
  sw.py tidy --apply [--only K]              remove the safe ones (after the user's yes: tidy_apply_ok in config.json)
  sw.py up                                   start steerwright + askwright dashboard, build chain/grind indexes, open
  sw.py down                                 stop only the servers that up started
  sw.py shortcut                             put a file on the desktop that runs `sw.py up`
"""
import argparse
import html
import importlib
import json
import math
import os
import random
import re
import socket
import subprocess
import sys
import threading
import time
import types
import unicodedata
import urllib.parse
import urllib.request
import webbrowser
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "0.14.0"
STATUSES = ("active", "parked", "tabled", "abandoned", "done")
KINDS = ("software", "game", "film", "art", "music", "writing", "engineering", "other")
DEFAULT_PORT = 47630
DEFAULT_WIP = 8
STALL_WEEKS = 8
CACHE_TTL = 300
MIN_SAMPLES = 8  # weeks (or days) of history a forecast needs: the next one then lies in the range seen so far 7 times in 9
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "Library", "Temp", "obj", "bin", "Logs"}


# ---------- paths and io ----------

def home():
    return Path(os.environ.get("STEERWRIGHT_HOME") or Path.home() / ".steerwright")


def sib_home(name):
    env = {"askwright": "ASKWRIGHT_HOME", "chainwright": "CHAINWRIGHT_HOME", "grindwright": "GRINDWRIGHT_HOME"}[name]
    return Path(os.environ.get(env) or Path.home() / ("." + name))


def today():
    fixed = os.environ.get("STEERWRIGHT_TODAY")
    return date.fromisoformat(fixed) if fixed else date.today()


def now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def read_text(path, errors="strict"):
    """The text of a file that another program may have saved again: with a byte order mark, or as UTF-16."""
    raw = Path(path).read_bytes()
    return raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors)


def read_json(path, default=None):
    """For files that are only read, or that can be made again. The registry goes through load()."""
    try:
        return json.loads(read_text(path))
    except (OSError, ValueError):
        return default


def read_jsonl(path):
    out = []
    try:
        for line in read_text(path, "replace").split("\n"):
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def write_text(path, text, errors="strict"):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8", errors=errors)
    os.replace(tmp, path)


def write_json(path, data):
    write_text(path, json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def norm(p):
    return os.path.normcase(os.path.abspath(str(p))).rstrip("\\/")


def under(child, parent):
    c, p = norm(child), norm(parent)
    return c == p or c.startswith(p + os.sep)


def is_temp(p):
    return under(p, os.environ.get("TEMP") or os.environ.get("TMPDIR") or "/tmp")


def config():
    """~/.steerwright/config.json: what is personal to one person or machine. Every key is optional."""
    c = read_json(home() / "config.json", {})
    return c if isinstance(c, dict) else {}


def owner():
    """The name other tools write for the user ("- Sam: ...", "## Waiting on Sam", "#needs-sam"); "" when not set."""
    return str(config().get("owner") or "").strip()


def iso_date(text, flag):
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        sys.exit(f"{flag} needs a date as YYYY-MM-DD, not {text!r}")


def next_id(rows, prefix, width=0):
    """One above the highest number in use, so a merge or an odd file never hands out an id twice."""
    used = [int(m.group(1)) for m in (re.fullmatch(prefix + r"(\d+)", str(r.get("id") or "")) for r in rows) if m]
    return prefix + str(max(used, default=0) + 1).zfill(width)


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "project"


def parse_ts(text):
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
        return dt.replace(tzinfo=None) if dt.tzinfo is None else dt.astimezone().replace(tzinfo=None)
    except ValueError:
        m = re.match(r"(\d{4}-\d{2}-\d{2})", str(text))
        return datetime.fromisoformat(m.group(1)) if m else None


# ---------- registry ----------

def registry_path():
    return home() / "projects.json"


class Damaged(Exception):
    """The registry is there and cannot be used. Never an empty one instead: the next save would write it over the projects."""


def load():
    path = registry_path()
    try:
        data = json.loads(read_text(path))
        if not isinstance(data, dict) or not isinstance(data.get("projects", {}), dict):
            raise ValueError("it holds no register of projects")
        odd = [k for k, p in data.get("projects", {}).items() if not isinstance(p, dict)]
        if odd:
            raise ValueError(f"project {odd[0]!r} is not a record")
    except FileNotFoundError:
        data = {"steerwright": 1, "wip_limit": DEFAULT_WIP, "projects": {}}
    except (OSError, ValueError) as e:
        raise Damaged(f"cannot read {path}: {e}. Nothing was changed. Repair the file, or move it away to begin with an empty one.") from e
    data.setdefault("projects", {})
    data.setdefault("wip_limit", DEFAULT_WIP)
    data.setdefault("stall_weeks", STALL_WEEKS)
    return data


def save(data):
    write_json(registry_path(), data)


def get(data, name):
    key = slug(name)
    if key in data["projects"]:
        return key, data["projects"][key]
    for k, p in data["projects"].items():
        if p.get("name", "").lower() == name.lower():
            return k, p
    sys.exit(f"no project named {name!r}; sw.py status lists them")


def new_project(name, paths, kind="other", goal="", done_when="", target=None, sources=None):
    return {"name": name, "paths": [str(p) for p in paths], "kind": kind, "status": "active", "goal": goal,
            "done_when": done_when, "target": target, "revisit": None, "wake": "", "created": now_iso(),
            "updated": now_iso(), "sources": sources or {}, "history": [], "items": []}


def log_event(p, event, note=""):
    p.setdefault("history", []).append({"ts": now_iso(), "event": event, "note": note})
    p["updated"] = now_iso()


# ---------- sibling readers (read-only) ----------

def askwright_sets():
    """Every askwright set the inbox knows: (path, questions, answers)."""
    out = []
    for f in sorted((sib_home("askwright") / "sessions").glob("*.json")):
        rec = read_json(f, {}) or {}
        path = rec.get("path")
        if not path or not Path(path, "questions.json").exists():
            continue
        q = read_json(Path(path, "questions.json"), {}) or {}
        a = (read_json(Path(path, "answers.json"), {}) or {}).get("answers", {})
        out.append((path, q, a))
    return out


def askwright_projects():
    out = []
    for f in sorted((sib_home("askwright") / "projects").glob("*.json")):
        rec = read_json(f, None)
        if isinstance(rec, dict) and rec.get("name"):
            rec.setdefault("slug", f.stem)  # records name their slug by file name
            out.append(rec)
    return out


def open_questions(q, answers):
    """The questions of a set that wait on the person: open, on the page (a follow-up shows only after the answer
    that triggers it) and not answered in their current version. The same rule as askwright's own status."""
    qs = [x for x in q.get("questions") or [] if isinstance(x, dict)]
    by_id = {x.get("id"): x for x in qs}
    ans = lambda x: answers.get(x.get("id")) or {}
    answered = lambda x: ans(x).get("state") == "answered" and ans(x).get("q_rev") in (None, x.get("rev", 1))

    def shown(x, seen=()):
        cond = x.get("show_if")
        if not isinstance(cond, dict):
            return True
        trig = by_id.get(cond.get("question"))
        seen = (*seen, x.get("id"))
        if not trig or trig.get("id") in seen or not shown(trig, seen) or not answered(trig):
            return False
        want = cond.get("option") or []
        return bool(set(ans(trig).get("choices") or [ans(trig).get("choice")]) & set([want] if isinstance(want, str) else want))

    return [x for x in qs if x.get("status", "open") == "open" and shown(x) and not answered(x)]


def set_project_name(q):
    pr = q.get("project")
    return (pr.get("name") if isinstance(pr, dict) else pr) or ""


def chain_ledgers():
    runs = (read_json(sib_home("chainwright") / "runs.json", {}) or {}).get("runs", {})
    out = []
    for ledger, info in runs.items():
        if is_temp(ledger) or not Path(ledger).exists():
            continue
        out.append((ledger, read_json(ledger, {}) or {}, info))
    return out


def grind_states():
    seen, out = set(), []
    for row in read_jsonl(sib_home("grindwright") / "runs.jsonl"):
        st = row.get("state")
        if st and not is_temp(st) and Path(st).exists() and norm(st) not in seen:
            seen.add(norm(st))
            out.append(st)
    return out


def project_root(path):
    p = Path(path).resolve()
    for cand in [p] + list(p.parents):
        if (cand / ".git").exists() or (cand / "ai-docs").is_dir() and cand.name != "ai-docs":
            return cand
    return p


def scan_handoffs(roots, depth=3):
    found = []
    for root in roots:
        root = Path(root)
        if not root.is_dir():
            continue
        base = len(root.parts)
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
            if len(Path(dirpath).parts) - base >= depth:
                dirs[:] = []
            if Path(dirpath).name == "ai-docs" and "HANDOFF.md" in files:
                found.append(Path(dirpath).parent)
    return found


def git_identity(path):
    """Fold worktrees and side clones into one project: origin URL, else the shared git dir."""
    try:
        url = subprocess.run(["git", "-C", str(path), "config", "--get", "remote.origin.url"],
                             capture_output=True, text=True, timeout=10, **NO_WINDOW).stdout.strip()
        if url:
            return re.sub(r"(\.git)?/?$", "", url.lower())
        common = subprocess.run(["git", "-C", str(path), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, timeout=10, **NO_WINDOW).stdout.strip()
        return norm(Path(common).parent) if common else None
    except (OSError, subprocess.SubprocessError):
        return None


def is_side_copy(path):
    """Worktree or scratch clone folders by their usual names (_wt/x, x-wt-y, wt-x) or a .git file."""
    n = Path(path).name
    return Path(path).parent.name == "_wt" or "-wt-" in n or n.startswith("wt-") or (Path(path) / ".git").is_file()


KIND_WORDS = (("software", ("plugin",)), ("film", ("film", "video", "movie", "duel", "trailer")), ("music", ("music", "song", "album")),
              ("game", ("game", "unity", "roblox", "godot", "deck")), ("art", ("art", "arts", "sprite", "pixel")),
              ("writing", ("book", "story", "novel", "writing")), ("software", ("lib", "libs", "library", "app", "apps", "cli", "api")))


def guess_kind(text):
    """A first guess from the words of the name and path. Words of four letters and more also match longer forms
    (games, gamedev); short ones must match whole, or "chartwright" and "smart" would both be art."""
    words = re.findall(r"[a-z]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", text).lower())
    if any(w.endswith("wright") for w in words):  # this plugin family's naming
        return "software"
    for kind, keys in KIND_WORDS:
        if any(w == k or len(k) > 3 and w.startswith(k) for w in words for k in keys):
            return kind
    return "other"


# ---------- per-project gather ----------

NO_WINDOW = {"creationflags": 0x08000000} if os.name == "nt" else {}  # CREATE_NO_WINDOW: a detached server spawning git would otherwise open a console per call
# `git status` takes .git/index.lock only to save a refreshed index. A time limit that kills it leaves the lock behind, and
# tidy runs it over thousands of folders; so no git started from here takes a lock it does not need.
os.environ.setdefault("GIT_OPTIONAL_LOCKS", "0")


def git_dates(path, weeks=26):
    try:
        out = subprocess.run(["git", "-C", str(path), "log", f"--since={weeks} weeks ago", "--format=%cI"],
                             capture_output=True, text=True, timeout=20, **NO_WINDOW)
        return [d for d in (parse_ts(x) for x in out.stdout.split()) if d]
    except (OSError, subprocess.SubprocessError):
        return []


def log_dates(path):
    out = []
    log_dir = Path(path, "ai-docs", "log")
    events = sorted(log_dir.glob("*.md")) if log_dir.is_dir() else []
    for f in (Path(path, "ai-docs", "log.md"), Path(path, "log.md"), *events):
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in re.finditer(r"^(?:##\s*|-\s*)(\d{4}-\d{2}-\d{2})", text, re.M):
            out.append(datetime.fromisoformat(m.group(1)))
    return out


_CACHE = {}
_LOCK = threading.RLock()
_KEYLOCKS = {}


def _stamp(p):
    """Cheap fingerprint of a project's sources: mtimes of its paths' ai-docs, .git and the sibling homes."""
    parts = []
    for x in p.get("paths", []):
        for sub in ("", "ai-docs", "ai-docs/log", "ai-docs/log.md", "ai-docs/HANDOFF.md", ".git/HEAD", ".git/index", ".git/refs/heads"):
            q = Path(x, sub)
            try:
                parts.append(q.stat().st_mtime_ns)
            except OSError:
                parts.append(0)
    for sib in ("askwright", "chainwright", "grindwright"):
        try:
            parts.append(sib_home(sib).stat().st_mtime_ns)
        except OSError:
            parts.append(0)
    return (json.dumps(p.get("paths")), json.dumps(p.get("items", []), default=str), tuple(parts))


def gather(p, fresh=False):
    """Cached gather_raw: in-process for CACHE_TTL seconds while the source fingerprint is unchanged."""
    key = json.dumps([p.get("name"), p.get("paths")])
    with _LOCK:
        lock = _KEYLOCKS.setdefault(key, threading.Lock())
    with lock:  # one lock per project, so a page never waits on the warm thread gathering other projects
        st = _stamp(p)
        hit = _CACHE.get(key)
        if hit and not fresh and hit[0] == st and time.time() - hit[1] < CACHE_TTL:
            return hit[2]
        g = gather_raw(p)
        _CACHE[key] = (st, time.time(), g)
        return g


WARM = {"started": False, "done": False}  # the loading shell shows while the first warm pass runs


def warm_cache():
    """Fill and keep refreshing the gather cache so page loads stay fast."""
    WARM["started"] = True
    while True:
        try:
            for p in load()["projects"].values():
                gather(p)
        except Exception:
            pass
        WARM["done"] = True
        time.sleep(CACHE_TTL - 30)


def gather_raw(p):
    """Everything the pages and review need about one project, from disk. Never writes."""
    paths = [x for x in p.get("paths", []) if Path(x).exists()]
    names = {p.get("name", "").lower()} | {n.lower() for n in p.get("sources", {}).get("askwright", [])}
    g = {"asks_open": 0, "asks_answered": 0, "ask_sets": [], "chains": [], "grind": [], "prompts": [], "handoff": None,
         "activity": [], "items": []}
    # askwright
    for path, q, a in askwright_sets():
        if set_project_name(q).lower() not in names and not any(under(path, x) for x in paths):
            continue
        unanswered = open_questions(q, a)
        total = len(unanswered) + sum(1 for x in q.get("questions", []) if (a.get(x.get("id")) or {}).get("state") == "answered")
        g["asks_open"] += len(unanswered)
        g["asks_answered"] += total - len(unanswered)
        srv = read_json(Path(path, "server.json"), {}) or {}
        g["ask_sets"].append({"path": path, "title": q.get("title", Path(path).name), "open": len(unanswered),
                              "total": total, "url": srv.get("url"), "updated": q.get("updated")})
        for ans in a.values():
            d = parse_ts((ans or {}).get("updated"))
            if d:
                g["activity"].append(("ask", d))
    # chainwright
    for ledger, d, info in chain_ledgers():
        if not any(under(ledger, x) for x in paths) and (d.get("project") or "").lower() not in names:
            continue
        chains = d.get("chains", [])
        g["chains"].append({"ledger": ledger, "name": d.get("name") or Path(ledger).parent.name,
                            "running": sum(1 for c in chains if c.get("state") not in ("finished", "stopped", "done")),
                            "total": len(chains), "sessions": d.get("sessions_total", 0), "report": info.get("report")})
        g["activity"].append(("chain", datetime.fromtimestamp(Path(ledger).stat().st_mtime)))
    # grindwright
    for st in grind_states():
        if not any(under(st, x) for x in paths):
            continue
        ledger = read_jsonl(Path(st, "ledger.jsonl"))
        events = read_jsonl(Path(st, "events.jsonl"))
        by_state, by_lane = {}, {}
        for it in ledger:
            by_state[it.get("state", "?")] = by_state.get(it.get("state", "?"), 0) + 1
            lane = by_lane.setdefault(it.get("lane", "?"), {})
            lane[it.get("state", "?")] = lane.get(it.get("state", "?"), 0) + 1
        g["grind"].append({"state": st, "by_state": by_state, "by_lane": by_lane, "items": len(ledger)})
        claims = {}
        for e in events:
            d = parse_ts(e.get("ts"))
            if not d:
                continue
            if e.get("type") in ("add", "claim", "done", "drafted"):
                g["activity"].append(("grind", d))
            if e.get("type") == "claim" and e.get("id"):
                claims.setdefault(e["id"], d)
        for it in ledger:
            g["items"].append({"id": it.get("id"), "title": it.get("title", ""), "lane": it.get("lane", ""),
                               "created": parse_ts(it.get("created")), "started": claims.get(it.get("id")),
                               "done": parse_ts(it.get("finished") or (it.get("updated") if it.get("state") == "done" else None)),
                               "state": {"done": "done", "dropped": "dropped"}.get(it.get("state"),
                                         "doing" if it.get("id") in claims or it.get("state") in ("running", "drafted") else "todo")})
    # steerwright's own items
    for it in p.get("items", []):
        g["items"].append({"id": it["id"], "title": it["title"], "lane": "steer", "created": parse_ts(it.get("created")),
                           "started": None, "done": parse_ts(it.get("done")), "state": it.get("state", "todo")})
        g["activity"] += [("item", d) for d in (parse_ts(it.get(k)) for k in ("created", "done", "dropped_at")) if d]
    # continue prompts, handoff, git, log
    for x in paths:
        for pat in ("ai-docs/plans/*continue-prompt*.md", "ai-docs/plans/*next-session-prompt*.md"):
            for f in Path(x).glob(pat):
                g["prompts"].append({"path": str(f), "mtime": datetime.fromtimestamp(f.stat().st_mtime)})
        h = Path(x, "ai-docs", "HANDOFF.md")
        if h.exists() and not g["handoff"]:
            g["handoff"] = {"path": str(h), "mtime": datetime.fromtimestamp(h.stat().st_mtime),
                            "head": h.read_text(encoding="utf-8", errors="replace")[:1500]}
            g["activity"].append(("handoff", g["handoff"]["mtime"]))
        g["activity"] += [("git", d) for d in git_dates(x)]
        g["activity"] += [("log", d) for d in log_dates(x)]
    g["prompts"].sort(key=lambda r: r["mtime"], reverse=True)
    g["last"] = max((d for _, d in g["activity"]), default=None)
    g["idle_days"] = max(0, (datetime.combine(today(), datetime.min.time()) - g["last"]).days) if g["last"] else None
    return g


def health(p, g):
    if p.get("status") == "tabled":
        rv = p.get("revisit")
        if not rv:
            return ("tabled", "parked indefinitely")
        return ("wake", "revisit date reached") if date.fromisoformat(rv) <= today() else ("tabled", "parked")
    if p.get("status") == "parked":
        return ("parked", f"parking lot: {p.get('lot') or 'other'}")
    if p.get("status") in ("done", "abandoned"):
        return (p["status"], p["status"])
    idle = g["idle_days"]
    if idle is None:
        return ("red", "no activity found")
    if idle <= 7:
        return ("green", f"active {idle} d ago")
    if idle <= 21:
        return ("amber", f"quiet {idle} d")
    return ("red", f"stalled {idle} d")


# ---------- flow metrics ----------

def week_start(d):
    d = d.date() if isinstance(d, datetime) else d
    return d - timedelta(days=d.weekday())


def nearest_rank(xs, q):
    """The q-th percentile (whole number) of a sorted list: the smallest value that at least q % do not exceed."""
    return xs[max(0, -(-q * len(xs) // 100) - 1)] if xs else None


def flow(items, weeks=12):
    """Weekly burn-up, cumulative flow, throughput, cycle times and aging from item dates."""
    end = week_start(today())
    starts = [end - timedelta(weeks=i) for i in range(weeks - 1, -1, -1)]
    live = [i for i in items if i["state"] != "dropped" and i["created"]]
    rows = []
    for s in starts:
        t = datetime.combine(s + timedelta(days=7), datetime.min.time())
        scope = sum(1 for i in live if i["created"] < t)
        done = sum(1 for i in live if i["done"] and i["done"] < t)
        doing = sum(1 for i in live if i["created"] < t and not (i["done"] and i["done"] < t)
                    and i["started"] and i["started"] < t)
        thru = sum(1 for i in live if i["done"] and week_start(i["done"]) == s)
        rows.append({"week": s.isoformat(), "scope": scope, "done": done, "doing": doing,
                     "todo": scope - done - doing, "throughput": thru})
    cycles = sorted(((i["done"] - (i["started"] or i["created"])).total_seconds() / 86400)
                    for i in live if i["done"])
    def pct(q):
        v = nearest_rank(cycles, q)
        return None if v is None else round(v, 1)
    now = datetime.combine(today(), datetime.min.time()) + timedelta(days=1)
    aging = sorted(({"id": i["id"], "title": i["title"], "age": round((now - (i["started"] or i["created"])).total_seconds() / 86400, 1),
                     "state": i["state"]} for i in live if not i["done"]), key=lambda r: -r["age"])
    remaining = sum(1 for i in live if not i["done"])
    return {"weeks": rows, "cycle": {"n": len(cycles), "p50": pct(50), "p85": pct(85), "p95": pct(95)},
            "aging": aging, "remaining": remaining, "done": sum(1 for i in live if i["done"])}


def monte_carlo(sample, remaining, trials=10000, seed=None, period_days=7):
    """How long until `remaining` items are done, resampling finished counts per period (a week, or a day)."""
    if remaining <= 0:
        return {"remaining": 0, "note": "nothing left"}
    if not sample or sum(sample) == 0:
        return {"remaining": remaining, "note": "no throughput in the sample window; no forecast"}
    rng = random.Random(seed)
    cap = 3650 // period_days
    trials = min(trials, max(500, 2_000_000 * sum(sample) // (remaining * len(sample))))  # a slow project needs many draws per trial
    results = []
    for _ in range(trials):
        left, n = remaining, 0
        while left > 0 and n < cap:
            left -= rng.choice(sample)
            n += 1
        results.append(n)
    results.sort()
    out = {"remaining": remaining, "trials": trials}
    for q in (50, 85, 95):
        n = nearest_rank(results, q)
        days = n * period_days
        out[f"p{q}"] = {"weeks": n if period_days == 7 else round(days / 7, 1), "days": days,
                        "date": (today() + timedelta(days=days)).isoformat()}
        if n >= cap:
            out[f"p{q}"]["note"] = "ten years or more"
    return out


def forecast(items, remaining, weeks=12, trials=10000, seed=None):
    """monte_carlo on the project's own past: items finished per 7 days over the last `weeks`, or per day while there
    are fewer than MIN_SAMPLES full weeks. Periods end yesterday and begin with the first item, because today is not
    over and time before the project would count as periods in which nothing got done."""
    if remaining <= 0:
        return monte_carlo([], 0)
    live = [i for i in items if i["state"] != "dropped" and i["created"]]
    first = min((min(d.date() for d in (i["created"], i["started"], i["done"]) if d) for i in live), default=today())
    history = min((today() - first).days, weeks * 7)  # full days before today
    unit, size = ("week", 7) if history // 7 >= MIN_SAMPLES else ("day", 1)
    n = history // size
    if n < MIN_SAMPLES:
        return {"remaining": remaining, "note": f"only {history} full day{'' if history == 1 else 's'} of history; a forecast needs {MIN_SAMPLES}"}
    counts = [0] * n
    for i in live:
        k = ((today() - i["done"].date()).days - 1) // size if i["done"] else -1
        if 0 <= k < n:
            counts[k] += 1
    out = monte_carlo(counts, remaining, trials, seed, size)
    out["sample"] = {"unit": unit, "n": n, "finished": sum(counts), "from": (today() - timedelta(days=n * size)).isoformat(),
                     "to": (today() - timedelta(days=1)).isoformat()}
    return out


def forecast_text(mc):
    """One line for a page: the three dates with their confidence, what is left and what the odds rest on."""
    if "p50" not in mc:
        return mc.get("note", "")
    s = mc["sample"]
    return (" · ".join(f"{mc[k].get('note') or mc[k]['date']} ({k[1:]} %)" for k in ("p50", "p85", "p95"))
            + f", {mc['remaining']} items left (from {s['finished']} finished in the last {s['n']} {s['unit']}s)")


# ---------- review ----------

def review_findings(p, g, f, wip_over, stall_weeks=STALL_WEEKS):
    flags, guess = [], "keep"
    idle = g["idle_days"]
    if idle is None or idle >= stall_weeks * 7:
        if idle is None:
            flags.append(f"No activity on record (no git history, log or ledger) (kill criterion: {stall_weeks} weeks).")
        else:
            flags.append(f"No progress for {idle} days (kill criterion: {stall_weeks} weeks).")
        guess = "table"
    if p.get("target") and f["remaining"]:
        mc = forecast(g["items"], f["remaining"], seed=1)
        if "p85" in mc and mc["p85"]["date"] > p["target"]:
            flags.append(f"85 % forecast {mc['p85']['date']} is past the target {p['target']}.")
    if wip_over:
        flags.append("Active projects exceed the WIP limit; this one is among the quietest.")
        if guess == "keep":
            guess = "table"
    if not p.get("done_when"):
        flags.append("No definition of done recorded.")
    if g["asks_open"]:
        flags.append(f"{g['asks_open']} askwright questions are waiting on you.")
    return flags, guess


def plain(text):
    """A title without case and punctuation; + and # stay (C, C++ and C# are three things), and so do the marks of other scripts."""
    text = unicodedata.normalize("NFC", str(text)).casefold()
    return " ".join("".join(c if c.isalnum() or c in "+#" or unicodedata.category(c)[0] == "M" else " " for c in text).split())


def agreed_actions(g, p):
    """What the last review agreed on, each with what became of it: done, dropped, open, or unknown when no item has
    that title. An item finished before they were agreed on is not the one that was meant. Two items of one title: open wins.
    A title inside a longer action may be a part of it ("write the intro and record the voice"): that item can show the
    action open, never done. Only its id beside it ("s004: write the intro") is no more work."""
    since = parse_ts((p or {}).get("agreed"))
    out = []
    acts = (p or {}).get("next_actions") or []
    for act in [acts] if isinstance(acts, str) else acts if isinstance(acts, list) else []:
        words, found = f" {plain(act)} ", set()
        if words.startswith(" answer ") and re.fullmatch(r" answer \d+ open askwright question s ", words):
            continue  # a live count: next_actions writes today's one
        for i in g["items"]:
            title = plain(i.get("title") or "")
            if not title or not (words.strip() == title or (len(title.split()) > 2 and f" {title} " in words)):
                continue
            if i["state"] == "done" and since and i.get("done") and i["done"].date() < since.date():
                continue
            rest = words.replace(f" {title} ", " ", 1).split()
            if i["state"] in ("done", "dropped") and not all(re.fullmatch(r"#?[a-z]{0,4}\d+", w) for w in rest):
                continue
            found.add(i["state"] if i["state"] in ("done", "dropped") else "open")
        out.append((str(act), next((s for s in ("open", "done", "dropped") if s in found), "unknown")))
    return out


def agreed_doc(g, p):
    acts = agreed_actions(g, p)
    if not acts:
        return []
    when = str(p.get("agreed") or "")[:10]
    done = sum(s == "done" for _, s in acts)
    lines = [f"- {s if s != 'unknown' else 'done or not? no item has this title'}: {a}" for a, s in acts]
    return [{"type": "text", "text": f"Agreed last time{f' ({when})' if when else ''}, {done} of {len(acts)} known to be done:\n" + "\n".join(lines)}]


def next_actions(g, n=3, p=None):
    acts = [a for a, s in agreed_actions(g, p) if s in ("open", "unknown")]
    acts += [i["title"] for i in sorted((i for i in g["items"] if i["state"] == "doing"), key=lambda i: i["created"] or datetime.min)]
    acts += [i["title"] for i in g["items"] if i["state"] == "todo"]
    if g["asks_open"]:
        acts.insert(0, f"Answer {g['asks_open']} open askwright question(s)")
    if not acts and g["prompts"]:
        acts.append(f"Run the continue prompt {g['prompts'][0]['path']}")
    once = {}
    for a in acts:  # an agreed action is often the title of an open item
        if a:
            once.setdefault(plain(a) or a, a)
    return list(once.values())[:n]


def ask_script():
    cfg = read_json(home() / "config.json", {}) or {}
    cands = [cfg.get("ask_py")]
    inst = read_json(Path.home() / ".claude" / "plugins" / "installed_plugins.json", {}) or {}
    for key, recs in (inst.get("plugins") or {}).items():
        if key.startswith("askwright@"):
            for r in recs:
                cands.append(str(Path(r.get("installPath", ""), "skills", "askwright", "scripts", "ask.py")))
    cands.append(str(Path(__file__).resolve().parents[4] / "askwright" / "skills" / "askwright" / "scripts" / "ask.py"))
    return next((c for c in cands if c and Path(c).exists()), None)


def askwright_project(p):
    """(slug, dir) of the askwright project whose dirs hold one of this project's paths, else (None, None)."""
    paths = [Path(x).resolve() for x in p.get("paths", []) if x]
    best = (None, None)
    for rec in askwright_projects():
        for d in rec.get("dirs") or []:
            try:
                d = Path(d).resolve()
            except (OSError, ValueError):
                continue
            if any(d == x or d in x.parents or x in d.parents for x in paths) and re.fullmatch(r"[a-z0-9-]+", rec.get("slug") or ""):
                if best[1] is None or len(d.parts) > len(best[1].parts):
                    best = (rec["slug"], d)
    return best


def askwright_page_links(p):
    """Absolute links to the askwright project page and its grindwright page, only when the hub answers."""
    slug, d = askwright_project(p)
    srv = read_json(sib_home("askwright") / "dashboard" / "server.json", {}) or {}
    if not slug or not srv.get("url") or not port_open(srv.get("port")):
        return ""
    u = urllib.parse.urlsplit(srv["url"])
    base = f"{u.scheme}://{u.netloc}"
    out = [f'<a href="{esc(base)}/projects/{esc(slug)}">askwright project page</a>']
    if (d / "ai-docs" / "grind" / "profile.json").exists():
        out.append(f'<a href="{esc(base)}/grind/{esc(slug)}/">grindwright page</a>')
    return " · ".join(out)


def who_is_running(p):
    """askwright's who-is-running rows for the project's paths, as HTML; says so in words when it cannot tell."""
    ask = ask_script()
    paths = [x for x in p.get("paths", []) if x]
    if not ask:
        return "<p class='mut'>askwright is not installed, so steerwright cannot tell who is running here. Do not assume nobody is.</p>"
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("askwright_agents_for_steer", Path(ask).parent / "agents.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        data = mod.collect(paths)
    except Exception as e:  # a failed read must never look like an empty list
        return f"<p class='mut'>Could not check who is running ({esc(e)}). Do not assume nobody is.</p>"
    rows = ""
    for r in data.get("rows", []):
        what = "; ".join(f"{c.get('id')} {c.get('title')}" for c in r.get("claims", [])) or r.get("title") or r.get("name") or "(no claimed task)"
        subs = ", ".join(a.get("description") or a.get("id", "") for a in r.get("subagents", []))
        rows += (f"<tr><td><b>{esc(r.get('status'))}</b></td><td>{esc(what)}" + (f"<br><span class='mut'>subagents: {esc(subs)}</span>" if subs else "")
                 + f"</td><td>{esc(r.get('branch') or '')}<br><span class='mut'>{esc(r.get('worktree') or r.get('cwd') or '')}</span></td>"
                 f"<td class='mut'>{esc('; '.join(r.get('evidence', [])))}</td></tr>")
    body = (f"<table><tr><th>Status</th><th>Working on</th><th>Where</th><th>How it is known</th></tr>{rows}</table>" if rows
            else "<p class='mut'>No agent session seen in this project's folders.</p>")
    probs = "".join(f"<p class='mut'>Could not read: {esc(x)}</p>" for x in data.get("problems", []))
    return f"<p class='mut'>Built {esc(data.get('built'))}.</p>{body}{probs}"


def mark_consumed(s, note):
    """Tell askwright the answers were used, so its sweep and week warning stop listing the set."""
    ask = ask_script()
    if not ask:
        return False
    try:
        r = subprocess.run([sys.executable, ask, "consume", str(s), "--note", note], capture_output=True, text=True, timeout=60)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def review_docs(g):
    """The project's own documents, shown in the review so the person can judge next actions without opening files."""
    out = []
    if g.get("handoff"):
        out.append({"type": "text", "text": f"HANDOFF ({g['handoff']['mtime']:%Y-%m-%d}):\n" + g["handoff"]["head"][:2500]})
    for pr in (g.get("prompts") or [])[:1]:
        try:
            body = Path(pr["path"]).read_text(encoding="utf-8", errors="replace")[:2500]
        except OSError:
            continue
        out.append({"type": "text", "text": f"Continue prompt {pr['path']}:\n" + body})
    return out


def waiting_doc(key):
    try:
        return [sibling_module("inbox").review_summary(key)]
    except Exception as e:  # a review never fails on the inbox
        return [{"type": "text", "text": f"Waiting on you: unavailable ({str(e)[:200]})"}]


def build_review_set(key, p, g, f, flags, guess, acts):
    stamp = today().isoformat()
    sid = f"steer-{key}-{stamp}"
    facts = [f"Last activity: {g['last']:%Y-%m-%d} ({g['idle_days']} d ago)" if g["last"] else "No activity found",
             f"Items: {f['done']} done, {f['remaining']} remaining",
             f"Throughput last 4 weeks: {sum(w['throughput'] for w in f['weeks'][-4:])}"]
    why = "Keeps the portfolio honest: a project is either moving, parked on purpose with a wake condition, or closed."
    about = (f"This is the weekly review of {p['name']}, a project that is {p['status']} in your registry. Findings, facts and the project's own notes stand on the "
             "first question. Your answers go into the registry; nothing in the project's files changes.")
    q = {"askwright": 1, "id": sid, "title": f"Weekly review: {p['name']}", "project": {"name": p["name"], "path": (p.get("paths") or [""])[0]},
         "asked_by": f"steerwright review, {stamp}", "context": p.get("goal") or "",
         "questions": [
             {"id": "decision", "kind": "choice", "title": "Keep, table or abandon",
              "question": f"What should happen to {p['name']} now?", "why": why,
              "one_pager": [{"type": "text", "text": "Findings:\n- " + "\n- ".join(flags or ["No kill criterion met."])},
                            {"type": "text", "text": "Facts:\n- " + "\n- ".join(facts)}] + agreed_doc(g, p) + review_docs(g) + waiting_doc(key),
              "options": [{"id": "keep", "label": "Keep going", "consequence": "Stays active; next actions below."},
                          {"id": "table", "label": "Table it", "consequence": "Parked with a revisit date and wake condition."},
                          {"id": "shelve", "label": "Table indefinitely", "consequence": "Parked with no date; it never wakes on its own, only when you reactivate it."},
                          {"id": "abandon", "label": "Abandon it", "consequence": "Closed with a short post-mortem."},
                          {"id": "done", "label": "It is done", "consequence": "Closed as done."}],
              "guess": {"option": guess, "why": "; ".join(flags) or "moving, no criterion met", "confidence": "low"}},
             {"id": "next", "kind": "text", "title": "Next three actions",
              "question": "Are these the right next three actions, and if not, what are?", "why": "They become the project's next actions.",
              "hint": " | ".join(acts) or "none found", "guess": {"text": "; ".join(acts) or "none", "why": "from in-progress and ready work", "confidence": "low"},
              "show_if": {"question": "decision", "option": ["keep"]}},
             {"id": "wake", "kind": "text", "title": "Wake condition and date",
              "question": "When should it be revisited, and what would wake it sooner?", "why": "Written to the registry; the main page surfaces it on that date.",
              "guess": {"text": f"{(today() + timedelta(weeks=6)).isoformat()}; when a slot frees", "why": "six weeks is the default parking time", "confidence": "low"},
              "hint": "A date (YYYY-MM-DD) and a condition. Leave the date out to table indefinitely.",
              "show_if": {"question": "decision", "option": ["table", "shelve"]}},
             {"id": "postmortem", "kind": "text", "title": "Post-mortem",
              "question": "Why is it ending, and what is worth keeping from it?", "why": "Recorded with the project; reusable parts get harvested.",
              "guess": {"text": "; ".join(flags) or "no longer wanted", "why": "the review findings", "confidence": "low"}, "show_if": {"question": "decision", "option": ["abandon"]}}]}
    for x in q["questions"]:
        x["background"] = about  # askwright refuses to show a question without one
    d = home() / "reviews" / sid
    write_json(d / "questions.json", q)
    return d


# ---------- SVG charts (no CDN) ----------

PAL = ["#3b6fd8", "#c9821f", "#2f9e5a", "#8a6fd1", "#d04848"]


def svg_lines(series, labels, w=560, h=200, title="", stacked_area=False):
    """series: [(name, values)]; labels: x labels. Line chart or stacked area (cumulative flow)."""
    n = len(labels)
    if n == 0:
        return ""
    pad_l, pad_b, pad_t = 34, 22, 18
    if stacked_area:
        tops, acc = [], [0] * n
        for name, vals in series:
            acc = [a + v for a, v in zip(acc, vals)]
            tops.append((name, acc[:]))
        ymax = max(max(acc), 1)
    else:
        ymax = max([max(v) for _, v in series] + [1])
    X = lambda i: pad_l + (w - pad_l - 8) * (i / max(n - 1, 1))
    Y = lambda v: pad_t + (h - pad_t - pad_b) * (1 - v / ymax)
    parts = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" aria-label="{html.escape(title)}">',
             f'<text x="{pad_l}" y="12" class="ct">{html.escape(title)}</text>']
    for t in (0, ymax // 2, ymax):
        parts.append(f'<line x1="{pad_l}" x2="{w-8}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" class="grid"/><text x="{pad_l-4}" y="{Y(t)+4:.1f}" class="ax" text-anchor="end">{t}</text>')
    for i in (0, n // 2, n - 1):
        parts.append(f'<text x="{X(i):.1f}" y="{h-6}" class="ax" text-anchor="middle">{labels[i][5:]}</text>')
    if stacked_area:
        prev = [0] * n
        for k, (name, top) in enumerate(tops):
            pts = [f"{X(i):.1f},{Y(top[i]):.1f}" for i in range(n)] + [f"{X(i):.1f},{Y(prev[i]):.1f}" for i in range(n - 1, -1, -1)]
            parts.append(f'<polygon points="{" ".join(pts)}" fill="{PAL[k % 5]}" opacity=".75"><title>{html.escape(name)}</title></polygon>')
            prev = top
    else:
        for k, (name, vals) in enumerate(series):
            pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(vals))
            parts.append(f'<polyline points="{pts}" fill="none" stroke="{PAL[k % 5]}" stroke-width="2"><title>{html.escape(name)}</title></polyline>')
    leg = " ".join(f'<tspan fill="{PAL[k % 5]}">■</tspan> {html.escape(nm)}' for k, (nm, _) in enumerate(series))
    parts.append(f'<text x="{w-8}" y="12" class="ax" text-anchor="end">{leg}</text></svg>')
    return "".join(parts)


def svg_bars(values, labels, w=560, h=160, title=""):
    n = len(values)
    if n == 0:
        return ""
    ymax = max(values + [1])
    bw = (w - 42) / n
    parts = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" aria-label="{html.escape(title)}"><text x="34" y="12" class="ct">{html.escape(title)}</text>']
    for i, v in enumerate(values):
        bh = (h - 40) * v / ymax
        x = 34 + i * bw
        parts.append(f'<rect x="{x+2:.1f}" y="{h-22-bh:.1f}" width="{bw-4:.1f}" height="{bh:.1f}" fill="{PAL[0]}"><title>{labels[i]}: {v}</title></rect>')
        if v:
            parts.append(f'<text x="{x+bw/2:.1f}" y="{h-25-bh:.1f}" class="ax" text-anchor="middle">{v}</text>')
    for i in (0, n // 2, n - 1):
        parts.append(f'<text x="{34+i*bw+bw/2:.1f}" y="{h-6}" class="ax" text-anchor="middle">{labels[i][5:]}</text>')
    return "".join(parts) + "</svg>"


# ---------- pages ----------

CSS = """
:root{--bg:#f7f7f5;--fg:#1d1d1f;--mut:#6b6b70;--card:#fff;--line:#e2e2e0;--green:#2f9e5a;--amber:#c9821f;--red:#d04848;--grey:#8a8a90;--blue:#3b6fd8}
@media (prefers-color-scheme:dark){:root{--bg:#161618;--fg:#ececee;--mut:#9a9aa2;--card:#202024;--line:#33333a}}
body{background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,Segoe UI,sans-serif;margin:0;padding:16px;max-width:1100px;margin:auto}
a{color:var(--blue)}h1{font-size:20px;margin:4px 0 12px}h2{font-size:15px;margin:22px 0 8px}
.top{display:flex;gap:14px;flex-wrap:wrap;align-items:center;color:var(--mut)}.top a{font-weight:600}
table{border-collapse:collapse;width:100%;background:var(--card);border:1px solid var(--line);border-radius:8px;overflow:hidden}
td,th{padding:7px 9px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}th{font-size:12px;color:var(--mut);font-weight:600}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px}
.green{background:var(--green)}.amber{background:var(--amber)}.red{background:var(--red)}.tabled,.done,.abandoned,.parked{background:var(--grey)}.wake{background:var(--blue)}
.tiles{display:flex;gap:10px;flex-wrap:wrap}.tile{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 14px;min-width:120px}
.tile b{display:block;font-size:22px}.tile span{color:var(--mut);font-size:12px}
.strip{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 12px}
.warn{background:#fff3e0;color:#7a4a00;border-radius:8px;padding:8px 12px;margin:8px 0}@media (prefers-color-scheme:dark){.warn{background:#3a2a10;color:#f0c890}}
.chart{width:100%;max-width:560px;background:var(--card);border:1px solid var(--line);border-radius:8px;margin:4px 8px 8px 0}
.chart .grid{stroke:var(--line)}.chart .ax{fill:var(--mut);font-size:10px}.chart .ct{fill:var(--fg);font-size:11px;font-weight:600}
.charts{display:flex;flex-wrap:wrap}pre{white-space:pre-wrap;background:var(--card);border:1px solid var(--line);padding:10px;border-radius:8px;font-size:12px}
.tabs{display:flex;gap:4px;flex-wrap:wrap;margin:14px 0 10px;border-bottom:1px solid var(--line)}.tabs a{padding:6px 12px;text-decoration:none;color:var(--mut);border-radius:6px 6px 0 0}.tabs a.on{background:var(--card);color:var(--fg);border:1px solid var(--line);border-bottom-color:var(--card);margin-bottom:-1px;font-weight:600}
.mut{color:var(--mut)}@media (max-width:640px){td:nth-child(n+5),th:nth-child(n+5){display:none}}
th{position:sticky;top:0;background:var(--card);z-index:1}td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
th button{all:unset;cursor:pointer}th button:after{content:" ↕";opacity:.35}th[aria-sort=ascending] button:after{content:" ▲";opacity:1}
th[aria-sort=descending] button:after{content:" ▼";opacity:1}
:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
.tbar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:6px 0;color:var(--mut);font-size:12px}
.tbar input{font:inherit;padding:3px 7px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--fg)}
.tbar button,.retry{font:inherit;padding:2px 9px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--blue);cursor:pointer}
.tbar button:disabled{opacity:.4;cursor:default}
.clip{max-width:34em}.clip>div{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}.clip.open>div{display:block}
.clip button{all:unset;color:var(--blue);cursor:pointer;font-size:12px}
.spin{display:inline-block;width:14px;height:14px;border:2px solid var(--line);border-top-color:var(--blue);border-radius:50%;animation:sp 1s linear infinite;vertical-align:-2px;margin-right:8px}
@keyframes sp{to{transform:rotate(360deg)}}@media (prefers-reduced-motion:reduce){.spin{animation:none}}
.sk{height:14px;background:var(--line);border-radius:4px;margin:10px 0;max-width:640px}
.foot{margin-top:18px;font-size:12px}
"""

# One helper for every table: sortable headers (aria-sort), filter box and paging when long, page in the URL hash,
# relative dates (<time>, absolute in title), "more" on clipped cells. Plain JS, no libraries.
UI_JS = r"""
(function(){var PAGE=25;function rel(d){var s=(Date.now()-d)/1000,a=Math.abs(s),u=[[86400*365,'y'],[86400*30,'mo'],[86400*7,'w'],[86400,'d'],[3600,'h'],[60,'min']];
for(var i=0;i<u.length;i++)if(a>=u[i][0]){var n=Math.round(a/u[i][0]);return s>0?n+' '+u[i][1]+' ago':'in '+n+' '+u[i][1];}return 'just now';}
document.querySelectorAll('time[datetime]').forEach(function(t){var d=new Date(t.getAttribute('datetime'));if(isNaN(d))return;t.title=t.textContent;t.textContent=rel(d);});
document.querySelectorAll('td.clip').forEach(function(td){var d=td.firstElementChild;if(!d||d.scrollHeight<=d.clientHeight+2)return;var b=document.createElement('button');
b.type='button';b.textContent='more';b.setAttribute('aria-expanded','false');b.onclick=function(){var o=td.classList.toggle('open');b.textContent=o?'less':'more';b.setAttribute('aria-expanded',o);};td.appendChild(b);});
function hash(){var h={};location.hash.slice(1).split('&').forEach(function(kv){var p=kv.split('=');if(p[0])h[p[0]]=decodeURIComponent(p[1]||'');});return h;}
function sethash(k,v){var h=hash();if(v)h[k]=v;else delete h[k];var s=Object.keys(h).map(function(x){return x+'='+encodeURIComponent(h[x]);}).join('&');history.replaceState(null,'',s?'#'+s:location.pathname+location.search);}
document.querySelectorAll('table').forEach(function(tb,ti){var rows=Array.prototype.slice.call(tb.rows);if(rows.length<3||!rows[0].querySelector('th'))return;
var head=rows.shift(),id='t'+ti,page=parseInt(hash()[id+'p']||'1',10),q='',bar=null,inp,msg,bs;
if(rows.length>PAGE){bar=document.createElement('div');bar.className='tbar';bar.innerHTML="<label>Filter <input type='search' placeholder='type to filter'></label><button type='button' data-d='-1'>Prev</button><span role='status' aria-live='polite'></span><button type='button' data-d='1'>Next</button>";
tb.parentNode.insertBefore(bar,tb);inp=bar.querySelector('input');msg=bar.querySelector('span');bs=bar.querySelectorAll('button');
inp.oninput=function(){q=inp.value.toLowerCase();page=1;draw();};bs.forEach(function(b){b.onclick=function(){page+=+b.getAttribute('data-d');draw();};});}
function draw(){if(!bar)return;var shown=rows.filter(function(r){return !q||r.textContent.toLowerCase().indexOf(q)>=0;}),n=shown.length,pages=Math.max(1,Math.ceil(n/PAGE));
page=Math.min(Math.max(1,page),pages);rows.forEach(function(r){r.hidden=true;});shown.slice((page-1)*PAGE,page*PAGE).forEach(function(r){r.hidden=false;});
msg.textContent=n?'showing '+((page-1)*PAGE+1)+'-'+Math.min(n,page*PAGE)+' of '+n+(q?' (filtered from '+rows.length+')':''):'no rows match "'+q+'"; clear the filter';
bs[0].disabled=page<=1;bs[1].disabled=page>=pages;sethash(id+'p',page>1?String(page):'');}
Array.prototype.forEach.call(head.cells,function(th,ci){var b=document.createElement('button');b.type='button';while(th.firstChild)b.appendChild(th.firstChild);th.appendChild(b);
b.onclick=function(){var dir=th.getAttribute('aria-sort')==='ascending'?'descending':'ascending';Array.prototype.forEach.call(head.cells,function(h){h.removeAttribute('aria-sort');});th.setAttribute('aria-sort',dir);
function key(r){var c=r.cells[ci];if(!c)return '';var t=c.querySelector('time');var v=t?t.getAttribute('datetime'):c.textContent.trim();var f=parseFloat(v);return (isNaN(f)||/^[0-9]{4}-/.test(v))?v.toLowerCase():f;}
rows.sort(function(a,b){var x=key(a),y=key(b);var r=(typeof x==typeof y)?(x<y?-1:x>y?1:0):(typeof x=='number'?-1:1);return dir==='ascending'?r:-r;});
var body=rows[0].parentNode;rows.forEach(function(r){body.appendChild(r);});draw();};});draw();});})();
"""

# Shown while the first warm pass runs (a cold start can take ~16 s): fetch the real page and swap it in, Retry on failure.
SHELL_JS = r"""
(function(){var t0=Date.now(),m=document.getElementById('lm'),st=document.getElementById('ld');var tick=setInterval(function(){m.textContent='Reading project folders, git and sibling plugins ('+Math.round((Date.now()-t0)/1000)+' s). The first load after a restart can take about 20 s.';},1000);
function go(){st.setAttribute('aria-busy','true');document.getElementById('le').hidden=true;var u=location.pathname+location.search+(location.search?'&':'?')+'full=1';
fetch(u).then(function(r){if(!r.ok&&r.status!==404)throw new Error('HTTP '+r.status);return r.text();}).then(function(h){clearInterval(tick);document.open();document.write(h);document.close();})
.catch(function(e){st.setAttribute('aria-busy','false');var x=document.getElementById('le');x.hidden=false;x.querySelector('span').textContent='steerwright did not answer ('+e.message+'). The server may be down: run sw.py up, then Retry.';});}
document.getElementById('lr').onclick=function(){t0=Date.now();go();};go();})();
"""


def shell_page(title):
    body = ("<div class='top'><h1>steerwright</h1></div><div id='ld' role='status' aria-busy='true' aria-live='polite'>"
            "<p><span class='spin' aria-hidden='true'></span><span id='lm'>Loading...</span></p>"
            "<div class='sk'></div><div class='sk' style='max-width:520px'></div><div class='sk' style='max-width:580px'></div></div>"
            "<div id='le' class='warn' role='alert' hidden><span></span> <button type='button' class='retry' id='lr'>Retry</button></div>"
            f"<script>{SHELL_JS}</script>")
    return page(title, body, stamp=False)


def when(d):
    """A date cell: relative in the page, absolute in the tooltip (the helper rewrites it)."""
    return f"<time datetime='{d:%Y-%m-%d}'>{d:%Y-%m-%d}</time>" if d else "-"


def esc(x):
    return html.escape(str(x if x is not None else ""))


FAVICON = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><circle cx='32' cy='32' r='30' fill='#2b6cb0'/>"
           "<circle cx='32' cy='32' r='18' fill='none' stroke='#fff' stroke-width='5'/>"
           "<path d='M32 4v14M32 46v14M4 32h14M46 32h14' stroke='#fff' stroke-width='5' stroke-linecap='round'/>"
           "<circle cx='32' cy='32' r='5' fill='#fff'/></svg>")  # a ship's wheel


def page(title, body, stamp=True):
    foot = (f"<p class='mut foot'>Generated {datetime.now():%Y-%m-%d %H:%M:%S} by steerwright {VERSION}.</p><script>{UI_JS}</script>"
            if stamp else "")
    return (f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<link rel='icon' type='image/svg+xml' href='/favicon.svg'>"
            f"<title>{esc(title)}</title><style>{CSS}</style></head><body>{body}{foot}</body></html>")


def traffic_file():
    """repo-traffic's built dashboard: registry `traffic_dashboard`, else STEERWRIGHT_TRAFFIC."""
    t = (load().get("traffic_dashboard") or os.environ.get("STEERWRIGHT_TRAFFIC") or "").strip()
    f = Path(t) if t else None
    return f if f and f.is_file() else None


def sibling_links():
    out = []
    tf = traffic_file()
    if tf:
        out.append(f'<a href="/traffic">repo traffic</a> <span class="mut">({datetime.fromtimestamp(tf.stat().st_mtime):%Y-%m-%d})</span>')
    srv = read_json(sib_home("askwright") / "dashboard" / "server.json", {}) or {}
    if srv.get("url") and port_open(srv.get("port")):
        out.append(f'<a href="{esc(srv["url"])}">askwright</a>')
    else:
        out.append('<span class="mut">askwright (not running: sw.py up)</span>')
    for name in ("chainwright", "grindwright"):
        if (sib_home(name) / "index.html").exists():
            out.append(f'<a href="/sib/{name}">{name}</a>')
    return " · ".join(out)


LIVE = ("wake", "red", "amber", "green")  # health bands shown by default; tabled, done and abandoned fold away


def tabs(on, data):
    n = sum(1 for p in data["projects"].values() if p.get("status") == "parked")
    c = read_json(home() / "inbox-cache.json", None) or {}  # the cache only: the tab never runs the collectors
    waiting = f" ({c['count']}, ~{c.get('minutes', 0)} min)" if "count" in c else ""
    return (f"<nav class='tabs'><a href='/' class='{'on' if on == 'projects' else ''}'>Projects</a>"
            f"<a href='/parking' class='{'on' if on == 'parking' else ''}'>Parking lot ({n})</a>"
            f"<a href='/inbox' class='{'on' if on == 'inbox' else ''}'>Waiting on you{waiting}</a></nav>")


def parking_page(data, lot=None):
    parked = [(k, p) for k, p in data["projects"].items() if p.get("status") == "parked"]
    lots = sorted({p.get("lot") or "Other" for _, p in parked})
    lot = lot if lot in lots else (lots[0] if lots else None)
    sub = "".join(f"<a href='/parking?lot={urllib.parse.quote(l)}' class='{'on' if l == lot else ''}'>{esc(l)} ({sum(1 for _, p in parked if (p.get('lot') or 'Other') == l)})</a>" for l in lots)
    rows = []
    for k, p in sorted((kp for kp in parked if (kp[1].get("lot") or "Other") == lot), key=lambda kp: kp[1]["name"].lower()):
        g = gather(p)
        rows.append(f"<tr><td><a href='/p/{k}'>{esc(p['name'])}</a><div class='mut'>{esc(p.get('kind'))}</div></td><td>{when(g['last'])}</td>"
                    f"<td class='clip'><div>{esc(p.get('note') or p.get('goal') or '')}</div></td><td class='mut'>{esc('; '.join(p.get('paths', [])))}</td>"
                    f"<td><code>sw.py activate {esc(k)}</code></td></tr>")
    body = (f"<div class='top'><h1>steerwright</h1><span>{today()}</span><span>{sibling_links()}</span></div>" + tabs("parking", data)
            + "<p class='mut'>Work that reached a good-enough cut. Not counted against the WIP limit. Pick one to improve and activate it.</p>"
            + (f"<nav class='tabs'>{sub}</nav>" if lots else "")
            + ("<table><tr><th>Project</th><th>Last activity</th><th>Where it stands</th><th>Folder</th><th>Continue</th></tr>" + "".join(rows) + "</table>"
               if rows else "<p class='mut'>Nothing parked. Park with sw.py park NAME --lot LOT.</p>"))
    return page("steerwright parking lot", body)


def main_page(data, show_all=False):
    rows, strip, warns, hidden = [], [], [], []
    projects = list(data["projects"].items())
    gs = {k: gather(p) for k, p in projects}
    active = [k for k, p in projects if p.get("status") == "active"]
    if len(active) > data["wip_limit"]:
        warns.append(f"{len(active)} active projects, WIP limit {data['wip_limit']}: table or finish some (sw.py review).")
    order = {"wake": 0, "red": 1, "amber": 2, "green": 3, "tabled": 4, "done": 5, "abandoned": 6}
    hs = {k: health(p, gs[k]) for k, p in projects}
    for k, p in sorted(projects, key=lambda kp: (order.get(hs[kp[0]][0], 9), kp[1]["name"].lower())):
        g, (h, why) = gs[k], hs[k]
        if h == "wake":
            warns.append(f"{p['name']}: revisit date {p.get('revisit')} reached. Wake condition: {p.get('wake') or '-'}")
        running = sum(c["running"] for c in g["chains"])
        gl = {}
        for gr in g["grind"]:
            for s, n in gr["by_state"].items():
                gl[s] = gl.get(s, 0) + n
        if h == "parked":
            continue
        if h not in LIVE and not show_all:
            hidden.append(f"<a href='/p/{k}'>{esc(p['name'])}</a> <span class='mut'>({esc(h)})</span>")
            continue
        acts = next_actions(g, 1, p)
        if p.get("status") == "active" and (running or g["asks_open"] or (g["idle_days"] is not None and g["idle_days"] <= 2)):
            strip.append(f'<a href="/p/{k}">{esc(p["name"])}</a>' + (f" ({running} chain running)" if running else "")
                         + (f" ({g['asks_open']} asks)" if g["asks_open"] else ""))
        rows.append(f"<tr><td><span class='dot {h}'></span><a href='/p/{k}'>{esc(p['name'])}</a><div class='mut'>{esc(p.get('kind'))}</div></td>"
                    f"<td>{esc(p.get('status'))}<div class='mut'>{esc(why)}</div></td>"
                    f"<td>{when(g['last'])}</td>" if g["last"] else
                    f"<tr><td><span class='dot {h}'></span><a href='/p/{k}'>{esc(p['name'])}</a><div class='mut'>{esc(p.get('kind'))}</div></td>"
                    f"<td>{esc(p.get('status'))}<div class='mut'>{esc(why)}</div></td><td>-</td>")
        rows[-1] += (f"<td class='num'>{g['asks_open'] or ''}</td><td class='num'>{running or ''}</td>"
                     f"<td>{esc(', '.join(f'{s} {n}' for s, n in sorted(gl.items())))}</td><td class='clip'><div>{esc(acts[0] if acts else '')}</div></td></tr>")
    body = (f"<div class='top'><h1>steerwright</h1><span>{today()}</span><span>{sibling_links()}</span></div>"
            + "".join(f"<div class='warn'>{esc(w)}</div>" for w in warns)
            + tabs("projects", data)
            + f"<div class='tiles'>" + "".join(f"<div class='tile'><b>{n}</b><span>{s}</span></div>" for s, n in
                ((s, sum(1 for _, p in projects if p.get('status') == s)) for s in STATUSES))
            + f"<div class='tile'><b>{data['wip_limit']}</b><span>WIP limit</span></div></div>"
            + f"<h2>Current work</h2><div class='strip'>{' · '.join(strip) or '<span class=mut>nothing moving in the last 2 days</span>'}</div>"
            + ("<h2>Projects</h2><table><tr><th>Project</th><th>Status</th><th>Last activity</th><th class='num'>Open asks</th><th class='num'>Chains running</th><th>Grind items</th><th>Next action</th></tr>"
               + "".join(rows) + "</table>" if rows else
               "<h2>Projects</h2><p class='mut'>No live projects. Find them with <code>sw.py discover</code> or add one with <code>sw.py add NAME --path DIR</code>"
               + (", or show the hidden ones below." if hidden else ".") + "</p>")
            + ((f"<details><summary>{len(hidden)} tabled, done or abandoned (hidden) · <a href='/?all=1'>show all</a></summary>"
                f"<p>{' · '.join(hidden)}</p></details>") if hidden else ("<p><a href='/'>hide tabled, done and abandoned</a></p>" if show_all else ""))
            + "<p class='mut'>Read-only view. Change state with sw.py (review, table, abandon, done).</p>")
    return page("steerwright", body)


def project_page(key, p):
    g = gather(p)
    f = flow(g["items"])
    h, why = health(p, g)
    labels = [w["week"] for w in f["weeks"]]
    fc = forecast_text(forecast(g["items"], f["remaining"], seed=1))
    charts = ""
    if g["items"]:
        charts = ("<div class='charts'>"
                  + svg_lines([("scope", [w["scope"] for w in f["weeks"]]), ("done", [w["done"] for w in f["weeks"]])], labels, title="Burn-up (items, weekly)")
                  + svg_lines([("done", [w["done"] for w in f["weeks"]]), ("doing", [w["doing"] for w in f["weeks"]]), ("todo", [w["todo"] for w in f["weeks"]])], labels, title="Cumulative flow", stacked_area=True)
                  + svg_bars([w["throughput"] for w in f["weeks"]], labels, title="Throughput per week")
                  + "</div>")
    act = {}
    for _, d in g["activity"]:
        ws = week_start(d)
        act[ws] = act.get(ws, 0) + 1
    awk = [(week_start(today()) - timedelta(weeks=i)) for i in range(11, -1, -1)]
    charts += "<div class='charts'>" + svg_bars([act.get(w, 0) for w in awk], [w.isoformat() for w in awk], title="Activity per week (commits, log entries, events, answers)")
    if not g["items"]:  # no ledger: flow proxy from git commits and log entries, each counted as one finished step
        by = {"git": {}, "log": {}}
        for src, d in g["activity"]:
            if src in by:
                by[src][week_start(d)] = by[src].get(week_start(d), 0) + 1
        cum = lambda m: [sum(m.get(x, 0) for x in awk if x <= w) for w in awk]
        charts += svg_lines([("commits", cum(by["git"])), ("log entries", cum(by["log"]))], [w.isoformat() for w in awk],
                            title="Cumulative commits and log entries (no ledger; proxy for done work)")
    try:
        ib = sibling_module("inbox")
        wm = ib.metrics(read_json(home() / "inbox-cache.json", None) or {"items": []}, project=key)  # cache only, never the collectors
        if any(w["count"] for w in wm):
            charts += svg_lines([("waiting", [w["count"] for w in wm]), ("minutes", [w["minutes"] for w in wm])],
                                [w["week"] for w in wm], title="Waiting on you for this project, per week")
    except Exception:  # the project page never fails on the inbox
        pass
    charts += "</div>"
    ms = "".join(f"<tr><td>{esc(m['title'])}</td><td>{esc(m.get('date') or '-')}</td><td>{esc(m['state'])}"
                 + (" <b style='color:var(--red)'>late</b>" if m["state"] == "open" and m.get("date") and m["date"] < today().isoformat() else "")
                 + "</td></tr>" for m in p.get("milestones", []))
    sev = {"low": 1, "med": 2, "high": 3}
    risks = "".join(f"<tr><td>{esc(r['text'])}</td><td>{esc(r['likelihood'])} / {esc(r['impact'])} ({sev[r['likelihood']] * sev[r['impact']]})</td><td>{esc(r.get('plan'))}</td><td>{esc(r['state'])}</td></tr>"
                    for r in sorted(p.get("risks", []), key=lambda r: (r["state"] != "open", -sev[r["likelihood"]] * sev[r["impact"]])))
    asks = "".join(f"<tr><td>{esc(s['title'])}</td><td>{s['open']} / {s['total']}</td><td>{f'<a href={esc(s[chr(117)+chr(114)+chr(108)])}>open</a>' if s['url'] else esc(s['path'])}</td></tr>" for s in g["ask_sets"])
    chains = "".join(f"<tr><td>{esc(c['name'])}</td><td>{c['running']} running / {c['total']}</td><td>{c['sessions']}</td><td class='mut'>{esc(c['ledger'])}</td></tr>" for c in g["chains"])
    lanes = "".join(f"<tr><td>{esc(l)}</td><td>{esc(', '.join(f'{s} {n}' for s, n in sorted(c.items())))}</td></tr>" for gr in g["grind"] for l, c in sorted(gr["by_lane"].items()))
    aging = "".join(f"<tr><td>{esc(a['title'][:90])}</td><td>{a['state']}</td><td>{a['age']} d</td></tr>" for a in f["aging"][:10])
    hist = "".join(f"<tr><td>{esc(e['ts'][:10])}</td><td>{esc(e['event'])}</td><td>{esc(e.get('note'))}</td></tr>" for e in reversed(p.get("history", [])))
    tbl = lambda head, rows: f"<table><tr>{''.join(f'<th>{x}</th>' for x in head)}</tr>{rows}</table>" if rows else "<p class='mut'>none</p>"
    cyc = f["cycle"]
    body = (f"<div class='top'><a href='/'>← all projects</a><span>{sibling_links()}</span></div>"
            f"<h1><span class='dot {h}'></span>{esc(p['name'])}</h1><p>{esc(p.get('status'))} · {esc(why)} · {esc(p.get('kind'))}"
            + (f" · target {esc(p['target'])}" if p.get("target") else "") + (f" · revisit {esc(p['revisit'])} when {esc(p.get('wake'))}" if p.get("revisit") else "") + "</p>"
            f"<p><b>Goal:</b> {esc(p.get('goal') or '-')}<br><b>Done when:</b> {esc(p.get('done_when') or '-')}<br><b>Paths:</b> {esc(', '.join(p.get('paths', [])))}</p>"
            f"<div class='tiles'><div class='tile'><b>{f['done']}</b><span>items done</span></div><div class='tile'><b>{f['remaining']}</b><span>remaining</span></div>"
            f"<div class='tile'><b>{cyc['p50'] if cyc['p50'] is not None else '-'}</b><span>cycle time p50 (d)</span></div><div class='tile'><b>{cyc['p85'] if cyc['p85'] is not None else '-'}</b><span>cycle time p85 (d)</span></div>"
            f"<div class='tile'><b>{g['asks_open']}</b><span>open asks</span></div></div>"
            + (f"<p>{plinks}</p>" if (plinks := askwright_page_links(p)) else "")
            + f"<h2>Who is running</h2>{who_is_running(p)}"
            f"<h2>Forecast</h2><p>{esc(fc)}</p>"
            f"<h2>Next actions</h2><ol>{''.join(f'<li>{esc(a)}</li>' for a in next_actions(g, 3, p)) or '<li class=mut>none found</li>'}</ol>"
            f"<h2>Charts</h2>{charts}"
            f"<h2>Milestones</h2>{tbl(['Milestone', 'Date', 'State'], ms)}"
            f"<h2>Risks</h2>{tbl(['Risk', 'Likelihood / impact (score)', 'Plan', 'State'], risks)}"
            f"<h2>Aging work (oldest open)</h2>{tbl(['Item', 'State', 'Age'], aging)}"
            f"<h2>askwright decisions</h2>{tbl(['Set', 'Open / total', 'Page'], asks)}"
            f"<h2>chainwright runs</h2>{tbl(['Run', 'Chains', 'Sessions', 'Ledger'], chains)}"
            f"<h2>grindwright ledger by lane</h2>{tbl(['Lane', 'Items'], lanes)}"
            + (f"<h2>Current continue prompt</h2><p>Execute {esc(g['prompts'][0]['path'])}</p>" if g["prompts"] else "")
            + (f"<h2>HANDOFF ({g['handoff']['mtime']:%Y-%m-%d})</h2><pre>{esc(g['handoff']['head'])}</pre>" if g["handoff"] else "")
            + f"<h2>Decision log</h2>{tbl(['Date', 'Event', 'Note'], hist)}")
    return page(f"{p['name']}: steerwright", body)


def sibling_module(name):
    """A module next to this file. askwright loads sw.py by path under another name, so the folder may be off
    sys.path and off sys.modules: hand the sibling this module as `sw`."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    me = sys.modules.get(__name__)
    if me is None or me.__dict__ is not globals():  # askwright execs sw.py without registering it
        me = types.ModuleType("sw")
        me.__dict__.update(globals())
    sys.modules.setdefault("sw", me)
    want = Path(here, name + ".py")
    old = sys.modules.get(name)
    if old is not None and (Path(getattr(old, "__file__", "") or "").resolve() != want.resolve()
                            or getattr(old, "_sw_mtime", want.stat().st_mtime) != want.stat().st_mtime):
        del sys.modules[name]  # an upgrade moved the plugin folder, or the file changed: load the new one
    sys.path.remove(here)
    sys.path.insert(0, here)
    mod = importlib.import_module(name)
    mod._sw_mtime = want.stat().st_mtime
    mod.sw = me  # after a reload of sw.py the sibling uses the new code
    return mod


ROOT_LINK = re.compile(r"""((?:href|src|action)=['"])/(?!/)""")


SIB_FILES = set()  # resolved, lower-cased .html paths a served sibling page linked to; only these go out at /sib/file
FILE_LINK = re.compile(r"""<a\s+([^>]*?)href=(["'])(file:///[^"']+)\2([^>]*)>(.*?)</a>""", re.I | re.S)


def serve_file_links(doc):
    """A page served over http may not link to file:/// (browsers block it). Point links to existing .html files at
    /sib/file and turn every other file link (missing file, not a page) into plain text, so no dead link is offered."""
    def fix(m):
        raw = urllib.parse.unquote(urllib.parse.urlsplit(m.group(3)).path).lstrip("/")
        f = Path(raw)
        if f.suffix.lower() in (".html", ".htm") and f.is_file():
            SIB_FILES.add(str(f.resolve()).lower())
            href = "/sib/file?p=" + urllib.parse.quote(str(f.resolve()))
            return f"<a {m.group(1)}href={m.group(2)}{href}{m.group(2)}{m.group(4)}>{m.group(5)}</a>"
        return f"<span class='mute' title='not available'>{m.group(5)}</span>"
    return FILE_LINK.sub(fix, doc)


def render(path, query="", base=""):
    """One page as (status, body, content type). base is where the pages are mounted ("" at the root, "/steer"
    inside askwright's shared server); root links in the HTML are moved under it."""
    if (WARM["started"] and not WARM["done"] and "full=1" not in query.split("&")
            and (path in ("/", "/parking", "/inbox") or path.startswith("/p/"))):
        code, body, ctype = 200, shell_page("steerwright (loading)"), HTML
    else:
        code, body, ctype = _render(path, query)
    if base and ctype.startswith("text/html"):
        body = ROOT_LINK.sub(lambda m: m.group(1) + base + "/", body)
    return code, body, ctype


def _render(path, query):
    q = urllib.parse.parse_qs(query)
    if path == "/ping":  # also with a damaged registry, or the next "up" starts a second server
        return 200, json.dumps({"steerwright": VERSION, "pid": os.getpid()}), "application/json"
    try:
        data = load()
        if path == "/":
            return 200, main_page(data, show_all=q.get("all", ["0"])[0] not in ("0", "")), HTML
        if path == "/parking":
            return 200, parking_page(data, q.get("lot", [None])[0]), HTML
        if path == "/inbox":
            return 200, sibling_module("inbox").inbox_page(data, q), HTML
        if path in ("/favicon.svg", "/favicon.ico"):
            return 200, FAVICON, "image/svg+xml"
        if path.startswith("/p/"):
            key = path[3:]
            if key in data["projects"]:
                return 200, project_page(key, data["projects"][key]), HTML
        if path == "/traffic":
            tf = traffic_file()
            if tf:
                bar = ("<div style='font:13px system-ui;padding:6px 12px;background:#222;color:#ddd'><a style='color:#9cf' href='/'>&larr; steerwright</a>"
                       f" &middot; repo traffic dashboard, built {datetime.fromtimestamp(tf.stat().st_mtime):%Y-%m-%d %H:%M} (rebuild: repo-traffic dashboard.py build)</div>")
                doc = tf.read_text(encoding="utf-8", errors="replace")
                doc = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + bar, doc, count=1) if "<body" in doc else bar + doc
                return 200, doc, HTML
        if path in ("/sib/chainwright", "/sib/grindwright"):
            f = sib_home(path[5:]) / "index.html"
            if f.exists():
                return 200, serve_file_links(f.read_text(encoding="utf-8", errors="replace")), HTML
        if path == "/sib/file":
            f = Path(q.get("p", [""])[0])
            if str(f.resolve()).lower() in SIB_FILES and f.is_file():
                return 200, serve_file_links(f.read_text(encoding="utf-8", errors="replace")), HTML
        return 404, page("not found", "<p>not found. <a href='/'>home</a></p>"), HTML
    except Exception as e:  # keep the server alive; show the error
        return 500, page("error", "<div class='warn' role='alert'>This page failed to build. <a href='' class='retry'>Retry</a>"
                         f" &middot; <a href='/'>home</a></div><pre>{esc(repr(e))}</pre>"), HTML


HTML = "text/html; charset=utf-8"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        code, body, ctype = render(u.path, u.query)
        raw = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def port_open(port):
    if not port:
        return False
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1.5)
        return True
    except urllib.error.HTTPError:
        return True
    except Exception:
        return False


def pid_alive(pid):
    if not pid:
        return False
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
        return str(pid) in out.stdout
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def kill_pid(pid):
    """By PID only, never by image name."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
    else:
        try:
            os.kill(pid, 15)
        except OSError:
            pass


def detach(args):
    flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    kw = {"creationflags": flags} if os.name == "nt" else {"start_new_session": True}
    return subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, **kw)


def ping_steer(port, url=None):
    try:
        u = (url or f"http://127.0.0.1:{port}/") + "ping"
        info = json.loads(urllib.request.urlopen(u, timeout=1.5).read())
        return info if "steerwright" in info else None
    except Exception:
        return None


def serve_in_askwright():
    """Ask askwright's shared server to carry the pages at /steer/. None when askwright is missing or says no."""
    ask = ask_script()
    if not ask or os.environ.get("STEERWRIGHT_OWN_SERVER"):
        return None
    try:
        r = subprocess.run([sys.executable, ask, "dashboard", "--detach"], capture_output=True, text=True,
                           timeout=120, **({"creationflags": 0x08000000} if os.name == "nt" else {}))
        hub = json.loads(r.stdout)
    except Exception:
        return None
    url = (hub.get("url") or "") + "steer/"
    info = hub.get("ok") and ping_steer(None, url)
    if not info:
        return None  # an askwright older than 0.29.0 has no /steer/
    rec = {"url": url, "port": hub["port"], "pid": hub["pid"], "started": now_iso(), "hosted_by": "askwright"}
    write_json(home() / "server.json", rec)
    return rec


class Server(ThreadingHTTPServer):
    # Windows lets SO_REUSEADDR share a port another program is listening on; ask for it exclusively instead.
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def bind(port):
    """The wanted port, or any free one when another program holds it."""
    try:
        return Server(("127.0.0.1", port), Handler)
    except OSError:
        return Server(("127.0.0.1", 0), Handler)


def cmd_serve(a):
    srv = read_json(home() / "server.json", {}) or {}
    own = getattr(a, "own", False) or a.port is not None
    if srv.get("url") and ping_steer(None, srv["url"]) and not (own and srv.get("hosted_by")):
        out = {"ok": True, "url": srv["url"], "pid": srv.get("pid"), "reused": True, "hosted_by": srv.get("hosted_by")}
        print(json.dumps(out))
        if a.open:
            webbrowser.open(srv["url"])
        return out
    hosted = None if own else serve_in_askwright()
    if hosted:
        out = {"ok": True, "url": hosted["url"], "pid": hosted["pid"], "hosted_by": "askwright"}
        print(json.dumps(out))
        if a.open:
            webbrowser.open(hosted["url"])
        return out
    port = a.port if a.port is not None else (srv.get("port") if srv.get("port") and not srv.get("hosted_by")
                                              else DEFAULT_PORT)
    if a.detach:
        before = srv.get("started")
        proc = detach([sys.executable, str(Path(__file__).resolve()), "serve", "--own", "--port", str(port)])
        info = None
        for _ in range(40):
            time.sleep(0.25)
            cur = read_json(home() / "server.json", {}) or {}
            if cur.get("pid") == proc.pid and cur.get("started") != before:
                info = ping_steer(cur.get("port"))
                if info:
                    break
        if not info:
            sys.exit(json.dumps({"ok": False, "error": f"server did not answer (wanted port {port})"}))
        out = {"ok": True, "url": cur["url"], "pid": info["pid"], "started": proc.pid}
    else:
        httpd = bind(port)
        port = httpd.server_address[1]
        url = f"http://127.0.0.1:{port}/"
        write_json(home() / "server.json", {"url": url, "port": port, "pid": os.getpid(), "started": now_iso()})
        print(json.dumps({"ok": True, "url": url, "pid": os.getpid()}), flush=True)
        threading.Thread(target=warm_cache, daemon=True).start()
        if a.open:
            webbrowser.open(url)
        httpd.serve_forever()
        return
    print(json.dumps(out))
    if a.open:
        webbrowser.open(out["url"])
    return out


def sibling_script(plugin, rel):
    inst = read_json(Path.home() / ".claude" / "plugins" / "installed_plugins.json", {}) or {}
    for key, recs in (inst.get("plugins") or {}).items():
        if key.startswith(plugin + "@"):
            for r in recs:
                c = Path(r.get("installPath", ""), rel)
                if c.exists():
                    return c
    c = Path(__file__).resolve().parents[4] / plugin / rel
    return c if c.exists() else None


def cmd_up(a):
    started, report = [], {}
    out = cmd_serve(argparse.Namespace(port=None, detach=True, open=False, own=False))
    if out and not out.get("reused") and not out.get("hosted_by"):
        started.append({"name": "steerwright", "pid": out["pid"]})
    report["steerwright"] = out["url"]
    srv = read_json(sib_home("askwright") / "dashboard" / "server.json", {}) or {}
    if srv.get("port") and port_open(srv["port"]):
        report["askwright"] = srv.get("url") + " (already running)"
    else:
        ask = ask_script()
        if ask:
            r = subprocess.run([sys.executable, ask, "dashboard", "--detach"], capture_output=True, text=True, timeout=60)
            srv = read_json(sib_home("askwright") / "dashboard" / "server.json", {}) or {}
            if srv.get("pid"):
                started.append({"name": "askwright", "pid": srv["pid"]})
            report["askwright"] = srv.get("url") or r.stdout.strip()[-200:]
        else:
            report["askwright"] = "ask.py not found"
    for plugin, rel, args in (("chainwright", "skills/chainwright/scripts/chain_index.py", ["build"]),
                              ("grindwright", "skills/grindwright/scripts/grind_index.py", ["build"])):
        s = sibling_script(plugin, rel)
        if s:
            r = subprocess.run([sys.executable, str(s)] + args, capture_output=True, text=True, timeout=300)
            report[plugin] = "index built" if r.returncode == 0 else ("build failed: " + r.stderr.strip()[-200:])
        else:
            report[plugin] = "not installed"
    prev = read_json(home() / "up.json", {}) or {}
    keep = [s for s in prev.get("started", []) if pid_alive(s["pid"])]
    write_json(home() / "up.json", {"started": keep + started, "ts": now_iso()})
    print(json.dumps(report, indent=1))
    if not a.no_open:
        webbrowser.open(report["steerwright"])


def cmd_down(a):
    rec = read_json(home() / "up.json", {}) or {}
    stopped = []
    for s in rec.get("started", []):
        if pid_alive(s["pid"]):
            kill_pid(s["pid"])
            stopped.append(s)
    srv = read_json(home() / "server.json", {}) or {}  # steerwright's own server, even when up did not start it
    pid = (ping_steer(srv["port"]) or {}).get("pid") if srv.get("port") and not srv.get("hosted_by") else None
    if pid and pid != os.getpid() and pid_alive(pid):
        kill_pid(pid)
        stopped.append({"name": "steerwright", "pid": pid})
    write_json(home() / "up.json", {"started": [], "ts": now_iso()})
    print(json.dumps({"stopped": stopped}))


def write_shortcut():
    """A .cmd on the desktop that runs sw.py up."""
    desk = Path.home() / "Desktop"
    for cand in (Path(os.environ.get("USERPROFILE", "")) / "Desktop", Path(os.environ.get("OneDrive", "")) / "Desktop"):
        if cand.is_dir():
            desk = cand
            break
    f = desk / "steerwright.cmd"
    f.write_text(f'@echo off\r\n"{sys.executable}" "{Path(__file__).resolve()}" up\r\n', encoding="utf-8")
    return f


# ---------- grouping ----------

def group_of(root):
    """(group name, kind) of a folder: the first match in config.json `groups` ({name, kind, under: [folders],
    contains: [words in the path]}), then agent plugins together. No match keeps the project on its own."""
    rules = config().get("groups")
    for r in rules if isinstance(rules, list) else []:
        if isinstance(r, dict) and r.get("name") and (any(under(root, x) for x in r.get("under") or [])
                                                      or any(str(w).lower() in str(root).lower() for w in r.get("contains") or [])):
            return r["name"], r.get("kind") if r.get("kind") in KINDS else "other"
    try:
        if Path(root, ".claude-plugin").is_dir() or any(Path(root, "skills").glob("*/SKILL.md")):
            return "Plugins", "software"
    except OSError:
        pass
    return None, None


def group_proposals(proposals):
    """Fold proposals that share a group into one project with several paths."""
    out, groups = [], {}
    for pr in proposals:
        gname, gkind = group_of(pr["path"])
        if not gname:
            out.append(pr)
            continue
        g = groups.get(gname)
        if not g:
            g = groups[gname] = {"name": gname, "path": pr["path"], "paths": [], "kind": gkind, "sources": {},
                                 "copies": [], "last": pr["last"], "members": []}
            out.append(g)
        g["paths"].append(pr["path"])
        g["members"].append(pr["name"])
        g["copies"] += pr.get("copies", [])
        g["last"] = max(g["last"], pr["last"])
        for src, refs in pr["sources"].items():
            g["sources"].setdefault(src, []).extend(x for x in refs if x not in g["sources"][src])
    return out


# ---------- commands ----------

def cmd_discover(a):
    data = load()
    known = {norm(x) for p in data["projects"].values() for x in p.get("paths", [])}
    found = {}

    def add(root, name, src, ref):
        r = norm(root)
        e = found.setdefault(r, {"root": str(root), "names": set(), "sources": {}})
        if name:
            e["names"].add(name)
        e["sources"].setdefault(src, [])
        if ref not in e["sources"][src]:
            e["sources"][src].append(ref)

    for rec in askwright_projects():
        for d in rec.get("dirs", []) or []:
            if Path(d).exists() and not is_temp(d):
                add(Path(d), rec["name"], "askwright", rec["name"])
    for ledger, d, _ in chain_ledgers():
        add(project_root(Path(ledger).parent), d.get("project"), "chainwright", ledger)
    for st in grind_states():
        prof = read_json(Path(st, "profile.json"), {}) or {}
        add(project_root(st), prof.get("project"), "grindwright", st)
    cfg = config()
    roots = a.root or cfg.get("discover_roots") or cfg.get("tidy_roots") or [os.getcwd()]
    for r in scan_handoffs(roots):
        add(r, None, "handoff", str(Path(r, "ai-docs", "HANDOFF.md")))
    # fold side copies and worktrees into the main checkout of the same repo
    ids = {r: git_identity(e["root"]) for r, e in found.items()}
    mains = {}
    for r, e in sorted(found.items(), key=lambda kv: (is_side_copy(kv[1]["root"]), len(kv[0]))):
        gid = ids[r]
        if gid and gid in mains:
            m = found[mains[gid]]
            m.setdefault("copies", []).append(e["root"])
            m["names"] |= e["names"]
            for src, refs in e["sources"].items():
                m["sources"].setdefault(src, []).extend(x for x in refs if x not in m["sources"][src])
            e["folded"] = True
        elif gid:
            mains[gid] = r
    proposals = []
    cutoff = datetime.combine(today(), datetime.min.time()) - timedelta(days=a.since)
    for r, e in sorted(found.items()):
        if r in known or e.get("folded"):
            continue
        if not e["names"] and is_side_copy(e["root"]):
            continue
        probe = gather(new_project("probe", [e["root"]], sources={"askwright": sorted(e["names"])}))
        if not probe["last"] or probe["last"] < cutoff:
            continue
        name = sorted(e["names"], key=len)[0] if e["names"] else Path(e["root"]).name
        proposals.append({"name": name, "path": e["root"], "kind": guess_kind(name + " " + e["root"]), "sources": e["sources"],
                          "copies": e.get("copies", []), "last": probe["last"].isoformat(timespec="minutes")})
    if not a.no_group:
        proposals = group_proposals(proposals)
    if a.apply:
        for pr in proposals:
            key = slug(pr["name"])
            if key in data["projects"] and pr.get("members"):
                ex = data["projects"][key]
                ex["paths"] += [x for x in pr["paths"] if x not in ex["paths"]]
                log_event(ex, "grew", ", ".join(pr["members"]))
                continue
            while key in data["projects"]:
                key += "-2"
            p = new_project(pr["name"], pr.get("paths") or [pr["path"]], pr["kind"], sources=pr["sources"])
            log_event(p, "discovered", ", ".join(pr["sources"]))
            data["projects"][key] = p
        save(data)
    print(json.dumps({"roots": [str(r) for r in roots], "proposals": proposals, "applied": bool(a.apply)}, indent=1, default=str))


def cmd_add(a):
    data = load()
    key = slug(a.name)
    if key in data["projects"]:
        sys.exit(f"{a.name} already registered")
    p = new_project(a.name, a.path, a.kind, a.goal or "", a.done_when or "", iso_date(a.target, "--target") if a.target else None)
    log_event(p, "added")
    data["projects"][key] = p
    save(data)
    print(json.dumps(dict({"added": key}, **missing_paths(a.path))))


def missing_paths(paths):
    gone = [str(x) for x in paths if not Path(x).exists()]
    return {"warning": "not found, so there is nothing to read there: " + "; ".join(gone)} if gone else {}


def cmd_set(a):
    """Fill in or change what add took: a review flags a missing definition of done, this records it."""
    data = load()
    k, p = get(data, a.name)
    new = {f: v for f, v in (("goal", a.goal), ("done_when", a.done_when), ("kind", a.kind)) if v is not None}
    if a.target is not None:
        new["target"] = None if a.target.lower() == "none" else iso_date(a.target, "--target")
    if a.path:
        new["paths"] = p.get("paths", []) + [x for x in a.path if x not in p.get("paths", [])]
    if not new:
        sys.exit("nothing to set: give --goal, --done-when, --target, --kind or --path")
    p.update(new)
    log_event(p, "set", ", ".join(sorted(new)))
    save(data)
    print(json.dumps(dict({"set": k}, **new, **missing_paths(a.path or []))))


def status_row(k, p):
    g = gather(p)
    f = flow(g["items"])
    h, why = health(p, g)
    return {"key": k, "name": p["name"], "status": p["status"], "health": h, "why": why,
            "last": g["last"].isoformat(timespec="minutes") if g["last"] else None, "asks_open": g["asks_open"],
            "chains_running": sum(c["running"] for c in g["chains"]), "items_done": f["done"], "items_left": f["remaining"],
            "next": next_actions(g, 3, p)}


def cmd_status(a):
    data = load()
    rows = [status_row(*get(data, a.name))] if a.name else [status_row(k, p) for k, p in data["projects"].items()]
    if not a.name and not a.all:  # tabled, done and abandoned stay out unless asked for (or due to wake)
        rows = [r for r in rows if r["health"] in LIVE]
    active = sum(1 for p in data["projects"].values() if p["status"] == "active")
    if a.json:
        print(json.dumps({"wip_limit": data["wip_limit"], "active": active, "projects": rows}, indent=1))
        return
    print(f"active {active} / WIP limit {data['wip_limit']}" + ("  OVER LIMIT" if active > data["wip_limit"] else ""))
    for r in rows:
        print(f"{r['health']:7} {r['name'][:32]:32} {r['status']:9} {r['why']:22} asks {r['asks_open']:<3} left {r['items_left']:<4} next: {(r['next'] or ['-'])[0][:60]}")


def find_row(rows, arg, word, noun):
    """The row with this id or this title (any letter case), an open one first; no such row: exit and name the open ones."""
    closed = ("done", "dropped", "closed")
    rows = sorted(rows, key=lambda r: r["state"] in closed)
    for r in [r for r in rows if r["id"] == arg] + [r for r in rows if r[word].lower() == arg.lower()]:
        return r
    left = ", ".join(f"{r['id']} {r[word]}" for r in rows if r["state"] not in closed) or "none"
    sys.exit(f"no {noun} {arg!r}; open: {left}")


def cmd_item(a):
    data = load()
    k, p = get(data, a.name)
    items = p.setdefault("items", [])
    if a.op == "add":
        items.append({"id": next_id(items, "s", 3), "title": a.arg, "created": now_iso(), "state": "todo"})
    else:
        it = find_row(items, a.arg, "title", "item")
        it["state"] = "done" if a.op == "done" else "dropped"
        it["done" if a.op == "done" else "dropped_at"] = now_iso()
    p["updated"] = now_iso()
    save(data)
    print(json.dumps({"items": items}, indent=1))


def cmd_forecast(a):
    data = load()
    k, p = get(data, a.name)
    g = gather(p)
    mc = forecast(g["items"], flow(g["items"])["remaining"], a.weeks, a.trials)
    mc["target"] = p.get("target")
    if "sample" in mc:
        mc["method"] = f"Monte Carlo: draw past {mc['sample']['unit']}s at random until nothing remains, {mc['trials']} times"
    print(json.dumps(mc, indent=1))


def cmd_review(a):
    data = load()
    k, p = get(data, a.name)
    g = gather(p)
    f = flow(g["items"])
    idle = lambda pp: gather(pp)["idle_days"]
    active = sorted(((kk, math.inf if idle(pp) is None else idle(pp)) for kk, pp in data["projects"].items() if pp["status"] == "active"),
                    key=lambda r: r[1])  # nothing on record is the quietest of all
    over = len(active) > data["wip_limit"] and k in [kk for kk, _ in active[data["wip_limit"]:]]
    flags, guess = review_findings(p, g, f, over, a.weeks or data["stall_weeks"])
    acts = next_actions(g, 3, p)
    setdir = build_review_set(k, p, g, f, flags, guess, acts)
    log_event(p, "review", f"guess {guess}; " + "; ".join(flags))
    p["last_review"] = today().isoformat()
    save(data)
    out = {"project": p["name"], "flags": flags, "guess": guess, "next_actions": acts, "set": str(setdir)}
    ask = ask_script()
    if ask and not a.no_serve:
        r = subprocess.run([sys.executable, ask, "serve", str(setdir), "--detach"], capture_output=True, text=True, timeout=60)
        out["ask"] = r.stdout.strip()[-400:] or r.stderr.strip()[-400:]
    print(json.dumps(out, indent=1))


def cmd_table(a):
    data = load()
    k, p = get(data, a.name)
    if a.revisit:
        iso_date(a.revisit, "--revisit")
    p.update(status="tabled", revisit=a.revisit, wake=a.wake or "when reactivated")
    log_event(p, "tabled" + ("" if a.revisit else " indefinitely"), f"revisit {a.revisit or 'never'}; wake: {p['wake']}")
    save(data)
    print(json.dumps({"tabled": k, "revisit": a.revisit}))


def cmd_park(a):
    data = load()
    k, p = get(data, a.name)
    p.update(status="parked", lot=a.lot, revisit=None)
    if a.note:
        p["note"] = a.note
    log_event(p, "parked", a.lot)
    save(data)
    print(json.dumps({"parked": k, "lot": a.lot}))


def cmd_abandon(a):
    data = load()
    k, p = get(data, a.name)
    p["status"] = "abandoned"
    p["postmortem"] = {"why": a.why, "keep": a.keep or "", "date": today().isoformat()}
    log_event(p, "abandoned", f"why: {a.why}; keep: {a.keep or '-'}")
    save(data)
    print(json.dumps({"abandoned": k, "postmortem": p["postmortem"]}))


def cmd_done(a):
    data = load()
    k, p = get(data, a.name)
    p["status"] = "done"
    log_event(p, "done", a.note or "")
    save(data)
    print(json.dumps({"done": k}))


def cmd_activate(a):
    data = load()
    k, p = get(data, a.name)
    p.update(status="active", revisit=None)
    log_event(p, "activated")
    save(data)
    print(json.dumps({"active": k}))


def cmd_merge(a):
    data = load()
    tk, tp = get(data, a.into)
    for n in a.names:
        k, p = get(data, n)
        if k == tk:
            continue
        tp["paths"] += [x for x in p.get("paths", []) if x not in tp["paths"]]
        for field, prefix, width in (("items", "s", 3), ("milestones", "m", 0), ("risks", "r", 0)):
            rows = tp.setdefault(field, [])
            for r in p.get(field, []):
                rows.append(dict(r, id=next_id(rows, prefix, width)) if r.get("id") in {x.get("id") for x in rows} else r)
        for field in ("goal", "done_when", "target", "next_actions"):
            if p.get(field) and not tp.get(field):
                tp[field] = p[field]
                if field == "next_actions" and p.get("agreed"):
                    tp["agreed"] = p["agreed"]
        alias = tp.setdefault("sources", {}).setdefault("askwright", [])  # its question sets still match by name
        if p["name"] not in alias:
            alias.append(p["name"])
        for src, refs in p.get("sources", {}).items():
            tp.setdefault("sources", {}).setdefault(src, []).extend(x for x in refs if x not in tp["sources"][src])
        log_event(tp, "merged", p["name"])
        del data["projects"][k]
    save(data)
    print(json.dumps({"into": tk, "paths": tp["paths"]}, indent=1))


def cmd_rename(a):
    """New display name and key; the old name stays as an askwright alias so its sets still match."""
    data = load()
    k, p = get(data, a.name)
    nk = slug(a.new)
    if nk != k and nk in data["projects"]:
        sys.exit(f"a project with key {nk!r} already exists")
    old = p["name"]
    aliases = p.setdefault("sources", {}).setdefault("askwright", [])
    if old not in aliases:
        aliases.append(old)
    p["name"] = a.new
    log_event(p, "renamed", f"{old} -> {a.new}")
    data["projects"] = {(nk if kk == k else kk): v for kk, v in data["projects"].items()}
    save(data)
    print(json.dumps({"renamed": old, "to": a.new, "key": nk}))


def read_review(setdir):
    q = read_json(Path(setdir, "questions.json"), {}) or {}
    a = (read_json(Path(setdir, "answers.json"), {}) or {}).get("answers", {})
    ans = {qid: v for qid, v in a.items() if (v or {}).get("state") == "answered"}
    return q, ans


def cmd_apply_review(a):
    """Apply answered weekly-review sets: keep (next actions), table, abandon or done. Unanswered sets are left alone."""
    data = load()
    rdir = home() / "reviews"
    sets = sorted(rdir.glob("steer-*")) if rdir.exists() else []
    if a.name:
        k0, _ = get(data, a.name)
        sets = [s for s in sets if s.name.startswith(f"steer-{k0}-")]
    out = []
    for s in sets:
        if (s / "applied.json").exists() or (s / "superseded.json").exists():
            continue
        q, ans = read_review(s)
        dec = ans.get("decision", {})
        choice = dec.get("choice")
        if not choice:
            out.append({"set": s.name, "skipped": "decision not answered"})
            continue
        key = s.name[len("steer-"):-11]
        if key not in data["projects"]:
            out.append({"set": s.name, "skipped": f"project {key} not in registry"})
            continue
        p = data["projects"][key]
        note = (dec.get("note") or "").strip()
        txt = lambda qid: ((ans.get(qid) or {}).get("text") or "").strip()
        res = {"set": s.name, "project": p["name"], "decision": choice}
        if choice == "keep":
            acts = [x.strip() for x in re.split(r"[;\n]", txt("next")) if x.strip()]
            if acts:
                p.update(next_actions=acts[:3], agreed=today().isoformat())
            log_event(p, "review: keep", "; ".join(acts) + (f" ({note})" if note else ""))
        elif choice in ("table", "shelve"):
            w = txt("wake")
            m = re.search(r"\d{4}-\d{2}-\d{2}", w) if choice == "table" else None
            rv = m.group(0) if m else None  # no date given: tabled indefinitely, never wakes on its own
            p.update(status="tabled", revisit=rv, wake=(w.replace(m.group(0), "").strip(" ;,") if m else w) or ("when a slot frees" if rv else "when reactivated"))
            log_event(p, "review: tabled" + ("" if rv else " indefinitely"), f"revisit {rv or 'never'}; wake: {p['wake']}" + (f" ({note})" if note else ""))
        elif choice == "abandon":
            p["status"] = "abandoned"
            p["postmortem"] = {"why": txt("postmortem") or note, "keep": "", "date": today().isoformat()}
            log_event(p, "review: abandoned", p["postmortem"]["why"])
        elif choice == "done":
            p["status"] = "done"
            log_event(p, "review: done", note)
        else:
            out.append({"set": s.name, "skipped": f"unknown choice {choice}"})
            continue
        if a.dry_run:
            res["dry_run"] = True
        else:
            write_json(s / "applied.json", {"ts": now_iso(), "decision": choice})
            res["consumed"] = mark_consumed(s, f"steerwright apply-review: {choice}")
        out.append(res)
    if not a.dry_run:
        save(data)
    print(json.dumps(out, indent=1))


def cmd_milestone(a):
    data = load()
    k, p = get(data, a.name)
    ms = p.setdefault("milestones", [])
    if a.op == "add":
        if a.date:
            iso_date(a.date, "--date")
        ms.append({"id": next_id(ms, "m"), "title": a.arg, "date": a.date, "state": "open"})
    else:
        m = find_row(ms, a.arg, "title", "milestone")
        m["state"] = "done" if a.op == "done" else "dropped"
        m["closed"] = today().isoformat()
    log_event(p, f"milestone {a.op}", a.arg)
    save(data)
    print(json.dumps(ms, indent=1))


def cmd_risk(a):
    data = load()
    k, p = get(data, a.name)
    rs = p.setdefault("risks", [])
    if a.op == "add":
        rs.append({"id": next_id(rs, "r"), "text": a.arg, "likelihood": a.likelihood, "impact": a.impact,
                   "plan": a.plan or "", "state": "open", "added": today().isoformat()})
    else:
        r = find_row(rs, a.arg, "text", "risk")
        r["state"] = "closed"
        r["closed"] = today().isoformat()
    log_event(p, f"risk {a.op}", a.arg)
    save(data)
    print(json.dumps(rs, indent=1))


def cmd_stall(a):
    data = load()
    if a.weeks is not None:
        data["stall_weeks"] = a.weeks
        save(data)
    print(json.dumps({"stall_weeks": data["stall_weeks"]}))


def cmd_traffic(a):
    data = load()
    if a.off:
        data.pop("traffic_dashboard", None)
    elif a.path:
        f = Path(a.path).expanduser()
        if f.is_dir():
            f = f / "data" / "dashboard.html"
        if not f.is_file():
            sys.exit(f"not found: {f} (build it first: repo-traffic dashboard.py build)")
        data["traffic_dashboard"] = str(f)
    save(data)
    print(json.dumps({"traffic_dashboard": data.get("traffic_dashboard")}))


def cmd_wip(a):
    data = load()
    if a.n is not None:
        data["wip_limit"] = a.n
        save(data)
    print(json.dumps({"wip_limit": data["wip_limit"], "active": sum(1 for p in data["projects"].values() if p["status"] == "active")}))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sw.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=VERSION)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("discover"); s.add_argument("--root", action="append", help="a folder that holds projects (default: discover_roots in config.json, else the current folder)"); s.add_argument("--apply", action="store_true"); s.add_argument("--since", type=int, default=30); s.add_argument("--no-group", action="store_true"); s.set_defaults(fn=cmd_discover)
    s = sub.add_parser("merge"); s.add_argument("names", nargs="+"); s.add_argument("--into", required=True); s.set_defaults(fn=cmd_merge)
    s = sub.add_parser("stall"); s.add_argument("weeks", nargs="?", type=int); s.set_defaults(fn=cmd_stall)
    s = sub.add_parser("rename"); s.add_argument("name"); s.add_argument("new"); s.set_defaults(fn=cmd_rename)
    s = sub.add_parser("apply-review"); s.add_argument("name", nargs="?"); s.add_argument("--dry-run", action="store_true"); s.set_defaults(fn=cmd_apply_review)
    s = sub.add_parser("milestone"); s.add_argument("name"); s.add_argument("op", choices=("add", "done", "drop")); s.add_argument("arg"); s.add_argument("--date"); s.set_defaults(fn=cmd_milestone)
    s = sub.add_parser("risk"); s.add_argument("name"); s.add_argument("op", choices=("add", "close")); s.add_argument("arg")
    s.add_argument("--likelihood", choices=("low", "med", "high"), default="med"); s.add_argument("--impact", choices=("low", "med", "high"), default="med"); s.add_argument("--plan"); s.set_defaults(fn=cmd_risk)
    s = sub.add_parser("add"); s.add_argument("name"); s.add_argument("--path", action="append", required=True)
    s.add_argument("--kind", choices=KINDS, default="other"); s.add_argument("--goal"); s.add_argument("--done-when"); s.add_argument("--target"); s.set_defaults(fn=cmd_add)
    s = sub.add_parser("set"); s.add_argument("name"); s.add_argument("--goal"); s.add_argument("--done-when"); s.add_argument("--target", help="YYYY-MM-DD, or none")
    s.add_argument("--kind", choices=KINDS); s.add_argument("--path", action="append", help="one more folder"); s.set_defaults(fn=cmd_set)
    s = sub.add_parser("status"); s.add_argument("name", nargs="?"); s.add_argument("--json", action="store_true"); s.add_argument("--all", action="store_true", help="include tabled, done and abandoned"); s.set_defaults(fn=cmd_status)
    s = sub.add_parser("item"); s.add_argument("name"); s.add_argument("op", choices=("add", "done", "drop")); s.add_argument("arg"); s.set_defaults(fn=cmd_item)
    s = sub.add_parser("forecast"); s.add_argument("name"); s.add_argument("--trials", type=int, default=10000); s.add_argument("--weeks", type=int, default=12); s.set_defaults(fn=cmd_forecast)
    s = sub.add_parser("review"); s.add_argument("name"); s.add_argument("--weeks", type=int); s.add_argument("--no-serve", action="store_true"); s.set_defaults(fn=cmd_review)
    s = sub.add_parser("traffic"); s.add_argument("path", nargs="?"); s.add_argument("--off", action="store_true"); s.set_defaults(fn=cmd_traffic)
    s = sub.add_parser("table"); s.add_argument("name"); s.add_argument("--revisit", help="YYYY-MM-DD; omit to table indefinitely"); s.add_argument("--wake", default=""); s.set_defaults(fn=cmd_table)
    s = sub.add_parser("park"); s.add_argument("name"); s.add_argument("--lot", required=True); s.add_argument("--note"); s.set_defaults(fn=cmd_park)
    s = sub.add_parser("abandon"); s.add_argument("name"); s.add_argument("--why", required=True); s.add_argument("--keep"); s.set_defaults(fn=cmd_abandon)
    s = sub.add_parser("done"); s.add_argument("name"); s.add_argument("--note"); s.set_defaults(fn=cmd_done)
    s = sub.add_parser("activate"); s.add_argument("name"); s.set_defaults(fn=cmd_activate)
    s = sub.add_parser("wip"); s.add_argument("n", nargs="?", type=int); s.set_defaults(fn=cmd_wip)
    s = sub.add_parser("serve"); s.add_argument("--port", type=int); s.add_argument("--own", action="store_true", help="its own server, not inside askwright's"); s.add_argument("--detach", action="store_true"); s.add_argument("--open", action="store_true"); s.set_defaults(fn=cmd_serve)
    s = sub.add_parser("up"); s.add_argument("--no-open", action="store_true"); s.set_defaults(fn=cmd_up)
    s = sub.add_parser("down"); s.set_defaults(fn=cmd_down)
    s = sub.add_parser("inbox"); s.add_argument("--json", action="store_true"); s.add_argument("--fresh", action="store_true"); s.add_argument("--source", action="append", help="one collector only (repeatable)"); s.add_argument("--metrics", action="store_true", help="weekly waiting count, minutes and median age, per project")
    s.set_defaults(fn=lambda a: sibling_module("inbox").cmd_inbox(a))
    s = sub.add_parser("tidy"); s.add_argument("--json", action="store_true"); s.add_argument("--all", action="store_true", help="show kept items too"); s.add_argument("--only", action="append", choices=("worktrees", "branches", "servers", "scratch"), help="one scanner only (repeatable)"); s.add_argument("--root", action="append", help="a folder that holds clones (default: tidy_roots in config.json)"); s.add_argument("--apply", action="store_true")
    s.set_defaults(fn=lambda a: sibling_module("tidy").cmd_tidy(a))
    s = sub.add_parser("shortcut"); s.set_defaults(fn=lambda a: print(json.dumps({"shortcut": str(write_shortcut())})))
    a = ap.parse_args(argv)
    try:
        a.fn(a)
    except Damaged as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
