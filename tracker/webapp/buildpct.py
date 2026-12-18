"""Build progress in % for a Claude run (user, 2026-12-16: "put percentage on what percentage does the MLP status").

Read from the run's own stream file (what Claude actually runs), so it works for the main run and the extra builds
alike, whatever the prompt said about progress.py. Each milestone below = a fixed %; the highest one reached counts.
While building the page (the long part) the % creeps up with time, so it never looks stuck. A small cache keeps
reading cheap: only the new part of the file is read on each poll.
"""
import json
import os
import re
import time
from datetime import datetime, timezone

TS = re.compile(rb'"timestamp":"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)')

# (needle in the tool call, lowercased) -> % reached. Order = order of the build.
STEPS = [
    ("build.md", 5, "Reading the rules"),
    ("brief.json", 8, "Reading the brief"),
    ("checklist.md", 10, "Reading QA's points"),
    ("outline", 12, "Reading the Figma"),
    ("google_drive", 15, "Reading the content doc"),
    ("prep_images", 20, "Preparing the images"),
    ("upscale", 22, "Preparing the images"),
    ("write:preview.html", 30, "Building the page"),
    ("run:seo_fix", 60, "SEO auto-fix"),
    ("run:qa_sweep", 68, "QA check"),
    ("run:final_mobile_check", 78, "Final mobile check"),
    ("run:beforeafter", 88, "Before / after pictures"),
    ("run:production.py pack|production.py\\\\?\" pack", 93, "Upload pack"),
    ("run:build_mlp_tracker.py --note|build_mlp_tracker.py\\\\?\" --note", 96, "Writing the note"),
    ("run:claude is done", 100, "Done"),
]
BUILD_FROM, BUILD_TO, BUILD_MIN = 30, 58, 25     # 30% -> 58% over ~25 minutes of page building (until the SEO fix)
# blogs (user, 2026-12-16: "put status on the blogs when claude is doing it") - steps of blogs.build_prompt
BLOG_STEPS = [
    ("google_drive", 10, "Reading the doc"),
    ("document.xml", 20, "Reading the bold text"),
    ("images/original", 30, "Images"),
    ("images/webp", 40, "Images"),
    ("write:preview.html", 50, "Building the HTML"),
    ("write:cms.html", 65, "Building the HTML"),
    ("run:blogs\\.py\"? check", 80, "Blog check"),
    ("run:progress\\.py[^\\n]*'done'", 100, "Done"),
]
CREEP = {"page": (BUILD_FROM, BUILD_TO, BUILD_MIN), "blog": (50, 64, 8)}
_CACHE = {}


def _scan(path, kind="page"):
    steps = BLOG_STEPS if kind == "blog" else STEPS
    frm = CREEP[kind][0]
    c = _CACHE.setdefault(path, {"off": 0, "pct": 1, "label": "Starting", "since": time.time()})
    try:
        size = os.path.getsize(path)
    except OSError:
        return c
    if size < c["off"]:                       # a new file under the same name: start again
        c.update({"off": 0, "pct": 1, "label": "Starting", "since": time.time()})
    if size == c["off"]:
        return c
    with open(path, "rb") as f:
        f.seek(c["off"])
        chunk = f.read()
    end = chunk.rfind(b"\n")
    if end < 0:
        return c
    c["off"] += end + 1
    for line in chunk[:end].splitlines():
        m = TS.search(line)                       # latest event time in the file (UTC) - survives a tracker restart
        if m:
            try:
                c["t"] = datetime.strptime(m.group(1).decode()[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
            except ValueError:
                pass
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") != "assistant":
            continue
        for part in (ev.get("message") or {}).get("content") or []:
            if part.get("type") != "tool_use":
                continue
            name = str(part.get("name") or "").lower()
            txt = (name + " " + json.dumps(part.get("input") or {})).lower()
            if kind == "blog":                            # Windows paths: images\\webp -> images/webp
                txt = txt.replace("\\\\", "/")
            for needle, pct, label in steps:
                if needle.startswith("write:"):           # only WRITING this project's page counts, not reading another one
                    hit = name in ("write", "edit") and needle[6:] in txt or ("gen.py" in txt and name in ("bash", "powershell"))
                elif needle.startswith("run:"):           # only when a command RUNS it (python / node), not a file that mentions it
                    cmd = str((part.get("input") or {}).get("command") or "").lower()
                    m = re.search(r"(python|node|py)\b[^\n;&|]*?(" + needle[4:] + ")", cmd) if name in ("bash", "powershell") else None
                    line = cmd[cmd.rfind("\n", 0, m.start()) + 1:m.start()] if m else ""
                    hit = bool(m) and not re.search(r"printf|echo|cat\s*>|<<|>\s*\S+\.(sh|py|txt)", line) \
                        if "claude is done" not in needle else (name in ("bash", "powershell") and "--set" in cmd and "claude is done" in cmd)
                else:
                    hit = needle in txt
                if hit and pct > c["pct"]:
                    if pct >= frm and c["pct"] < frm:
                        c["since"] = c.get("t") or time.time()   # page building started at this event
                    c.update({"pct": pct, "label": label})
    return c


# any other Claude run (user, 2026-12-16: "every time that claude is doing something put a progress percentage"):
# SEO audits, chat replies, ... have no fixed steps, so the % grows with each step Claude takes (never 100 until done)
# and the label says what it is doing now
_GEN = {}


def _what(name, inp):
    name = str(name or "").lower()
    cmd = str((inp or {}).get("command") or "").lower()
    if name in ("read", "glob", "grep") or name.startswith("mcp__claude_ai_google") or "read" in name.split("__")[-1]:
        return "Reading"
    if name in ("write", "edit", "notebookedit"):
        return "Editing files"
    if name in ("bash", "powershell"):
        return "Checking the page" if any(x in cmd for x in ("qa_sweep", "final_mobile", "seo_audit", "linkcheck")) else "Running a command"
    if "figma" in name:
        return "Reading the Figma"
    if name.startswith("web"):
        return "Looking it up online"
    return "Working"


def step_pct(steps, ended=False, k=20):
    """% from a step count: 5% at the start, ~60% after k steps, near 95% after 3k - 100 only when the run ended."""
    import math
    return 100 if ended else int(5 + 90 * (1 - math.exp(-steps / k)))


def generic(stream_path, ended=False, k=20):
    """{"pct", "label"} for a run without fixed steps, read from its stream file."""
    if not stream_path:
        return None
    p = str(stream_path)
    c = _GEN.setdefault(p, {"off": 0, "n": 0, "label": "Starting"})
    try:
        size = os.path.getsize(p)
    except OSError:
        size = 0
    if size < c["off"]:
        c.update({"off": 0, "n": 0, "label": "Starting"})
    if size > c["off"]:
        with open(p, "rb") as f:
            f.seek(c["off"])
            chunk = f.read()
        end = chunk.rfind(b"\n")
        if end >= 0:
            c["off"] += end + 1
            for line in chunk[:end].splitlines():
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                if ev.get("type") != "assistant":
                    continue
                for part in (ev.get("message") or {}).get("content") or []:
                    if part.get("type") == "tool_use":
                        c["n"] += 1
                        c["label"] = _what(part.get("name"), part.get("input"))
    return {"pct": step_pct(c["n"], ended, k), "label": "Done" if ended else c["label"]}


def progress(stream_path, ended=False, kind="page"):
    """{"pct": 0-100, "label": step} for a run, or None without a stream file."""
    if not stream_path:
        return None
    c = _scan(str(stream_path), kind)
    pct, label = c["pct"], c["label"]
    frm, to, mins = CREEP[kind]
    if frm <= pct < to:          # building the page / blog HTML: creep up with time
        pct = min(to - 1, frm + (to - frm) * (time.time() - c["since"]) / (mins * 60))
    if ended and pct < 100 and label == "Done":
        pct = 100
    return {"pct": int(pct), "label": label}
