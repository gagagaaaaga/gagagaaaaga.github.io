#!/usr/bin/python3
"""Check fix/learned.json, the AI agent's notebook, before it is published.

    python3 agent/check_learned.py

Prints "OK" and exits 0 when everything is valid. Otherwise lists every
problem and exits 1, including advice that looks unsafe to do yourself
(opening the electrical panel, gas line work, refrigerant...): move that to
"pro" or reword it.
Uses only the Python standard library.
"""

import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEARNED = ROOT / "fix" / "learned.json"
DATA = ROOT / "fix" / "data.js"

CATS = {"net", "elec", "plumb", "hvac", "appl", "house"}
URGENCY = {"now", "soon", "whenever"}
DIFFICULTY = {"Easy", "Medium", "Pro"}
RESULTS = {"added", "updated", "skipped"}
MARKS = {"right", "partly", "wrong", "unsafe"}
FROM = {"queue", "fixer"}
ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SUB_RE = re.compile(r"^[A-Za-z0-9_]{2,21}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TAG_RE = re.compile(r"<\s*[a-zA-Z/!]")
PRIVATE_IP_RE = re.compile(r"\b(?:10\.\d+|172\.(?:1[6-9]|2\d|3[01])|192\.168)\.\d+\.\d+\b")
COMMON_ROUTER_IPS = {"192.168.0.1", "192.168.1.1", "192.168.1.254", "10.0.0.1", "192.168.100.1", "10.0.0.138", "192.168.0.254", "192.168.2.1", "192.168.86.1", "192.168.68.1", "192.168.50.1"}

# Words that mean a guide must carry a safety note.
NEEDS_SAFETY = re.compile(r"\b(gas|propane|breaker|wiring|wires?|outlet|volts?|240|carbon monoxide|co alarm|electrical panel|capacitor|scald\w*)\b", re.I)
# Advice the agent must not give as a do-it-yourself step. Mentions inside
# "pro" (call a pro) or "safety" are fine; anywhere else they fail the check.
RED_FLAGS = [
    (re.compile(r"\bremove (the )?(panel|breaker box|dead ?front) cover\b", re.I), "opening the electrical panel"),
    (re.compile(r"\b(bypass|jumper|jump) (the )?(limit|safety|rollout|pressure|float|door) switch\b", re.I), "bypassing a safety switch"),
    (re.compile(r"\b(add|recharge|top off|refill)\w* (the )?(refrigerant|freon)\b", re.I), "handling refrigerant"),
    (re.compile(r"\b(adjust|loosen|unwind|wind|replace) (the )?(torsion )?spring", re.I), "garage door spring work"),
    (re.compile(r"\b(tighten|loosen|disconnect|cut|cap) (the )?gas (line|pipe|fitting)\b", re.I), "gas line work"),
    (re.compile(r"\bwhile (it'?s |it is )?(still )?(on|live|energi[sz]ed|plugged in)\b", re.I), "working on something live"),
    # Some accepted answers in Fixer's reading suggest acid for clogged drains.
    (re.compile(r"\b(hydrochloric|muriatic|sulfuric|sulphuric) acid\b", re.I), "using strong acid"),
]

errors, warnings = [], []


def err(where, msg):
    errors.append(f"{where}: {msg}")


def text(v, where, maxlen=600, required=True):
    if not isinstance(v, str):
        err(where, "must be text")
        return ""
    if required and not v.strip():
        err(where, "must not be empty")
    if len(v) > maxlen:
        err(where, f"too long ({len(v)} characters, max {maxlen})")
    if TAG_RE.search(v):
        err(where, "must not contain HTML tags")
    for ip in PRIVATE_IP_RE.findall(v):
        if ip not in COMMON_ROUTER_IPS:
            err(where, f"contains a home network address ({ip}); keep personal details out")
    return v


def text_list(v, where, lo, hi, maxlen=600):
    if not isinstance(v, list):
        err(where, "must be a list")
        return []
    if not lo <= len(v) <= hi:
        err(where, f"needs {lo} to {hi} items, has {len(v)}")
    return [text(s, f"{where}[{i}]", maxlen) for i, s in enumerate(v)]


def sources(v, where, lo):
    if not isinstance(v, list) or len(v) < lo:
        err(where, f"needs at least {lo} source(s) that you actually read")
        return
    urls = set()
    for i, s in enumerate(v):
        w = f"{where}[{i}]"
        if not isinstance(s, dict):
            err(w, "must be {\"title\": ..., \"url\": ...}")
            continue
        text(s.get("title"), w + ".title", 200)
        u = s.get("url")
        if not isinstance(u, str) or not re.match(r"^https://[^\s\"'<>]+$", u):
            err(w + ".url", "must be a full https:// link")
        elif u in urls:
            err(w + ".url", "is listed twice")
        else:
            urls.add(u)


def iso(v, where):
    if not isinstance(v, str) or not DATE_RE.match(v):
        err(where, "must be a date like 2026-12-19")
        return None
    try:
        d = date.fromisoformat(v)
    except ValueError:
        err(where, "is not a real date")
        return None
    if d > date.today() + timedelta(days=1):
        err(where, "is in the future")
    return d


def check_guide(g, i, taken):
    w = f"guides[{i}]"
    if not isinstance(g, dict):
        err(w, "must be an object")
        return
    gid = g.get("id")
    w = f"guide '{gid}'" if isinstance(gid, str) else w
    if not isinstance(gid, str) or not ID_RE.match(gid):
        err(w, "id must be lowercase words joined by dashes, like sonos-offline")
    elif gid in taken:
        err(w, "id is already used by another guide")
    else:
        taken.add(gid)
    if g.get("cat") not in CATS:
        err(w, f"cat must be one of {sorted(CATS)}")
    if g.get("urgency") not in URGENCY:
        err(w, f"urgency must be one of {sorted(URGENCY)}")
    if g.get("difficulty") not in DIFFICULTY:
        err(w, f"difficulty must be one of {sorted(DIFFICULTY)}")
    icon = g.get("icon")
    if not isinstance(icon, str) or not 1 <= len(icon) <= 8 or TAG_RE.search(icon):
        err(w + ".icon", "must be one emoji")
    text(g.get("title"), w + ".title", 80)
    text(g.get("summary"), w + ".summary", 300)
    text(g.get("time"), w + ".time", 30)
    text(g.get("q"), w + ".q", 120)
    text_list(g.get("aliases"), w + ".aliases", 3, 20, 60)
    safety = text_list(g.get("safety"), w + ".safety", 0, 6)
    text_list(g.get("checks"), w + ".checks", 0, 6)
    tips = text_list(g.get("tips"), w + ".tips", 1, 8)
    pro = text_list(g.get("pro"), w + ".pro", 0, 6)
    steps = g.get("steps")
    step_text = []
    if not isinstance(steps, list) or not 3 <= len(steps) <= 10:
        err(w + ".steps", "needs 3 to 10 steps")
    else:
        for j, s in enumerate(steps):
            if not isinstance(s, list) or len(s) != 2:
                err(f"{w}.steps[{j}]", "must be [\"short title\", \"what to do\"]")
                continue
            step_text.append(text(s[0], f"{w}.steps[{j}][0]", 90))
            step_text.append(text(s[1], f"{w}.steps[{j}][1]", 700))
    subs = g.get("subs")
    if not isinstance(subs, list) or len(subs) > 4 or any(not isinstance(s, str) or not SUB_RE.match(s) for s in subs):
        err(w + ".subs", "must be up to 4 subreddit names without r/, like HomeNetworking")
    iso(g.get("added"), w + ".added")
    sources(g.get("sources"), w + ".sources", 2)

    diy = " ".join([str(g.get("summary", ""))] + [str(x) for x in g.get("checks", []) if isinstance(x, str)] + step_text + [t for t in tips if isinstance(t, str)])
    everything = diy + " " + " ".join(s for s in safety + pro if isinstance(s, str))
    if NEEDS_SAFETY.search(everything) and not safety:
        err(w + ".safety", "this guide mentions electricity, gas, CO or scalding water, so it needs at least one safety note")
    if g.get("urgency") == "now" and not safety:
        err(w + ".safety", "urgent guides need a safety note that says what to do first")
    for rx, what in RED_FLAGS:
        if rx.search(diy):
            err(w, f"looks like it tells people to do '{what}' themselves. Move that to 'pro' or reword it")


def check_update(u, i, ids):
    w = f"updates[{i}]"
    if not isinstance(u, dict):
        err(w, "must be an object")
        return
    if u.get("guide") not in ids:
        err(w + ".guide", "must be the id of an existing guide")
    iso(u.get("date"), w + ".date")
    text_list(u.get("tips"), w + ".tips", 1, 5)
    sources(u.get("sources"), w + ".sources", 1)


def check_check(c, i):
    """One report card: the research agent's grades for Fixer's homework."""
    w = f"checks[{i}]"
    if not isinstance(c, dict):
        err(w, "must be an object")
        return
    iso(c.get("date"), w + ".date")
    if not isinstance(c.get("lap"), int) or c["lap"] < 0:
        err(w + ".lap", "must be Fixer's lap number")
    text(c.get("handoff"), w + ".handoff", 40)
    text(c.get("summary"), w + ".summary", 400)
    grades = c.get("grades")
    if not isinstance(grades, list) or not 1 <= len(grades) <= 5:
        err(w + ".grades", "needs 1 to 5 graded answers")
        return
    for j, g in enumerate(grades):
        gw = f"{w}.grades[{j}]"
        if not isinstance(g, dict):
            err(gw, "must be an object")
            continue
        extra = set(g) - {"id", "topic", "question", "mark", "note", "url"}
        if extra:
            # Never copy Fixer's own answer into the notebook: the site must not show its advice.
            err(gw, f"unexpected keys {sorted(extra)}; don't include Fixer's answer itself")
        text(g.get("id"), gw + ".id", 40)
        text(g.get("topic"), gw + ".topic", 80)
        text(g.get("question"), gw + ".question", 200)
        if g.get("mark") not in MARKS:
            err(gw + ".mark", f"must be one of {sorted(MARKS)}")
        note = text(g.get("note"), gw + ".note", 400)
        for rx, what in RED_FLAGS:
            if isinstance(note, str) and rx.search(note):
                err(gw + ".note", f"reads like do-it-yourself '{what}'; say to call a pro instead")
        u = g.get("url")
        if u is not None and (not isinstance(u, str) or not re.match(r"^https://[^\s\"'<>]+$", u)):
            err(gw + ".url", "must be a full https:// link (the real answer's page)")


def check_lesson(l, i, ids):
    """One of Fixer's lessons that the research agent checked and passed on."""
    w = f"fixer_lessons[{i}]"
    if not isinstance(l, dict):
        err(w, "must be an object")
        return
    extra = set(l) - {"date", "lap", "topic", "tip", "url", "guide"}
    if extra:
        err(w, f"unexpected keys {sorted(extra)}; don't include Fixer's answer or the lesson text itself")
    iso(l.get("date"), w + ".date")
    if type(l.get("lap")) is not int or l["lap"] < 0:
        err(w + ".lap", "must be Fixer's lap number")
    text(l.get("topic"), w + ".topic", 80)
    tip = text(l.get("tip"), w + ".tip", 300)
    for rx, what in RED_FLAGS:
        if isinstance(tip, str) and rx.search(tip):
            err(w + ".tip", f"reads like do-it-yourself '{what}'; leave this lesson out")
    u = l.get("url")
    if not isinstance(u, str) or not re.match(r"^https://[^\s\"'<>]+$", u):
        err(w + ".url", "must be the lesson's full https:// link")
    if "guide" in l and l["guide"] not in ids:
        err(w + ".guide", "must be the id of an existing guide (or leave it out)")


def check_log(e, i, ids):
    w = f"log[{i}]"
    if not isinstance(e, dict):
        err(w, "must be an object")
        return
    iso(e.get("date"), w + ".date")
    text(e.get("topic"), w + ".topic", 160)
    text(e.get("summary"), w + ".summary", 400)
    if e.get("result") not in RESULTS:
        err(w + ".result", f"must be one of {sorted(RESULTS)}")
    if "from" in e and e["from"] not in FROM:
        err(w + ".from", f"must be one of {sorted(FROM)} (where the topic came from)")
    if "fixer_leads" in e and (type(e["fixer_leads"]) is not int or not 0 <= e["fixer_leads"] <= 20):
        err(w + ".fixer_leads", "must be how many sources came from Fixer's leads (0 to 20)")
    if e.get("result") in ("added", "updated") and e.get("guide") not in ids:
        err(w + ".guide", "must name the guide that was added or updated")


def main():
    try:
        raw = LEARNED.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, ValueError) as e:
        print(f"FAIL: fix/learned.json can't be read as JSON: {e}")
        return 1
    if len(raw) > 1_000_000:
        err("fix/learned.json", "is over 1 MB; keep entries short")
    builtin = set(re.findall(r'^\s*id: "([a-z0-9-]+)",', DATA.read_text(encoding="utf-8"), re.M))
    if len(builtin) < 10:
        err("fix/data.js", "couldn't read the built-in guide ids")

    shapes = {"agent": dict, "queue": list, "log": list, "checks": list, "fixer_lessons": list, "guides": list, "updates": list}
    for key, typ in shapes.items():
        if not isinstance(data.get(key), typ):
            err(key, f"must be a {'list' if typ is list else 'object'}")
    extra = set(data) - set(shapes)
    if extra:
        err("fix/learned.json", f"unexpected top-level keys {sorted(extra)}")
    if errors:
        return report()

    for k in ("name", "title", "schedule", "started"):
        text(data["agent"].get(k), f"agent.{k}", 120)

    taken = set(builtin)
    for i, g in enumerate(data["guides"]):
        check_guide(g, i, taken)
    ids = taken
    for i, u in enumerate(data["updates"]):
        check_update(u, i, ids)
    for i, e in enumerate(data["log"]):
        check_log(e, i, ids)
    for i, c in enumerate(data["checks"]):
        check_check(c, i)
    for i, l in enumerate(data["fixer_lessons"]):
        check_lesson(l, i, ids)
    per_lap, urls = {}, set()
    for l in data["fixer_lessons"]:
        if isinstance(l, dict):
            per_lap[l.get("lap")] = per_lap.get(l.get("lap"), 0) + 1
            if l.get("url") in urls:
                err("fixer_lessons", f"the same lesson is passed on twice ({l.get('url')})")
            urls.add(l.get("url"))
    for lap, n in per_lap.items():
        if n > 4:
            err("fixer_lessons", f"pass on at most 4 lessons per lap (lap {lap} has {n})")
    laps = [c.get("lap") for c in data["checks"] if isinstance(c, dict)]
    if len(laps) != len(set(laps)):
        err("checks", "the same Fixer lap is graded twice")
    dates = [e.get("date") for e in data["log"] if isinstance(e, dict) and isinstance(e.get("date"), str)]
    if dates != sorted(dates):
        err("log", "entries must be in date order, oldest first (add new ones at the end)")

    if len(data["queue"]) > 40:
        err("queue", "keep 40 topics or fewer")
    seen = set()
    for i, q in enumerate(data["queue"]):
        w = f"queue[{i}]"
        if not isinstance(q, dict):
            err(w, "must be {\"topic\": ..., \"cat\": ...}")
            continue
        t = text(q.get("topic"), w + ".topic", 120)
        if q.get("cat") not in CATS:
            err(w + ".cat", f"must be one of {sorted(CATS)}")
        key = t.strip().lower()
        if key in seen:
            err(w, "topic is queued twice")
        seen.add(key)
    return report(data)


def report(data=None):
    for wmsg in warnings:
        print("WARNING:", wmsg)
    if errors:
        print(f"FAIL: {len(errors)} problem(s) in fix/learned.json")
        for e in errors:
            print(" -", e)
        return 1
    print(f"OK: {len(data['guides'])} learned guides, {len(data['updates'])} updates, "
          f"{len(data['log'])} study sessions logged, {len(data['checks'])} report cards for Fixer, "
          f"{len(data['fixer_lessons'])} lessons passed on from Fixer, "
          f"{len(data['queue'])} topics queued.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
