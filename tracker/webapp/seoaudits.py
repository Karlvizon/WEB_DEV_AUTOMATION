"""SEO audits tab (user, 2026-12-09: "can we implement it in the tracker?").
Reads a Technical SEO Audit or an SEO handover workbook (2026-12-14) - seo_audit.py tells them apart by their columns.

Paste the Google Sheets link of any dealer's SEO audit -> the audit is saved in <seo_root>\\<Client>\\ and seo_audit.py builds
the owners copy, CMS checklist, CMS worklist, vendor ticket and confirm-first list. The user makes the CMS edits and ticks
each item here (date into Implementation Date); Verify checks the live pages. Results stay in the local folder only.

A public ("anyone with the link") sheet is downloaded directly - no Claude. A private sheet, and rows no rule can place,
go to one Claude run (Google Drive connector + seo_audit.py review).
"""
import json
import re
import sys
import threading
from datetime import datetime
from pathlib import Path

APP = Path(__file__).resolve().parent
HERE = APP.parent
sys.path.insert(0, str(HERE))
import seo_audit  # noqa: E402
import seo_codefix  # noqa: E402   ("Fix the code" per checklist item, 2026-12-10)
import settings  # noqa: E402
import plat  # noqa: E402
import sheetwrite  # noqa: E402   (ticks into the Google Sheet through the user's Apps Script, 2026-12-24)

BUSY = {"op": None, "msg": "", "started": None, "result": None, "folder": None}
LOCK = threading.Lock()
SYNC_LOCK = threading.Lock()   # a sheet sync and a tick never write the audit state at the same time
LOG = print   # server.py sets this to log_history
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def root():
    return Path(settings.get("seo_root") or seo_audit.DEFAULT_ROOT)


def listing():
    try:
        r = seo_audit.list_audits(root())
    except Exception as e:
        r = {"ok": False, "audits": [], "error": f"{type(e).__name__}: {e}"}
    for a in r.get("audits") or []:   # "Fix the code" status per item (2026-12-10)
        a["codefix"] = {}
        for fj in Path(a["folder"]).glob("code/*/fix.json"):
            st = seo_audit.read_json(fj, {})
            fails = sum(c.get("lvl") == "fail" for c in st.get("checks") or [])
            a["codefix"][fj.parent.name] = "error" if st.get("status") == "error" else st.get("status") if st.get("status") != "ready" else ("fail" if fails else "ready")
    for a in r.get("audits") or []:   # ticks not in the Google Sheet yet (2026-12-24)
        a["sheet_pending"] = len(seo_audit.read_json(Path(a["folder"]) / seo_audit.STATE, {}).get("sheet_pending") or {})
    try:
        r["writer"] = sheetwrite.status()
    except Exception:
        r["writer"] = {"on": False}
    r["busy"] = dict(BUSY)
    r["root"] = str(root())
    return r


def folder_ok(f):
    try:
        p = Path(f).resolve()
    except (OSError, TypeError):
        return None
    top = root().resolve()
    # inside the SEO folder, not just a name that starts the same ("...\SEO-old\..." passed the prefix test) (2026-12-28)
    if not (p == top or top in p.parents) or not (p / seo_audit.STATE).is_file():
        return None
    return p


def _bg(op, msg, fn, folder=None):
    with LOCK:
        if BUSY["op"]:
            return {"error": f"Still working: {BUSY['msg']} - wait for it to finish"}
        BUSY.update({"op": op, "msg": msg, "started": datetime.now().strftime("%H:%M:%S"), "result": None, "folder": folder})

    def go():
        try:
            res = fn()
        except Exception as e:
            res = {"error": f"{type(e).__name__}: {str(e)[:200]}"}
        with LOCK:
            BUSY.update({"op": None, "result": dict(res, op=op, at=datetime.now().strftime("%H:%M:%S"))})
    threading.Thread(target=go, daemon=True).start()
    return {"ok": True, "msg": msg}


def start(link, claude):
    """Start button: link -> folder + files. claude(payload) starts the Claude run (server.run_action)."""
    link = str(link or "").strip()
    if not seo_audit.sheet_id(link):
        return {"error": "Paste the Google Sheets link of the audit (docs.google.com/spreadsheets/d/...)"}

    def work():
        r = seo_audit.fetch(link, root())
        if r.get("ok"):
            LOG(f"SEO audit: {r['client']} saved in {r['folder']} ({r['rows']} rows, {r['tasks']} CMS items)")
            if r.get("review"):
                c = claude({"mode": "review", "folder": r["folder"]})
                r["msg"] = (f"{r['client']}: {r['review']} row(s) need a decision - Claude is sorting them" if c.get("ok")
                            else f"{r['client']}: built, but {r['review']} row(s) need a decision ({c.get('error')})")
            else:
                r["msg"] = f"{r['client']}: done - {r['tasks']} CMS items"
            return r
        if r.get("private"):   # not shared publicly: Claude downloads it with the Google Drive connector
            c = claude({"mode": "import", "link": link})
            return {"ok": bool(c.get("ok")), "msg": "The sheet is private - Claude is downloading it with your Google Drive connection"
                    if c.get("ok") else f"The sheet is private and Claude could not start: {c.get('error')}"}
        return r
    return _bg("start", "Reading the audit sheet", work)


SYNC_EVERY = 600   # seconds: the tracker re-reads every audit's Google Sheet (user, 2026-12-17)


def sync_one(f):
    r = seo_audit.sync(f)
    if r.get("changed"):
        LOG(f"SEO audit {Path(f).name}: the Google Sheet changed - tracker updated" +
            (f" ({r['newly_done']} item(s) now done)" if r.get("newly_done") else ""))
    return r


def sync_loop():
    """Background: every SYNC_EVERY seconds, re-read each audit's sheet unless a job is using that audit."""
    import time
    time.sleep(20)
    while True:
        try:
            for a in seo_audit.list_audits(root()).get("audits") or []:
                if a.get("link") and not (BUSY["op"] and BUSY.get("folder") == a["folder"]):
                    with SYNC_LOCK:
                        n = sheetwrite.retry(a["folder"])   # ticks that did not reach the Google Sheet yet
                        if n:
                            LOG(f"SEO audit {Path(a['folder']).name}: {n} tick(s) written to the Google Sheet")
                        sync_one(a["folder"])
        except Exception as e:
            LOG(f"SEO audit sync: {type(e).__name__}: {e}"[:200])
        time.sleep(SYNC_EVERY)


def start_sync():
    threading.Thread(target=sync_loop, daemon=True).start()


def claude_prompt(payload):
    """(name, prompt) for the Claude run, or (error, None)."""
    try:
        p = payload if isinstance(payload, dict) else json.loads(payload)
    except (TypeError, ValueError):
        return "bad SEO audit request", None
    tool = HERE / "seo_audit.py"
    py = f'python -I "{tool}"'
    rules = (
        "Never edit the '(original).xlsx' file. Never contact anyone, never change any website or CMS, never change anything on monday (reading it is fine). "
        "Results stay in the local folder only (do not upload anything to Google Drive).")
    review = (
        f"REVIEW: run `{py} review \"<folder>\"`. It lists groups of audit rows (one Suggested Action pattern each) that no rule "
        "could place. For each group decide who does it - one of: cms (the user can do it in the dealer's CMS: page copy, H1, "
        "meta title/description, links inside page content, unpublish a page), both (a CMS part plus a template/vendor part), "
        "redirect (only a 301 redirect), vendor (template, theme, menu, sitemap or platform work only the vendor can do), "
        "hold (the audit says the dealership must confirm or decide first), other (another team does it, not web dev: SEO, "
        "marketing, content, Google Business Profile, Search Console, CRM), none (the audit says nothing needs doing). "
        "Write review.json in the audit folder: {\"<pattern exactly as listed>\": {\"owner\": \"...\", \"why\": \"short reason\"}}. "
        f"Then run `{py} build \"<folder>\"` - it must print \"review\": 0. If a decision would be the same for ANY dealer "
        f"(general wording, not this dealer's pages), also add it to {HERE / 'seo_rules.json'} under \"learned\" as "
        "{\"pattern\": \"<the start of the pattern that identifies it>\", \"owner\": \"...\", \"platform\": \"<vendor name or empty>\"} "
        "and keep that file valid JSON.")
    if p.get("mode") == "codefix":   # "Fix the code": what the free script could not do (2026-12-10)
        f = folder_ok(p.get("folder"))
        n = int(p.get("n") or 0)
        t = f and seo_codefix.task_detail(f, n)
        d = f and seo_codefix.item_dir(f, n)
        if not t or not (d / "before.html").is_file():
            return "That audit item has no pasted code", None
        fx = seo_audit.read_json(d / "fix.json", {})
        snips = "\n".join(f"--- {lbl} ---\n{code}" for lbl, code in t.get("snippets") or [])
        return f"SEO code fix: {f.name} item {n}", (
            f"SEO code fix (sent from the tracker SEO audits tab). Dealer: {t.get('client')} ({t.get('cms') or t.get('platform')}). "
            f"Audit item {n}: {t['title']} - {t['page']}\n"
            f"Folder: {d}\n- before.html = the page's CMS content block exactly as the user pasted it (never change this file).\n"
            f"- after.html = the same block after the free script; edit THIS file.\n- changes.md = what the script already changed.\n\n"
            "What the audit asks for this item (all of it):\n" + "\n".join(f"- {x}" for x in t.get("steps") or []) +
            ("\nExpected on the live page: " + json.dumps(t.get("expect") or {}) if t.get("expect") else "") +
            ("\nCheck first (tell the user, do not guess): " + "; ".join(t["checks"]) if t.get("checks") else "") +
            ("\n\nPaste-ready copy from the audit (use it word for word):\n" + snips if snips else "") +
            "\n\nStill to do (the script could not): " + "; ".join(fx.get("claude") or []) + "\n\n"
            "RULES: it is a content block, not a page - never add <html>, <head>, <body>. Change ONLY what the audit asks; every other "
            "character stays as it is (no reformatting, no re-indenting, no class/id/style/script/form/link/image changes, no comments). "
            "New copy goes in word for word, as plain semantic HTML (h2/h3/p/ul/a) that follows the block's existing markup and classes "
            "where a matching pattern exists, placed where the audit says. If the audit says where and that spot is not in the block, put "
            "it at the closest sensible spot and say so. One H1 only. Take text out only when the audit says to. Edit after.html with the "
            "Edit tool (small replacements), not by rewriting the whole file. "
            "Never contact anyone, never change any website or CMS, never touch monday.\n"
            f"WHEN DONE: add one plain-words line per change to changes.md (\"- ...\"), then run "
            f"`python -I \"{HERE / 'seo_codefix.py'}\" check \"{f}\" {n}`. Fix every \"fail\" it lists unless the audit asked for that "
            "exact change, then run the check again. Finish with a 2-line plain report: what you changed, anything the user must "
            "look at (warnings, a placement you were unsure about, a check-first question).")
    if p.get("mode") == "review":
        f = folder_ok(p.get("folder"))
        if not f:
            return "That audit folder was not found", None
        return f"SEO audit review: {f.name}", (
            f"SEO audit review (sent from the tracker SEO audits tab). Audit folder: {f}\n{review.replace('<folder>', str(f))}\n"
            f"{rules}\nFinish with a 3-line plain report: rows decided, any rule added, anything the user should look at.")
    if p.get("mode") == "import":
        link = str(p.get("link") or "")
        fid = seo_audit.sheet_id(link)
        if not fid:
            return "not a Google Sheets link", None
        return "SEO audit import", (
            f"SEO audit import (sent from the tracker SEO audits tab). The SEO audit Google Sheet: {link} (file id {fid}).\n"
            f"1. mcp__claude_ai_Google_Drive__get_file_metadata with fileId {fid} and excludeContentSnippets true -> its title.\n"
            f"2. mcp__claude_ai_Google_Drive__download_file_content with fileId {fid} and exportMimeType {XLSX}. The result is "
            "large, so Claude Code saves it to a file and tells you the path - use that path. Do NOT copy or retype the base64 "
            "yourself.\n"
            f"3. Run `{py} import \"<saved file path>\" --link \"{link}\" --name \"<title>\"`. It prints JSON with the folder and "
            "\"review\" (rows no rule could place). If the download was not saved to a file, or the import prints an error, stop "
            "and report it in one line (the user can share the sheet as 'anyone with the link' and press Start again).\n"
            f"3b. Tab ids, so the tracker's row links open the Google Sheet (2026-12-17): mcp__claude_ai_Google_Sheets__get_spreadsheet "
            f"with spreadsheetId {fid} and fields [\"sheets.properties.sheetId\", \"sheets.properties.title\"]. The monday link: "
            f"mcp__claude_ai_monday_com__search with searchType UPDATES and searchTerm {fid} (read only) - the item or subitem whose "
            "update posts this sheet; its link is https://a3-brands.monday.com/boards/<boardId>/pulses/<itemId>. Then run "
            f"`{py} meta \"<folder>\" --gids '<{{tab title: sheetId}} as JSON>' --monday \"<monday link>\"` (leave out --monday "
            "if no update has it - never guess).\n"
            f"4. If \"review\" is more than 0: {review}\n{rules}\n"
            "Finish with a 3-line plain report: the dealer, the folder, CMS items / vendor rows / rows decided.")
    return "unknown SEO audit request", None


def post(body, claude):
    op = str(body.get("op") or "")
    if op == "start":
        return start(body.get("link"), claude)
    if op.startswith("writer_"):   # set up writing ticks into the Google Sheets (Apps Script web app, 2026-12-24)
        try:
            if op == "writer_status":
                return sheetwrite.status()
            if op == "writer_script":
                return sheetwrite.setup()
            if op == "writer_connect":
                r = sheetwrite.connect(body.get("url"))
                if r.get("ok"):
                    LOG("SEO audits: ticks now also go into the Google Sheets (Apps Script connected)")
                return r
            if op == "writer_off":
                LOG("SEO audits: writing ticks into the Google Sheets turned off")
                return sheetwrite.off()
        except OSError as e:
            return {"error": str(e)[:200]}
        return {"error": "unknown request"}
    f = folder_ok(body.get("folder"))
    if not f:
        return {"error": "That audit folder was not found"}
    if op == "tick":
        with SYNC_LOCK:
            r = seo_audit.tick(f, int(body.get("n") or 0), bool(body.get("undo")))
            if r.get("ok"):   # also into the Google Sheet when the Apps Script is set up (2026-12-24)
                st = seo_audit.read_json(f / seo_audit.STATE, {})
                try:
                    w = sheetwrite.tick(f, st, r["n"], r["done"], r["date"])
                except Exception as e:
                    w = {"sheet": "queued", "msg": f"{type(e).__name__}"}
                    st.setdefault("sheet_pending", {})[str(r["n"])] = {"done": r["done"], "day": r["date"], "error": w["msg"]}
                seo_audit.write_json(f / seo_audit.STATE, st)
                r.update(w)
        if r.get("ok"):
            LOG(f"SEO audit {f.name}: item {r['n']} {'ticked done' if r['done'] else 'un-ticked'}"
                + {"written": " - written to the Google Sheet", "queued": " - not in the Google Sheet yet (tried again on the next sync)"}.get(r.get("sheet"), ""))
        return r
    if op == "verify":
        only = [int(x) for x in body.get("items") or [] if str(x).isdigit()] or None
        def work():
            r = seo_audit.verify(f, only)
            if r.get("ok"):
                r["msg"] = (f"{f.name}: the site refused the automatic check - open the pages and check them by hand"
                            if r.get("blocked") and not (r["pass"] or r["fail"]) else
                            f"{f.name}: {r['pass']} passed, {r['fail']} not yet" + (f", {r['manual']} to check by eye" if r["manual"] else ""))
                LOG("SEO audit verify - " + r["msg"])
            return r
        return _bg("verify", f"Checking the live pages of {f.name}", work, str(f))
    if op == "handcheck":   # the user looked at the live page (sites that refuse the automatic check, 2026-12-10)
        r = seo_audit.hand_check(f, int(body.get("n") or 0), bool(body.get("ok")), str(body.get("note") or "")[:200])
        if r.get("ok"):
            LOG(f"SEO audit {f.name}: item {r['n']} checked by hand - {'matches' if body.get('ok') else 'not live yet'}")
        return r
    if op == "howto":   # 'where is it in the CMS' note, per platform + field, shared by every dealer (2026-12-10)
        st = seo_audit.read_json(f / seo_audit.STATE, {})
        r = seo_audit.howto_set(st.get("platform"), str(body.get("field") or ""), body.get("text"))
        if r.get("ok"):
            LOG(f"SEO how-to for {r['platform']} / {r['field']}: {r['text'] or '(removed)'}"[:200])
        return r
    if op == "sync":   # Sync now button
        with SYNC_LOCK:
            sheetwrite.retry(str(f))
            r = sync_one(str(f))
        if r.get("ok"):
            r["msg"] = "Updated from the Google Sheet" if r.get("changed") else "Already up to date with the Google Sheet"
        return r
    if op == "monday":   # monday link of the audit (user, 2026-12-17) - any dealer; empty text removes it
        link = str(body.get("link") or "").strip()
        if link and not re.match(r"^https://[a-z0-9-]+\.monday\.com/", link):
            return {"error": "That is not a monday.com link"}
        st = seo_audit.read_json(f / seo_audit.STATE, {})
        st["monday"] = link or None
        seo_audit.write_json(f / seo_audit.STATE, st)
        LOG(f"SEO audit {f.name}: monday link {'set' if link else 'removed'}")
        return {"ok": True, "monday": link}
    if op == "remove":   # user, 2026-12-15: remove an audit - the folder goes to <seo_root>\_removed\, nothing is deleted
        if BUSY["op"] and BUSY.get("folder") == str(f):
            return {"error": "That audit is busy - wait for it to finish"}
        r = seo_audit.remove(f, root())
        if r.get("ok"):
            LOG(f"SEO audit {r['name']}: removed from the tracker (folder moved to {r['moved_to']})")
        return r
    if op == "rebuild":
        if seo_audit.read_json(f / seo_audit.STATE, {}).get("handmade"):
            return {"error": "This audit's files were made by hand - rebuilding would replace them"}
        r = seo_audit.build(f)
        if r.get("ok"):
            LOG(f"SEO audit {f.name}: files rebuilt")
        return r
    if op == "review":
        return claude({"mode": "review", "folder": str(f)})
    if op == "codefix":   # "Fix the code" (2026-12-10): pasted content block -> free script, then Claude only if needed
        n = int(body.get("n") or 0)
        code = str(body.get("code") or "")
        if not code.strip():
            return {"error": "Paste the content block's code first"}
        if len(code) > 3_000_000:
            return {"error": "That is too much code for one content block"}
        tmp = f / "code" / f"_paste-{n}.html"
        tmp.parent.mkdir(exist_ok=True)
        tmp.write_text(code, encoding="utf-8", newline="")
        try:
            r = seo_codefix.prepare(f, n, tmp)
        finally:
            tmp.unlink(missing_ok=True)
        if not r.get("ok"):
            return r
        if r["claude"]:
            c = claude({"mode": "codefix", "folder": str(f), "n": n})
            if not c.get("ok"):
                d = seo_codefix.item_dir(f, n)
                st = seo_audit.read_json(d / "fix.json", {})
                st.update({"status": "error", "error": c.get("error")})
                seo_audit.write_json(d / "fix.json", st)
                return {"error": f"The script did its part, but Claude could not start: {c.get('error')}"}
            LOG(f"SEO audit {f.name}: item {n} code fix - script did {len(r['changes'])} change(s), Claude does the rest")
            return {"ok": True, "by": "claude", "msg": f"Script done; Claude is doing the rest ({len(r['claude'])} thing(s)) - about a minute"}
        LOG(f"SEO audit {f.name}: item {n} code fixed by the free script ({len(r['changes'])} change(s))")
        return {"ok": True, "by": "script", "msg": "Fixed by the free script - no tokens used"}
    if op == "codefix_get":
        return seo_codefix.get(f, int(body.get("n") or 0))
    if op == "codefix_check":
        r = seo_codefix.check(f, int(body.get("n") or 0))
        r.pop("state", None)
        return r
    if op == "codefix_open":
        p = seo_codefix.item_dir(f, int(body.get("n") or 0)) / "compare.html"
        if not p.is_file():
            return {"error": "no compare page yet - run the check first"}
        plat.open_path(str(p))
        return {"ok": True}
    if op == "ticket":
        p = f / "Vendor Ticket.txt"
        return {"ok": True, "text": p.read_text(encoding="utf-8")} if p.is_file() else {"error": "no vendor ticket yet"}
    if op == "row":   # checklist item -> its row in the spreadsheet (2026-12-11)
        return seo_audit.open_row(f, str(body.get("tab") or ""), int(body.get("row") or 0))
    if op == "open":
        what = str(body.get("what") or "folder")
        st = seo_audit.read_json(f / seo_audit.STATE, {})
        name = {"folder": "", "owners": st.get("owners_file"), "original": st.get("original"), "worklist": "CMS Worklist.html",
                "checklist": "CMS Checklist.md", "ticket": "Vendor Ticket.txt", "confirm": "Confirm First.md"}.get(what)
        target = f if name == "" else (f / name if name else None)
        if not target or not target.exists():
            return {"error": "file not found"}
        plat.open_path(str(target))
        return {"ok": True}
    return {"error": "unknown request"}
