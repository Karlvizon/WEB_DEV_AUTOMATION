"""Nothing is "Claude is done" with a QA FIX line open (user, 2026-12-22: "make sure that when it is done it is good to
post" - two Crosstrek pages were marked done with "QA: 1 FIX" because the run kept a duplicate disclaimer "on purpose").

check(folder)  -> list of FIX lines for the page file as it is now: the QA sweep + the Final mobile check. A clean or known
                  result for the same file and the same rules is reused, so this only costs time when something changed.
known(folder)  -> FIX lines already saved for the page as it is now (runs nothing), None when there is no result for it.
"""
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import settings

HERE = Path(__file__).resolve().parent
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _qa():
    return Path(settings.get("toolkit_root")) / "tools" / "qa"


def _read(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def page_mtime(folder):
    try:
        return int((Path(folder) / "preview.html").stat().st_mtime)
    except (OSError, TypeError):
        return None


def rules_mtime():
    return max([int((_qa() / n).stat().st_mtime) for n in ("qa_sweep.js", "final_mobile_check.js", "dealer_checks.js") if (_qa() / n).exists()] or [0])


def _run(script, folder):
    """(FIX lines, number of lines) or an error line - a check that did not run is never a pass."""
    try:
        r = subprocess.run(["node", str(_qa() / script), str(Path(folder).resolve())], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=300, creationflags=NOWIN)
    except (OSError, subprocess.TimeoutExpired) as e:
        return [f"{script} did not finish ({type(e).__name__}) - run it again"]
    lines = [l.strip() for l in (r.stdout or "").splitlines()]
    if any(l.startswith("ERROR") for l in lines) or not any(l.startswith(("OK", "FIX", "RESULT")) for l in lines):
        return [f"{script} did not run: {((r.stderr or '') + ' '.join(lines))[-200:].strip()}"]
    return [l[3:].strip() for l in lines if l.startswith("FIX")]


def check(folder):
    m = page_mtime(folder)
    if m is None:            # no page file (a CMS-only step such as the site map) - nothing to check
        return []
    out = Path(folder) / "qa" / "done-check.json"
    old = _read(out)
    if old.get("mtime") == m and int(old.get("rules") or 0) >= rules_mtime() and not old.get("fixes"):
        return []
    rules = rules_mtime()
    with ThreadPoolExecutor(2) as ex:
        a, b = ex.submit(_run, "qa_sweep.js", folder), ex.submit(_run, "final_mobile_check.js", folder)
        fixes = a.result() + ["Phone: " + x for x in b.result()]
    try:
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps({"at": f"{datetime.now():%Y-%m-%d %H:%M:%S}", "mtime": m, "rules": rules, "fixes": fixes}, indent=1), encoding="utf-8")
    except OSError:
        pass
    return fixes


def known(folder):
    m = page_mtime(folder)
    if m is None:
        return None
    # 2026-12-28: each part from its own newest result. qa-sweep.json has no phone check, so a newer clean sweep used to
    # hide the open "Phone:" FIX lines of done-check.json / the tracker's record (the newest file won as a whole).
    # Sweep part = newest result of any kind; phone part = newest result that ran the Final mobile check.
    sweep = (_read(Path(folder) / "qa" / "qa-sweep.json"), False)
    done = (_read(Path(folder) / "qa" / "done-check.json"), True)
    res = _read(HERE / "webapp" / "qa_results.json").get(str(folder)) or {}
    rs = [(r, ph) for r, ph in (sweep, done, (res, bool(res.get("phone")))) if isinstance(r, dict) and r.get("mtime") == m]
    if not rs:
        return None
    at = lambda x: str(x[0].get("at") or "")
    out = [x for x in (max(rs, key=at)[0].get("fixes") or []) if not str(x).startswith("Phone: ")]
    phone = [x for x in rs if x[1]]
    if phone:
        out += [x for x in (max(phone, key=at)[0].get("fixes") or []) if str(x).startswith("Phone: ")]
    return list(dict.fromkeys(out))


def refuse(todo):
    """todo = [(page name, folder)]: text to stop with when a page is not good to post, else ''."""
    bad = [(n, f, x) for n, f, x in ((n, f, check(f)) for n, f in todo) if x]
    if not bad:
        return ""
    return ("NOT DONE - nothing was saved. The page still has FIX lines, so it is not good to post:\n"
            + "\n".join(f"== {n} ({f})\n" + "\n".join("  FIX " + x for x in fx) for n, f, fx in bad)
            + "\nFix every line in the page, split the fields and pack again, then run this same command again. A FIX line is never kept 'on "
              "purpose' or 'as in the Figma' - the QA rule wins. Proven false alarm: correct the check in _mlp-toolkit/tools/qa (never "
              "skip it). Something only the user can give: leave the status 'Claude working on it' and use --ask.")
