"""Tracker chat (user, 2026-12-10: "the conversation in the tracker like a chat bot").

One chat window in the tracker. Opened from the header ("Ask Claude", tracker-wide) or from a page / dealer ("Chat",
about that page). Each message is ASK (read-only: Read/Glob/Grep + monday read; may run while a Start/Fix run is going)
or DO (same tools as a Fix run; changes only that page's / dealer's folder, then the page checks). DO runs right away
while a Start/Fix run works on ANOTHER page; on the same page (or a dealer chat for that dealer) the message is kept and
starts by itself when that run ends (user, 2026-12-18: "Can we not make it work while it is doing something"). The
Start queue waits for a DO chat before its next page; Fix it now is refused while one runs. Same model as the build and Fix runs (no --model). Follow-ups continue the
same Claude session (--resume), so Claude remembers the chat.

    webapp/chats/<id>.json          the chat: scope, session id, messages (user / assistant, mode, tokens, cost)
    webapp/chats/<id>/img-N.png     screenshots pasted into the chat
    webapp/chats/<id>/run-N.jsonl   Claude's stream for message N (replies show live from it)
Rules for Claude: never change monday, never contact anyone, never post anything, never read the CMS logins backup.
"""
import base64
import json
import re
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

APP = Path(__file__).resolve().parent
HERE = APP.parent
CHATS = APP / "chats"
LOCK = threading.Lock()
RUN = {}          # chat id -> live state of the message being answered
HOOKS = {}        # set by server.py: claude, tools_do, job_busy, item_detail, dealer_card, log, usage, roots, fmc
ASK_TOOLS = ["Read", "Glob", "Grep", "mcp__claude_ai_monday_com__all_api_read"]
MAX_IMG = 8 * 1024 * 1024


def _read(p, default):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write(p, data):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    for i in range(10):   # Windows refuses the swap while the page is reading the chat - retry briefly
        try:
            tmp.replace(p)
            return
        except PermissionError:
            if i == 9:
                raise
            time.sleep(0.2)


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _safe_id(cid):
    return cid if re.fullmatch(r"[a-f0-9]{12}", str(cid or "")) else None


def chat_file(cid):
    return CHATS / f"{cid}.json"


# ------------------------------------------------------------------ scope (what the chat is about)
def scope_of(kind, sid=None, dealer=None):
    """{"kind", "key", "name", "folder", "sid", "dealer"} - key groups the chats of one page / dealer."""
    if kind == "page":
        det = HOOKS["item_detail"](sid)
        if det.get("error"):
            return None
        it = det["item"]
        return {"kind": "page", "key": f"page:{it['subitem_id']}", "name": f"{it['dealer']} - {it['mlp']}",
                "folder": det.get("folder") or "", "sid": str(it["subitem_id"]), "dealer": it["dealer"]}
    if kind == "dealer":
        d = HOOKS["dealer_card"](dealer or "")
        if not d or not d.get("dealer"):
            return None
        return {"kind": "dealer", "key": f"dealer:{d['dealer'].lower()}", "name": d["dealer"],
                "folder": d.get("folder") or d.get("city_folder") or "", "sid": None, "dealer": d["dealer"]}
    return {"kind": "general", "key": "general", "name": "Web Dev Tracker", "folder": "", "sid": None, "dealer": None}


def snapshot(dealer=None):
    """Short, fresh summary of the tracker so simple questions need no file searching (a full read cost ~$0.55, 2026-12-10)."""
    st = _read(HERE / "tracker_state.json", {})
    rows = []
    for i in st.get("items") or []:
        if dealer and i.get("dealer") != dealer:
            continue
        rows.append(" | ".join(str(x or "-") for x in (i.get("dealer"), i.get("mlp"), i.get("type"), i.get("status"), i.get("claude"),
                                                        "posted " + str(i["posted"]) if i.get("posted") else "not posted",
                                                        i.get("due"), i.get("subitem_id"))))
    head = (f"TRACKER NOW (read {st.get('refreshed_at') or st.get('generated_at') or '?'}; {len(rows)} page(s)) - dealer | page | "
            "type | monday status | Claude | posted | due | subitem id. Whose turn: 'Your turn - post' = Claude is done and not "
            "posted; 'With QA' = monday Waiting for Review; 'Claude's turn' = Revision needed / Claude working on it, or "
            "Assigned / Working on it and Claude not done; anything else = on hold.")
    return head + "\n" + "\n".join(rows)


def context_text(sc):
    """What Claude is told about the page / dealer at the start of a chat (fresh from the tracker each time)."""
    tracker = HERE
    lines = [f"Tracker folder: {tracker} (tracker_state.json = every page on the tracker with status / claude / next_step / due / "
             "notes / cnotes; mlp_data.json = approved pages; history.json = activity; REFRESH.md = how the tracker works). "
             f"QA rules: {Path(HOOKS['roots']['toolkit']) / 'qa_feedback.md'}; dealer lessons: {APP / 'dealer_lessons.md'}. "
             f"Project folders: MLP {HOOKS['roots']['mlp']}, city pages {HOOKS['roots']['city']}, SEO audits {HOOKS['roots']['seo']}."]
    if sc["kind"] == "page":
        det = HOOKS["item_detail"](sc["sid"])
        it = det.get("item") or {}
        lines.append(f"This chat is about the page {sc['name']} (monday subitem {sc['sid']}, {it.get('type') or 'MLP'}). "
                     f"Folder: {sc['folder'] or 'no folder yet'}. monday status: {it.get('status')}; Claude: {it.get('claude')}; "
                     f"next step: {it.get('next_step')}; due: {it.get('due')}; platform: {it.get('platform') or ''}.")
        if it.get("notes"):
            lines.append("User's notes (read-only): " + str(it["notes"])[:800])
        if it.get("cnotes"):
            lines.append("Claude's notes: " + str(it["cnotes"])[-1200:])
        revs = det.get("revisions") or []
        if revs:
            r = revs[0]
            lines.append(f"Newest QA revision ({r['name']}): " + (r.get("revision") or r.get("checklist") or "")[:1500]
                         + (f" Screenshots: {', '.join(r['images'][:6])}" if r.get("images") else ""))
    elif sc["kind"] == "dealer":
        d = HOOKS["dealer_card"](sc["dealer"])
        lines.append(f"This chat is about the dealer {sc['name']} ({d.get('platform') or 'platform not set'}). "
                     f"MLP folder: {d.get('folder') or '-'}; city pages folder: {d.get('city_folder') or '-'}. Open pages: "
                     + "; ".join(f"{o['mlp']} ({o['status']}, due {o.get('due')}, subitem {o['sid']})" for o in d.get("open") or [])
                     + f". Approved pages: {len(d.get('approved') or [])}.")
        lines.append(snapshot(sc["dealer"]))
    else:
        lines.append("This is the tracker-wide chat: questions about any page, dealer, blog, SEO audit or the tracker itself.")
        lines.append(snapshot())
    return "\n".join(lines)


RULES = (
    "You are the chat assistant inside the user's Web Dev Tracker (a local web app; the user reads your reply in a chat "
    "panel). Reply in plain, short English (even when the user writes Tagalog/Taglish), no headers unless the answer is "
    "long; say what you found and where. NEVER: change anything on monday (it is read-only), contact anyone, send or post "
    "anything, touch a dealer's live website or CMS, or read the CMS logins backup (cms_logins*). ")
ASK_RULE = ("MODE: ASK (read-only; only Read / Glob / Grep and monday read are available - no shell). Answer from "
            "the TRACKER NOW summary when it has the answer; open files only for details it does not have (tracker_state.json is "
            "large - Grep it, do not read it whole). Do not change any file. If the user wants a change, say exactly what you would change and tell them to switch the chat to Do.")


def do_rule(sc):
    where = sc["folder"]
    if sc["kind"] == "general" or not where:
        return None
    return (f"MODE: DO. You may change files, but ONLY inside {where} (and add a note with build_mlp_tracker.py). Follow the "
            "MLP build standards and QA rules exactly like a 'Fix it now' revision (the CLAUDE.md in the projects folder says "
            "where everything is). After changing a page: re-run the page generator / edit preview.html (the source), then rebuild "
            "the paste files from it (python tools/split_fields.py in the project folder) - the CMS gets cms-fields/, never "
            "preview.html, so a change only in preview.html is NOT done; check the cms-fields file contains your change. Run "
            f"python \"{HERE / 'seo_fix.py'}\" \"<project folder>\", the QA sweep, then the Final mobile check: "
            f"{HOOKS['fmc']} - fix every FIX line until there are none; rebuild the upload pack with "
            f"python \"{HERE / 'production.py'}\" pack \"<project folder>\" and add a short note: python \"{HERE / 'build_mlp_tracker.py'}\" "
            "--note <subitem id> \"Chat change: <what changed> (CMS: <the line pack prints>)\". To put DDC image links (pictures.dealer.com) "
            f"into a page, FIRST run python -I \"{HERE / 'ddc_links.py'}\" match \"<project folder>\" <file with the links> - it matches "
            "them by content for free and rebuilds the pack; only handle what it lists as unsure / no_link. Do not mark anything done on "
            "monday. If the request is unclear or risky, ask one short question instead of guessing. End with what changed, "
            "which checks passed and which CMS fields to paste again.")


# ------------------------------------------------------------------ chats
def list_chats(key=None):
    out = []
    for f in sorted(CHATS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        c = _read(f, None)
        if not c or (key and c["scope"]["key"] != key):
            continue
        first = next((m["text"] for m in c["messages"] if m["role"] == "user"), "")
        out.append({"id": c["id"], "title": c.get("title") or first[:60] or "New chat", "scope": c["scope"],
                    "updated": c.get("updated"), "messages": len(c["messages"]), "running": c["id"] in RUN})
    return out[:60]


def get_chat(cid):
    cid = _safe_id(cid)
    c = cid and _read(chat_file(cid), None)
    if not c:
        return {"error": "chat not found"}
    c = dict(c)
    live = RUN.get(cid)
    c["live"] = {k: live[k] for k in ("text", "activity", "tools", "tokens", "mode", "started")} if live else None
    if c["live"]:   # progress % on a chat reply (user, 2026-12-16: "every time that claude is doing something put a progress percentage")
        n = len(live.get("tools") or [])
        c["live"]["pct"] = {"pct": __import__("buildpct").step_pct(n, k=12 if live.get("mode") == "do" else 5),
                            "label": live.get("activity") or ("Thinking" if not n else "Working")}
    c["busy_job"] = HOOKS["job_busy"]()
    try:
        c["wait_for"] = conflict(c["scope"])       # Do on this page/dealer would wait for that run (2026-12-18)
    except Exception:
        c["wait_for"] = None
    c["do_ok"] = bool(do_rule(c["scope"]))
    return dict(c, ok=True)


def new_chat(sc):
    cid = uuid.uuid4().hex[:12]
    c = {"id": cid, "scope": sc, "session": None, "cwd": sc["folder"] or str(HERE), "created": _now(), "updated": _now(),
         "title": "", "messages": []}
    _write(chat_file(cid), c)
    return c


def save_images(cid, images):
    paths = []
    d = CHATS / cid
    for k, data in enumerate(images or []):
        m = re.match(r"data:image/(png|jpeg|jpg|webp|gif);base64,(.+)$", str(data), re.S)
        if not m:
            continue
        raw = base64.b64decode(m.group(2))
        if len(raw) > MAX_IMG:
            continue
        d.mkdir(parents=True, exist_ok=True)
        n = len(list(d.glob("img-*"))) + 1
        p = d / f"img-{n}.{'jpg' if m.group(1) == 'jpeg' else m.group(1)}"
        p.write_bytes(raw)
        paths.append(str(p))
    return paths


def send(body):
    text = str(body.get("text") or "").strip()
    mode = "do" if body.get("mode") == "do" else "ask"
    if not text and not body.get("images"):
        return {"error": "Type a message first"}
    if len(text) > 20000:
        return {"error": "That message is too long"}
    cid = _safe_id(body.get("id"))
    if cid:
        c = _read(chat_file(cid), None)
        if not c:
            return {"error": "chat not found"}
    else:
        sc = scope_of(body.get("kind") or "general", body.get("sid"), body.get("dealer"))
        if not sc:
            return {"error": "That page or dealer is not on the tracker"}
        if mode == "do" and not do_rule(sc):   # checked before a chat file is made (no empty chats)
            return {"error": "Do needs a page or dealer with a folder - open the chat from that page (Chat button)"}
        c = new_chat(sc)
        cid = c["id"]
    sc = c["scope"]
    with LOCK:
        if cid in RUN:
            return {"error": "Claude is still answering in this chat"}
        if any(r["mode"] == "do" for r in RUN.values()) and mode == "do":
            if not c.get("messages"):              # a refused first message leaves no empty chat behind (2026-12-18)
                chat_file(cid).unlink(missing_ok=True)
            return {"error": "Another chat is changing files - wait for it (your message was not sent)"}
        if mode == "do":
            if not do_rule(sc):
                return {"error": "Do needs a page or dealer with a folder - open the chat from that page (Chat button)"}
        wait_for = conflict(sc) if mode == "do" else None
        RUN[cid] = {"mode": mode, "text": "", "activity": (f"Waiting for the run on {wait_for} to finish - your message starts "
                                                           "by itself right after (Stop cancels it)") if wait_for else "Starting Claude…",
                    "tools": [], "started": _now(), "waiting": bool(wait_for),
                    "tokens": {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}, "proc": None, "stopped": False}
    try:   # whatever fails from here on must not leave the chat stuck as "running" (2026-12-28)
        return _start(cid, c, sc, mode, text, body)
    except Exception as e:
        RUN.pop(cid, None)
        return {"error": f"The message could not be sent ({type(e).__name__}: {e})"}


def _start(cid, c, sc, mode, text, body):
    imgs = save_images(cid, body.get("images"))
    c["messages"].append({"role": "user", "mode": mode, "text": text, "images": imgs, "at": _now()})
    c["title"] = c.get("title") or text[:60]
    c["updated"] = _now()
    _write(chat_file(cid), c)
    parts = []
    if not c.get("session"):
        parts.append(RULES + "\n\n" + context_text(sc))
    parts.append(ASK_RULE if mode == "ask" else do_rule(sc))
    if imgs:
        parts.append("The user attached screenshot(s) - look at them with Read: " + ", ".join(imgs))
    parts.append("USER: " + (text or "(see the screenshot)"))
    prompt = "\n\n".join(parts)
    tools = ASK_TOOLS if mode == "ask" else HOOKS["tools_do"]
    roots = HOOKS["roots"]
    cmd = [HOOKS["claude"], "-p", prompt, "--allowedTools", " ".join(tools), "--max-turns", "40" if mode == "ask" else "200",
           "--output-format", "stream-json", "--verbose"]
    for r in {str(HERE), roots["toolkit"], roots["mlp"], roots["city"], roots["seo"], str(CHATS)}:
        if r and Path(r).is_dir():
            cmd += ["--add-dir", r]
    if c.get("session"):
        cmd += ["--resume", c["session"]]
    n = len(c["messages"])
    stream = CHATS / cid / f"run-{n}.jsonl"
    stream.parent.mkdir(parents=True, exist_ok=True)
    cwd = c.get("cwd") if c.get("cwd") and Path(c["cwd"]).is_dir() else str(HERE)

    def launch():
        try:
            with open(stream, "wb") as out:
                p = subprocess.Popen(cmd, cwd=cwd, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                     creationflags=0x08000000 if HOOKS.get("win") else 0, **HOOKS["group_kwargs"]())
        except OSError as e:
            RUN.pop(cid, None)
            return f"Claude Code could not start ({type(e).__name__})"
        RUN[cid].update(proc=p, waiting=False, activity="Starting Claude…", started=_now())
        if mode == "do":
            HOOKS["log"](f"Chat (Do) started on {sc['name']}")
        threading.Thread(target=_follow, args=(cid, p, stream, mode), daemon=True).start()
        return None

    if RUN[cid].get("waiting"):
        HOOKS["log"](f"Chat (Do) on {sc['name']} waits for the run on that page - it starts by itself when the run ends")
        threading.Thread(target=_wait_then, args=(cid, sc, launch), daemon=True).start()
        return {"ok": True, "id": cid, "queued": True}
    err = launch()
    return {"error": err} if err else {"ok": True, "id": cid}


def conflict(sc):
    """The Claude run working on this chat's page (or, for a dealer chat, on one of that dealer's pages), or None.
    A run on another page does not stop a Do chat: they change different folders (user, 2026-12-18)."""
    b = HOOKS["busy_on"]()
    if not b["sids"]:
        return None
    if "*" in b["sids"]:                          # a run without one page (batch copy, SEO audit...) - wait for it
        return b["page"] or "another task"
    if sc.get("kind") == "page" and str(sc.get("sid")) in b["sids"]:
        return sc.get("name") or b["page"]
    if sc.get("kind") == "dealer" and sc.get("dealer") in b["dealers"]:
        return f"a {sc['dealer']} page"
    return None


def _wait_then(cid, sc, launch):
    """A Do message for a page Claude is working on: start it when that run is over (or drop it on Stop)."""
    while True:
        while cid in RUN and not RUN[cid].get("stopped") and conflict(sc):
            time.sleep(10)
        live = RUN.get(cid)
        if not live or live.get("stopped"):
            break
        live["waiting"] = False      # claim the Do slot first (do_running() now blocks new runs), then re-check (2026-12-28)
        if not conflict(sc):
            break
        live["waiting"] = True       # a run took this page meanwhile: keep waiting
    if not live:
        return
    if live.get("stopped"):
        RUN.pop(cid, None)
        with LOCK:
            c = _read(chat_file(cid), None)
            if c:
                c["messages"].append({"role": "assistant", "mode": "do", "text": "Cancelled before it started - nothing was changed.", "at": _now()})
                _write(chat_file(cid), c)
        return
    err = launch()
    if err:
        with LOCK:
            c = _read(chat_file(cid), None)
            if c:
                c["messages"].append({"role": "assistant", "mode": "do", "text": err, "at": _now()})
                _write(chat_file(cid), c)


def _short(name, inp):
    inp = inp or {}
    v = inp.get("file_path") or inp.get("pattern") or inp.get("description") or inp.get("command") or inp.get("path") or ""
    v = str(v).replace(str(HERE), "tracker")
    return f"{name}: {v[:90]}" if v else str(name)


def _follow(cid, p, stream, mode):
    """Runs _follow_run; the chat's RUN entry is always cleared, even when reading the stream fails (2026-12-28)."""
    live = RUN.get(cid)
    try:
        _follow_run(cid, p, stream, mode)
    except Exception as e:
        try:
            HOOKS["log"](f"Chat reply could not be saved ({type(e).__name__}: {e})")
            p.wait()                               # keep the Do slot until Claude really ends
            with LOCK:
                c = _read(chat_file(cid), None)
                if c:
                    c["messages"].append({"role": "assistant", "mode": mode, "at": _now(),
                                          "text": f"The tracker lost this reply ({type(e).__name__}) - check the page, then try again."})
                    _write(chat_file(cid), c)
        except Exception:
            pass
    finally:
        if live is not None and RUN.get(cid) is live:   # never pop a newer message's run
            RUN.pop(cid, None)


def _follow_run(cid, p, stream, mode):
    live = RUN[cid]
    session, result, cost, texts, seen = None, None, None, [], set()
    with open(stream, "r", encoding="utf-8", errors="replace") as fs:
        buf = ""
        while True:
            line = fs.readline()
            if not line:
                if p.poll() is not None:
                    rest = fs.read()
                    if not rest:
                        break
                    line = rest
                else:
                    time.sleep(0.3)
                    continue
            buf += line
            if not buf.endswith("\n") and p.poll() is None:
                continue
            for ln in buf.splitlines():
                try:
                    ev = json.loads(ln)
                except ValueError:
                    continue
                session = ev.get("session_id") or session
                t = ev.get("type")
                if t == "assistant":
                    msg = ev.get("message") or {}
                    u = msg.get("usage") or {}
                    if msg.get("id") and msg["id"] not in seen:
                        seen.add(msg["id"])
                        tk = live["tokens"]
                        tk["input"] += u.get("input_tokens") or 0
                        tk["output"] += u.get("output_tokens") or 0
                        tk["cache_read"] += u.get("cache_read_input_tokens") or 0
                        tk["cache_write"] += u.get("cache_creation_input_tokens") or 0
                    for cc in msg.get("content") or []:
                        if cc.get("type") == "text" and cc.get("text", "").strip():
                            texts.append(cc["text"].strip())
                            live["text"] = "\n\n".join(texts)
                            live["activity"] = "Writing…"
                        elif cc.get("type") == "tool_use":
                            s = _short(cc.get("name"), cc.get("input"))
                            live["tools"].append(s)
                            live["activity"] = s
                elif t == "result":
                    result, cost = ev.get("result"), ev.get("total_cost_usd")
                elif t == "rate_limit_event" and HOOKS.get("usage"):
                    try:
                        HOOKS["usage"](((ev.get("rate_limit_info") or {}).get("unifiedWindows")) or {})
                    except Exception:
                        pass
            buf = ""
    p.wait()
    final = (str(result).strip() if result else "") or live["text"] or ("Stopped." if live.get("stopped") else
                                                                       "Claude stopped without an answer - try again.")
    note = ""
    if mode == "do":   # paste check while this chat still holds the Do slot, note goes into this reply (2026-12-28)
        c0 = _read(chat_file(cid), None)
        if c0:
            live["activity"] = "Checking the paste file…"
            try:
                note = _paste_check(c0)
            except Exception as e:
                note = f"\n\n**Tracker check:** WARNING: the paste file check failed ({type(e).__name__}) - check it before posting"
    with LOCK:
        c = _read(chat_file(cid), None)
        if c:
            c["session"] = session or c.get("session")
            before = c.get("session_cost") or 0   # Claude reports the whole conversation's total, not this message's
            own = round(cost - before, 4) if cost is not None and cost >= before else cost
            if cost is not None:
                c["session_cost"] = cost
            c["messages"].append({"role": "assistant", "mode": mode, "text": final + note, "tools": live["tools"][-40:], "at": _now(),
                                  "tokens": live["tokens"], "cost_usd": own, "stopped": bool(live.get("stopped"))})
            c["updated"] = _now()
            _write(chat_file(cid), c)
    # RUN is popped by _follow (identity-checked), after the paste check - 2026-12-28
    if mode == "do" and c:
        HOOKS["log"](f"Chat (Do) finished on {c['scope']['name']}" + (" (stopped)" if live.get("stopped") else ""))


def _paste_check(c):
    """Safety net (user, 2026-12-11: a Do chat fixed the GLA only in preview.html): after a Do chat, a paste file older than
    preview.html is rebuilt by production.py's sync_paste; if that is not possible, the reply gets a warning."""
    fo = Path((c.get("scope") or {}).get("folder") or "")
    pv, cf = fo / "preview.html", sorted((fo / "cms-fields").glob("*.html")) if fo.is_dir() else []
    if not (pv.exists() and cf and pv.stat().st_mtime > max(f.stat().st_mtime for f in cf) + 2):
        return ""
    try:
        r = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import production; "
                            "print(production.sync_paste(sys.argv[2]))", str(HERE), str(fo)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        msg = (r.stdout or "").strip().splitlines()[-1:] or [(r.stderr or "rebuild failed").strip()[-200:]]
        msg = msg[0]
    except Exception as e:
        msg = f"WARNING: could not rebuild the paste file ({e}) - rebuild it before posting"
    note = ("\n\n**Tracker check:** " + ("the paste file was older than the preview, so it was rebuilt from preview.html - "
            "paste cms-fields again." if msg.startswith("Paste file rebuilt") else msg))
    HOOKS["log"](f"Chat (Do) paste check on {c['scope']['name']}: {msg}")
    return note   # the caller adds it to the reply it writes (not blindly to messages[-1]) - 2026-12-28


def stop(cid):
    cid = _safe_id(cid)
    live = RUN.get(cid or "")
    if live and live.get("waiting"):            # queued Do message: cancel it before it starts
        live["stopped"] = True
        return {"ok": True}
    if not live or not live.get("proc"):
        return {"error": "Nothing is running in this chat"}
    live["stopped"] = True
    HOOKS["kill_tree"](live["proc"].pid)
    return {"ok": True}


def delete(cid):
    cid = _safe_id(cid)
    if not cid or cid in RUN:
        return {"error": "Can't delete a chat while Claude is answering"}
    f = chat_file(cid)
    if f.is_file():
        f.unlink()
    d = CHATS / cid
    if d.is_dir():
        for x in d.iterdir():
            x.unlink()
        d.rmdir()
    return {"ok": True}


def do_running():
    """A Do chat is changing files. A queued Do chat (waiting for a run on its page) does not count, so it can't stall
    the Start queue; _wait_then re-checks conflict() after it claims the slot (2026-12-28)."""
    return any(r["mode"] == "do" and not r.get("waiting") for r in RUN.values())


def api(body):
    op = str(body.get("op") or "")
    if op == "list":
        key = None
        if body.get("kind") in ("page", "dealer"):
            sc = scope_of(body["kind"], body.get("sid"), body.get("dealer"))
            if not sc:
                return {"error": "That page or dealer is not on the tracker"}
            key = sc["key"]
            return {"ok": True, "scope": sc, "chats": list_chats(key)}
        if body.get("kind") == "general":
            return {"ok": True, "scope": scope_of("general"), "chats": list_chats("general")}
        return {"ok": True, "chats": list_chats()}
    if op == "get":
        return get_chat(body.get("id"))
    if op == "send":
        return send(body)
    if op == "stop":
        return stop(body.get("id"))
    if op == "delete":
        return delete(body.get("id"))
    return {"error": "unknown request"}
