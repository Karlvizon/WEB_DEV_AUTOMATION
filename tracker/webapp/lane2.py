"""Second build lane (user, 2026-12-16: "do 2 MLP at the same time but be carefull with the RAM usage and dont let the
laptop hang. Probably 90% of ram usage is enough").

While the Start queue runs, this lane builds ONE more new page in a second Claude run. Since 2026-12-22 (user: "I want it
to work in revision MLP and also in BLOGS") a lane also takes single-page MLP revisions ("fix") and, during a Blogs CMS
Start, blogs ("blog"). City batches and city revision groups stay in the main queue only. RAM guard, checked every few seconds:
  - lane 2 only STARTS when RAM is below START_BELOW (75%), so a second build's browsers have room;
  - at the cap (Settings "ram_cap", default 90%) every process of the lane-2 run is PAUSED (suspended), the main queue
    keeps going; it is resumed when RAM is back under cap - 8.
Windows only (RAM + suspend through the Windows API, no extra package); elsewhere the lane never starts.
"""
import ctypes
import re
import sys
import threading
import time
DWORD = ctypes.c_uint32   # = ctypes.DWORD; wintypes itself fails to import on some Mac Pythons (team package, 2026-12-18)
from datetime import datetime
from pathlib import Path

IS_WIN = sys.platform == "win32"
START_BELOW = 75
def _blank():
    return {"proc": None, "sid": None, "page": None, "started": None, "log": None, "paused": False, "paused_at": None,
            "pauses": 0, "ram": None, "ended": None, "code": None, "activity": None, "tokens": None, "result": None,
            "claude": True, "stream": None, "stopped_by_user": False, "limit_hit": False, "action": "build"}


LANE_ACTS = ("build", "fix", "blog")   # what an extra lane may take from the queue (2026-12-22: + revisions and blogs)


# extra runs beside the queue: Settings parallel_builds - 1 of them (user, 2026-12-16: 3 pages "within 1hr")
LANES = [_blank(), _blank()]
LANE = LANES[0]
USAGE = {"paused": False, "why": None, "pids": [], "at": None}   # usage pause of ALL runs
LOCK = threading.Lock()


# ---------------------------------------------------------------- Windows helpers
class _MEMSTAT(ctypes.Structure):
    _fields_ = [("dwLength", DWORD), ("dwMemoryLoad", DWORD), ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


class _PE32(ctypes.Structure):
    _fields_ = [("dwSize", DWORD), ("cntUsage", DWORD), ("th32ProcessID", DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", DWORD), ("cntThreads", DWORD),
                ("th32ParentProcessID", DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", DWORD),
                ("szExeFile", ctypes.c_char * 260)]


def ram_percent():
    """Physical memory in use, 0-100 (None when unknown)."""
    if not IS_WIN:
        return None
    m = _MEMSTAT()
    m.dwLength = ctypes.sizeof(_MEMSTAT)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        return None
    return round(100 - m.ullAvailPhys * 100 / m.ullTotalPhys, 1)


def tree(pid):
    """pid + every descendant (Claude -> node / python / Edge / browsers it started)."""
    if not IS_WIN or not pid:
        return []
    k = ctypes.windll.kernel32
    snap = k.CreateToolhelp32Snapshot(0x2, 0)
    if snap in (-1, 0xFFFFFFFF, None):
        return [pid]
    kids = {}
    try:
        e = _PE32()
        e.dwSize = ctypes.sizeof(_PE32)
        ok = k.Process32First(snap, ctypes.byref(e))
        while ok:
            kids.setdefault(e.th32ParentProcessID, []).append(e.th32ProcessID)
            ok = k.Process32Next(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    out, todo = [], [int(pid)]
    while todo:
        p = todo.pop()
        if p in out:
            continue
        out.append(p)
        todo += [c for c in kids.get(p, []) if c not in out and c != p]
    return out


def _suspend(pids, resume=False):
    if not IS_WIN:
        return 0
    k, nt, n = ctypes.windll.kernel32, ctypes.windll.ntdll, 0
    for p in pids:
        h = k.OpenProcess(0x0800, False, p)       # PROCESS_SUSPEND_RESUME
        if h:
            try:
                (nt.NtResumeProcess if resume else nt.NtSuspendProcess)(h)
                n += 1
            finally:
                k.CloseHandle(h)
    return n


# ---------------------------------------------------------------- the lane
def running(L=None):
    p = (L or LANE)["proc"]
    return p is not None and p.poll() is None


def _one(L, ram):
    r = running(L)
    return {"running": r, "page": L["page"] if r or L["ended"] else None, "sid": L["sid"], "started": L["started"],
            "ended": L["ended"], "paused": L["paused"] and r, "pauses": L["pauses"], "ram": ram,
            "activity": L.get("activity") if r else None,
            "action": L.get("action") or "build",
            "pct": (__import__("buildpct").progress(L.get("stream"), kind="blog") if L.get("action") == "blog"
                    else __import__("buildpct").progress(L.get("stream"))) if r else None}


def state():
    """For /api/state (header): the first extra run at the top level (older pages), every run in "lanes"."""
    with LOCK:
        ram = ram_percent()
        all_ = [_one(L, ram) for L in LANES]
        live = [x for x in all_ if x["running"]] or all_[:1]
        out = dict(live[0])
        out["lanes"] = [x for x in all_ if x["running"]]
        out["usage_paused"] = USAGE["why"] if USAGE["paused"] else None
        return out


def stop(plat):
    """Stop pressed: end every extra run too (resume first so taskkill can end a suspended tree cleanly)."""
    for L in LANES:
        p = L["proc"]
        if p is not None and p.poll() is None:
            L["stopped_by_user"] = True
            _suspend(tree(p.pid), resume=True)
            plat.kill_tree(p.pid)
    # 2026-12-28 bug scan: the runs a usage pause held are ended now - forget the pause, or the header kept saying
    # "paused" and the loop later "resumed" pids that may belong to other programs
    USAGE.update({"paused": False, "why": None, "pids": [], "at": None})


def lane_prompt(prompt, lean_on):
    """Same build prompt as the queue, made safe to run beside the other Claude run."""
    p = prompt
    for src in ("(sent from the MLP Tracker 'Start now' button)", "(sent from the MLP Tracker 'Fix it now' button)",
                "(sent from the Web Dev Tracker 'Build it' button)"):
        p = p.replace(src, "(sent from the MLP Tracker Start queue - SECOND LANE)")
    if lean_on:
        p = p.replace("webapp/qa_for_page.md", "webapp/qa_for_page-lane2.md")
    # the Now card / progress file belongs to the main run
    p = re.sub(r"Report progress at every step with: python progress\.py '[^']*' '<step>' '[^']*'\.\s*", "", p)
    p = re.sub(r"Report progress with: python progress\.py .*?\(steps: [^)]*\)\.\s*", "", p, flags=re.S)   # blog prompt
    return p.rstrip() + (
        " SECOND LANE (user, 2026-12-16): another Claude run is building a DIFFERENT page (or blog) at the same time on this PC. "
        "Never open, edit or delete that page's project folder or anything in another project. Keep it light on RAM: at "
        "most ONE browser (Edge / Playwright) open at a time and close it as soon as that check is done; no parallel "
        "image jobs; upscale only one image at a time. This run may be paused for a while when the PC's RAM is high - "
        "that is normal, just carry on.")


def pick(units, busy_sids):
    """The next unit the main queue has not taken, in queue order: [(action, sid, name)] -> (action, sid, name) or None.
    New pages, single-page revisions and blogs (LANE_ACTS); city batches / city revision groups stay in the main queue."""
    for act, sid, name in units:
        if act in LANE_ACTS and str(sid) not in busy_sids:
            return act, str(sid), name
    return None


def save(srv):
    """Running extra builds -> jobs/lanes.json, so a tracker restart reconnects them (RAM guard keeps working)."""
    keep = [{"slot": k, "pid": L["proc"].pid, "sid": L["sid"], "page": L["page"], "started": L["started"], "log": L["log"],
             "stream": L.get("stream"), "pauses": L["pauses"], "action": L.get("action") or "build"}
            for k, L in enumerate(LANES) if running(L)]
    try:
        (srv.JOBS / "lanes.json").write_text(__import__("json").dumps(keep), encoding="utf-8")
    except OSError:
        pass


def reattach(srv):
    try:
        keep = __import__("json").loads((srv.JOBS / "lanes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    for j in keep:
        if srv.plat.exit_code(j["pid"]) is not None or not (0 <= j.get("slot", 0) < len(LANES)):
            continue
        if "claude" not in srv.plat.process_name(j["pid"]):   # the id now belongs to another program (2026-12-28)
            continue
        L = LANES[j["slot"]]
        L.update({"proc": srv.PidProc(j["pid"]), "sid": j["sid"], "page": j["page"], "started": j["started"], "log": j["log"],
                  "stream": j.get("stream"), "pauses": j.get("pauses", 0), "ended": None, "paused": False,
                  "action": j.get("action") or "build"})
        _suspend(tree(j["pid"]), resume=True)              # never leave a run suspended across a restart
        if j.get("stream"):
            try:
                srv.features.follow_stream(L["proc"], j["stream"], j["log"], L, replay=True)
            except Exception:
                pass
        srv.log_history(f"Tracker restarted: reconnected the extra build of {j['page']}")


def loop(srv):
    """Background thread. srv = the server module (CHAIN, JOB, queue_units, build_prompt, ...)."""
    if not IS_WIN:
        return
    last_start = 0
    try:
        reattach(srv)
    except Exception as e:
        srv.log_history(f"Extra builds not reconnected ({type(e).__name__})")
    while True:
        time.sleep(5)
        try:
            cap = float(srv.settings.get("ram_cap") or 90)
            ram = ram_percent() or 0
            live = [L for L in LANES if running(L)]
            # USAGE pause (user, 2026-12-16: "Dont let it stop just make sure that it will not exceed over 90%"):
            # at stop% - 1 every Claude run (main + extras) is suspended, not killed; resumed after that window resets
            u = srv.features.claude_usage() or {}
            lim = srv.features.stop_percent() - 1
            hot = [k for k, w in u.items() if k in ("five_hour", "seven_day") and w.get("used", 0) >= lim and not w.get("reset_passed")]
            if srv.settings.get("usage_pause") is False:      # switched off: never pause for usage (and let go of a pause)
                hot = []
            mp = srv.JOB.get("proc")
            runs = [p for p in [mp] + [L["proc"] for L in live] if p is not None and p.poll() is None]
            if hot and not USAGE["paused"] and runs:
                n = sum(_suspend(tree(p.pid)) for p in runs)
                USAGE.update({"paused": True, "why": hot[0], "pids": [p.pid for p in runs], "at": time.time()})
                srv.log_history(f"Claude usage at {u[hot[0]].get('used')}% ({hot[0]}) - all {len(runs)} build(s) PAUSED, not stopped "
                                f"({n} processes); they go on by themselves after the reset")
            elif USAGE["paused"] and not hot:
                for pid in USAGE["pids"]:
                    _suspend(tree(pid), resume=True)
                srv.log_history("Claude usage window reset - the paused build(s) go on")
                USAGE.update({"paused": False, "pids": []})
            if USAGE["paused"]:
                continue
            # RAM guard: pause the NEWEST running extra first, one per check; resume the oldest paused one first
            if ram >= cap:
                go = [L for L in live if not L["paused"]]
                if go:
                    L = max(go, key=lambda x: x["started"] or "")
                    n = _suspend(tree(L["proc"].pid))
                    L.update({"paused": True, "paused_at": time.time(), "pauses": L["pauses"] + 1})
                    srv.log_history(f"Extra build paused ({L['page']}): RAM {ram:.0f}% >= {cap:.0f}% - {n} process(es)")
            elif ram < cap - 8:
                held = [L for L in live if L["paused"]]
                if held:
                    L = min(held, key=lambda x: x["started"] or "")
                    _suspend(tree(L["proc"].pid), resume=True)
                    L["paused"] = False
                    srv.log_history(f"Extra build resumed ({L['page']}): RAM {ram:.0f}%")
            for L in LANES:                                    # an extra run just ended
                p = L["proc"]
                if p is not None and not running(L) and L["ended"] is None:
                    L.update({"ended": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "code": p.returncode, "paused": False})
                    srv.log_history(f"Extra build finished {L['page']} (exit {p.returncode})")
                    save(srv)                                  # drop it from lanes.json, so its old id is never reused
                    threading.Thread(target=lambda: srv.subprocess.run([srv.sys.executable, "-I", str(srv.HERE / "build_mlp_tracker.py")],
                                     cwd=str(srv.HERE), capture_output=True), daemon=True).start()
            slots = max(0, min(len(LANES), int(srv.settings.get("parallel_builds") or 1) - 1))
            free = [L for L in LANES[:slots] if not running(L)]
            if not free or not srv.CHAIN["on"]:
                continue
            if not srv.automation_running() or not srv.job_state()["proc_running"]:
                continue
            if any(L.get("stopped_by_user") and L["ended"] is None for L in LANES):
                continue
            if ram >= START_BELOW or time.time() - last_start < 120 or any(L["paused"] for L in live):
                continue
            if srv.features.claude_limit_hit():
                continue
            busy = {str(srv.JOB.get("sid"))} | {str(t[1]) for t in srv.CHAIN["tried"]} | {str(L["sid"]) for L in live}
            cms = srv.CHAIN.get("cms")                           # Blogs Start: that CMS's blogs; else the MLP queue
            nxt = pick(srv.blog_units(cms) if cms else srv.queue_units(), busy)
            if not nxt:
                continue
            last_start = time.time()
            act, sid, name = nxt
            start(srv, sid, name, lane=free[0], act=act)
        except Exception as e:   # never let the loop die
            try:
                srv.log_history(f"Extra build error: {type(e).__name__}: {e}"[:200])
            except Exception:
                pass


def start(srv, sid, name, lane=None, finish=False, act="build"):
    L = lane or LANE
    if finish:                                               # "Finish it" in an extra lane
        name, prompt = srv.finish_prompt(sid)
    elif act == "fix":                                       # single-page MLP revision (2026-12-22)
        name, prompt = srv.fix_prompt(sid)
    elif act == "blog":                                      # blog of a Blogs CMS Start (2026-12-22): sid = monday URL
        name, prompt = srv.blogs.build_prompt(sid)
    else:
        name, prompt = srv.build_prompt(sid)
    srv.CHAIN["tried"].append([act, sid])                   # the main queue must not pick the same page / blog
    if not prompt:
        srv.log_history(f"Extra lane skipped {name or sid}: no prompt (not found or not automatable)")
        return
    try:
        srv.features.write_dealer_lessons()
    except Exception:
        pass
    lean_on = False
    if act != "blog":                                        # blogs have no QA lean files
        try:
            all_items = srv.read_json(srv.STATE, {}).get("items", [])
            run_items = [i for i in all_items if str(i["subitem_id"]) == str(sid)]
            qa_src = Path(srv.qa_file())
            dealers = {str(i.get("dealer") or "").lower() for i in all_items + srv.read_json(srv.HERE / "mlp_data.json", {}).get("approved", [])}
            if run_items and qa_src.exists():
                (srv.APP / f"qa_for_page-lane{LANES.index(L) + 2}.md").write_text(
                    srv.lean.qa_for_page(qa_src.read_text(encoding="utf-8"), run_items, dealers, str(qa_src)), encoding="utf-8")
                if srv.lean.BUILD_MD.exists():
                    prompt, lean_on = srv.lean.lean_prompt(prompt, srv.qa_file()), True
        except Exception as e:
            srv.log_history(f"Second lane: lean files not written ({type(e).__name__}) - this run reads the full files")
    prompt = lane_prompt(prompt, lean_on).replace("webapp/qa_for_page-lane2.md", f"webapp/qa_for_page-lane{LANES.index(L) + 2}.md")
    tools = srv.PROMPTS["start"][1] + ["mcp__claude_ai_Google_Drive__download_file_content", "mcp__claude_ai_Google_Drive__get_file_metadata"]
    if lean_on:
        tools = tools + ["Agent", "Task"]
    turns = {"fix": 250, "blog": 150}.get("finish" if finish else act, 300)   # same as the main queue's runs
    cmd = [srv.CLAUDE, "-p", prompt, "--allowedTools", " ".join(tools), "--max-turns", str(turns)]
    kind = "finish" if finish else act
    srv.JOBS.mkdir(exist_ok=True)
    log = srv.JOBS / f"{datetime.now():%Y%m%d-%H%M%S}-{kind}-lane{LANES.index(L) + 2}.log"
    log.write_text(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {kind} (extra lane) started by the Start queue\n\n", encoding="utf-8")
    with LOCK:
        L.update({"sid": sid, "page": name, "action": "build" if finish else act, "started": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                  "log": str(log), "ended": None, "code": None, "paused": False, "stopped_by_user": False, "limit_hit": False,
                  "result": None})
    p = srv.features.start_claude(cmd, log, L)
    with LOCK:
        L["proc"] = p
    save(srv)
    what = {"fix": "the revision of", "blog": "the blog"}.get(act, "building") if not finish else "finishing"
    srv.log_history(f"Extra lane: Claude started {what} {name} at the same time as the queue (RAM {ram_percent() or 0:.0f}%)")
    return name


def finish_in_lane(srv, sid):
    """Finish it for a page whose run was lost, in a free extra lane, beside the main run (2026-12-16: "work faster")."""
    if any(running(L) and str(L["sid"]) == str(sid) for L in LANES):
        return {"error": "an extra build is already working on this page"}
    if str(srv.JOB.get("sid")) == str(sid) and srv.job_state()["proc_running"]:
        return {"error": "the main run is already working on this page"}
    free = [L for L in LANES if not running(L)]
    if not free:
        return {"error": "both extra lanes are busy"}
    if (ram_percent() or 0) >= START_BELOW:
        return {"error": f"RAM is {ram_percent():.0f}% - an extra run only starts under {START_BELOW}%"}
    name = start(srv, str(sid), None, lane=free[0], finish=True)
    if not name:   # 2026-12-28: start() found no prompt - was replied as "Finishing None ..."
        return {"error": "page not found in the tracker - nothing to finish"}
    return {"ok": True, "msg": f"Finishing {name} in an extra lane"}
