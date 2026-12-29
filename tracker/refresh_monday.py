"""Refresh the MLP tracker straight from monday - no Claude run, no tokens (user, 2026-11-13: "lets do number 1").

Does REFRESH.md steps 1-5 in Python with the user's own monday API token, READ-ONLY:
  1  subitem boards of the Main workspace      2  the owner's Final MLP + City Page subitems
  2b updates on those subitems (revisions)      3  mlp_data.json (+ approved list)   3b CMS list when a dealer is missing
  intake for new Assigned MLPs (brief.json; Figma / content doc are opened on "start")
  4  build_mlp_tracker.py                       4c project_folders.json status + cleanup_approved.py --delete
  5  short report, logged with summary.py --log

Token: environment variable MONDAY_API_TOKEN, or the file %APPDATA%\\MLP Tracker\\monday_token.txt (one line).
The token is only sent to api.monday.com. Every request is a query - mutations are refused before sending.

Usage: python refresh_monday.py            (full refresh)
       python refresh_monday.py --only=<parent ids> [--new=<subitem ids>]   (quick: re-read only the pages that changed)
       python refresh_monday.py --check    (only test the token: prints whose token it is)
"""
import json
import os
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "mlp_data.json"
API = "https://api.monday.com/v2"
# Python 3.13+ turns on a strict X.509 check that rejects monday's certificate chain ("Basic Constraints of CA cert
# not marked critical"). Keep full certificate verification, drop only that extra check (2026-12-01, new laptop).
SSL_CTX = ssl.create_default_context()
SSL_CTX.verify_flags &= ~getattr(ssl, "VERIFY_X509_STRICT", 0)
WORKSPACE = 4849162
CMS_BOARD = 18392876953
SKIP = ("Admin", "Content", "SEO", "Account Management", "Dealer Login", "GA4", "Looker", "Mailing",
        "SEO Implementation", "November", "Monthly Report", "DL Board Template")
PY = sys.executable
sys.path.insert(0, str(Path(__file__).resolve().parent))   # -I drops the script folder from sys.path
import settings  # noqa: E402  (tracker_config.json, Settings tab)
TOKEN_FILE = settings.TOKEN_FILE


def token():
    t = settings.token()
    if not t:
        sys.exit(f"No monday token. Put it in {TOKEN_FILE} (one line) - monday: profile picture > Developers > My access tokens.")
    return t


TOKEN = None


def gql(query, variables=None, tries=4):
    """One READ-ONLY monday query. Refuses anything that is not a query."""
    q = query.strip()
    if re.search(r"\bmutation\b", q, re.I) or not (q.startswith("{") or q.startswith("query")):
        raise RuntimeError("refresh_monday.py only reads monday - refused a non-query request")
    body = json.dumps({"query": q, "variables": variables or {}}).encode("utf-8")
    for n in range(tries):
        req = urllib.request.Request(API, data=body, method="POST", headers={
            "Authorization": TOKEN, "Content-Type": "application/json", "API-Version": "2025-04"})
        try:
            with urllib.request.urlopen(req, timeout=90, context=SSL_CTX) as r:
                out = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 401:
                sys.exit("monday refused the token (401). Check monday_token.txt.")
            if e.code in (429, 500, 502, 503, 504) and n < tries - 1:
                time.sleep(10 * (n + 1))
                continue
            raise
        errs = out.get("errors") or []
        if errs:
            wait = max([(e.get("extensions") or {}).get("retry_in_seconds") or 0 for e in errs] + [0])
            if n < tries - 1 and (wait or any("complexity" in str(e).lower() or "rate" in str(e).lower() for e in errs)):
                time.sleep(min(60, wait or 15))
                continue
            raise RuntimeError(f"monday error: {json.dumps(errs)[:400]}")
        return out["data"]
    raise RuntimeError("monday did not answer")


def chunks(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def stnorm(s):
    """monday status label for comparing: case and spaces do not count (2026-12-28: "Sitemap Only" vs "sitemap only ")."""
    return " ".join(str(s or "").split()).lower()


def tmp_name(path):
    """A temp file of our own next to `path` (2026-12-28): the pid keeps two overlapping runs from sharing one temp file."""
    return Path(f"{path}.{os.getpid()}.tmp")


def write_json(path, obj, **kw):
    """Write JSON in one step (2026-12-28): temp file + os.replace, so a crash or a reader never sees half a file.
    Windows refuses the replace for a moment while another program has the file open - retry briefly."""
    tmp = tmp_name(path)
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, **kw)
    for n in range(10):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if n == 9:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.3)


def warn_full(what, got, cap):
    """A list that came back exactly as long as its limit may be cut off (2026-12-28) - say so (stderr: --signature
    prints its JSON on stdout)."""
    if got >= cap:
        print(f"  ! {what}: monday returned {got} (the limit) - some may be missing", file=sys.stderr)


def link_url(text):
    text = (text or "").strip()
    m = re.search(r"https?://\S+", text)      # "Title, City | Dealer - https://..." -> the URL
    if m:
        return m.group(0)
    if " - " in text:
        return text.split(" - ", 1)[1].strip()
    return text


def design_ready(recs):
    """User, 2026-12-16: "everything that is assigned to me that already has a design put them on the claude turn".
    A Final MLP assigned to the owner with a BLANK monday status counts as Assigned when its parent's Page Design
    subitem already holds a Figma link. monday itself is not changed (read-only); the row is marked design_ready."""
    blank = [r for r in recs if r["type"] == "MLP" and not stnorm(r["status"])]
    found = 0
    for part in chunks(blank, 50):
        # limit:100 (2026-12-28): items(ids:) returns only 25 by default - pages 26-50 of a chunk were silently skipped
        d = gql('query($ids:[ID!]) { items(ids:$ids, limit:100) { id subitems { id name column_values(ids:["status","link_mkypndq6"]) { id text } } } }',
                {"ids": [str(r["item_id"]) for r in part]})
        subs = {int(it["id"]): it.get("subitems") or [] for it in d.get("items") or []}
        for r in part:
            figma = doc = pd_status = pd_id = None
            for s in subs.get(r["item_id"], []):
                cv = {c["id"]: c.get("text") or "" for c in s.get("column_values") or []}
                url = link_url(cv.get("link_mkypndq6"))
                name = (s.get("name") or "").strip().lower()
                if name == "page design" and "figma.com" in (url or ""):
                    figma, pd_status, pd_id = url, cv.get("status") or "", int(s["id"])
                elif name == "mlp content" and url and "google.com" in url:
                    doc = url
            if figma:
                r["status"] = "Assigned"
                r["design_ready"] = {"figma": figma, "content_doc": doc, "page_design_status": pd_status, "page_design_id": pd_id}
                found += 1
    return found


DESIGN_OPEN = ("needs revision", "working on it")   # Page Design statuses that mean "the design is not finished yet" (stnorm form)
HOLD_FILE = HERE / "webapp" / "design_hold.json"


def design_hold(recs):
    """User, 2026-12-23: "If the revision or MLP that was assigned to me is still under design revision dont show it yet
    on the tracker wait for the design to be finish and after that show it to the tracker". An open MLP whose parent's
    Page Design subitem is Needs Revision / Working on it is held back (not a tracker row, not in Claude's queue) and
    listed in webapp/design_hold.json; it shows again on the first refresh after the design moves on (Waiting for
    Review, Approved...). READ-ONLY, one call per 50 pages. Returns (kept, held). Never raises: on an error nothing is held."""
    cand = [r for r in recs if r["type"] == "MLP" and not is_done(r["status"])]
    held = []
    try:
        for part in chunks(sorted({r["item_id"] for r in cand}), 50):
            # limit:100 (2026-12-28): the default of 25 dropped parents 26-50 -> their pages were never held
            d = gql('query($ids:[ID!]) { items(ids:$ids, limit:100) { id subitems { id name column_values(ids:["status"]) { id text } } } }',
                    {"ids": [str(i) for i in part]})
            for it in d.get("items") or []:
                for s in it.get("subitems") or []:
                    if (s.get("name") or "").strip().lower() != "page design":
                        continue
                    st = ((s.get("column_values") or [{}])[0].get("text") or "").strip()
                    if stnorm(st) in DESIGN_OPEN:
                        for r in cand:
                            if r["item_id"] == int(it["id"]):
                                held.append(dict(r, page_design_status=st, page_design_id=int(s["id"])))
    except Exception as e:   # noqa: BLE001 - a failed check must not hide pages
        print(f"  ! design-hold check failed, nothing held: {e}"[:300])
        held = []
    ids = {h["subitem_id"] for h in held}
    write_json(HOLD_FILE, {"checked_at": datetime.now().strftime("%Y-%m-%d %H:%M"), "items": held}, indent=1, ensure_ascii=False)
    if held:
        print(f"  {len(held)} page(s) held until the design is finished: "
              + "; ".join(f"{h['dealer']} - {h['mlp']} (Page Design: {h['page_design_status']})" for h in held))
    return [r for r in recs if r["subitem_id"] not in ids], held


def held_ids():
    try:
        return {int(h["subitem_id"]) for h in json.loads(HOLD_FILE.read_text(encoding="utf-8")).get("items", [])}
    except (OSError, ValueError, KeyError):
        return set()


# ---------------------------------------------------------------- steps 1 + 2
def signature():
    """Cheap change check for auto-update (user, 2026-11-13: "update if it was updated on monday").
    ONE monday call (A3 = Pro plan: 10,000 calls a day for the whole account): every subitem under the parent items of
    your open pages (Final MLP, Final Mobile Check, city pages...) with its last-change time and newest comments/replies.
    Same answer = nothing changed on your pages. New assignments elsewhere are caught by the full refresh every 30 min."""
    import hashlib
    try:
        parents = sorted({int(i["item_id"]) for i in json.load(open(DATA, encoding="utf-8")).get("items", []) if i.get("item_id")})
    except (OSError, ValueError):
        parents = []
    try:   # pages held for their design: a Page Design status change must bring them in right away (2026-12-23)
        parents = sorted(set(parents) | {int(h["item_id"]) for h in json.loads(HOLD_FILE.read_text(encoding="utf-8")).get("items", [])})
    except (OSError, ValueError, KeyError):
        pass
    try:   # approved pages with an open Metatags revision (2026-12-29): the Revisions tab lists them, so watch them too
        parents = sorted(set(parents) | {int(p["item_id"]) for p in json.loads((HERE / "webapp" / "assigned.json").read_text(encoding="utf-8"))["projects"]
                                         for s in p["subitems"] if s["name"].lower() == "metatags & metadata" and stnorm(s["status"]) == "needs revision"})
    except (OSError, ValueError, KeyError):
        pass
    if not parents:
        return {"sig": "none", "subitems": 0}
    d = gql("query($ids:[ID!]) { items(ids:$ids, limit:100) { id subitems { id updated_at updates(limit:3) { id updated_at } } } }",
            {"ids": [str(p) for p in parents]})
    warn_full("change check: parent items", len(d["items"]), 100)
    parts, own = [], {}
    for it in d["items"]:
        mark = own.setdefault(str(it["id"]), [])
        for sub in it.get("subitems") or []:
            mark.append(f'{sub["id"]}:{sub["updated_at"]}:' + ",".join(f'{u["id"]}@{u["updated_at"]}' for u in sub.get("updates") or []))
        parts += mark
    new = new_assignments()
    parts += [f"new:{i}" for i in new]   # a page assigned to you that the tracker doesn't know yet -> full refresh now
    parts.sort()
    return {"sig": hashlib.sha1("|".join(parts).encode()).hexdigest(), "subitems": len(parts), "new": new,
            "parents": {k: hashlib.sha1("|".join(sorted(v)).encode()).hexdigest()[:16] for k, v in own.items()}}   # per page: which one changed (2026-12-29)


BOARDS_CACHE = HERE / "webapp" / "subitem_boards.json"
DEALER_BOARDS = {}   # norm(board name) -> board id, filled by subitem_boards()


def new_assignments(minutes=20):
    """New assignments within about 2 minutes (user, 2026-11-19: "can we make the update live?" - Mulberry, FL waited
    for the 30-minute full check). ONE monday call: the activity log of every dealer's subitem board for the last
    `minutes`; "add_owner" events for the owner = a subitem was just assigned to you. Returns the ids the
    tracker doesn't know yet (not in assigned.json / mlp_data.json). Never raises: the normal check must keep working."""
    try:
        boards = json.loads(BOARDS_CACHE.read_text(encoding="utf-8"))
        owner = str(int(settings.get("owner_id") or 0))
        if not boards or owner == "0":
            return []
        known = set()
        try:
            for p in json.load(open(HERE / "webapp" / "assigned.json", encoding="utf-8")).get("projects", []):
                known |= {int(s["subitem_id"]) for s in p.get("subitems", [])}
        except (OSError, ValueError, KeyError):
            pass
        try:
            d = json.load(open(DATA, encoding="utf-8"))
            known |= {int(i["subitem_id"]) for k in ("items", "approved") for i in d.get(k, []) if i.get("subitem_id")}
        except (OSError, ValueError):
            pass
        known |= held_ids()   # held for the design: already known, not a "new page"
        since =datetime.fromtimestamp(time.time() - minutes * 60, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        r = gql('query($ids:[ID!], $f:ISO8601DateTime) { boards(ids:$ids, limit:100) { activity_logs(from:$f, limit:100) '
                '{ event data } } }', {"ids": boards, "f": since})
        new = set()
        warn_full("new-assignment check: boards", len(r["boards"]), 100)
        for b in r["boards"]:
            warn_full("new-assignment check: activity log of one board", len(b.get("activity_logs") or []), 100)
            for a in b.get("activity_logs") or []:
                if a.get("event") != "add_owner":   # the assignment itself ("subscribe" also happens on mentions)
                    continue
                data = json.loads(a.get("data") or "{}")
                pid = data.get("pulse_id") or data.get("item_id")
                if str(data.get("subscribed_id")) == owner and pid and int(pid) not in known:
                    new.add(int(pid))
        return sorted(new)
    except Exception:
        return []


def subitem_boards():
    d = gql("query($w:[ID!]) { boards(workspace_ids:$w, limit:500) { id name } }", {"w": [int(settings.get("workspace_id"))]})
    skip = settings.get("skip_boards") or SKIP
    warn_full("workspace boards", len(d["boards"]), 500)
    out = []
    for b in d["boards"]:
        n = b["name"]
        if n.startswith("Subitems of ") and not any(s.lower() in n.lower() for s in skip):
            out.append(b["id"])
        elif not n.startswith("Subitems of "):
            DEALER_BOARDS[norm(n)] = int(b["id"])   # main dealer boards, for unassigned_mlps() (no extra call)
    try:   # the 2-minute check reads this list instead of asking monday for it again
        BOARDS_CACHE.write_text(json.dumps(out), encoding="utf-8")
    except OSError:
        pass
    return out


ITEM_FIELDS = '''id name parent_item { id name board { id name } column_values(types:[status]) { id text column { title } } }
  column_values(ids:["status","date0","date_mkyp4bky","link_mkypndq6"]) { id text }'''
# parent status columns (2026-12-22): the project row's "Site Live ?" column (title differs per board: "Site Live?",
# "SLP Done?", "Site Live Done?") - "Complete" = the page is live -> it leaves the Go live tab (user: "If they are tag as
# live in monday remove them in go live in the tracker so that its not confusing")
SITE_LIVE_COL = re.compile(r"site\s*live|^slp\b", re.I)


def parent_site_live(p):
    """The project row's Site Live column text ('' when the board has none)."""
    for c in (p or {}).get("column_values") or []:
        if SITE_LIVE_COL.search(((c.get("column") or {}).get("title") or "").strip()):
            return (c.get("text") or "").strip()
    return ""


def owner_subitems(boards, owner_id):
    rules = '[{column_id:"person", compare_value:["person-%d"], operator:any_of}]' % owner_id
    found = []
    for ids in chunks(boards, 25):
        d = gql('query($ids:[ID!]) { boards(ids:$ids, limit:100) { id items_page(limit:200, query_params:{rules:%s}) '
                '{ cursor items { %s } } } }' % (rules, ITEM_FIELDS), {"ids": ids})
        for b in d["boards"]:
            page = b["items_page"]
            found += page["items"]
            cur = page.get("cursor")
            while cur:
                nx = gql('query($c:String!) { next_items_page(limit:200, cursor:$c) { cursor items { %s } } }' % ITEM_FIELDS, {"c": cur})
                found += nx["next_items_page"]["items"]
                cur = nx["next_items_page"].get("cursor")
    return found


# ---------------------------------------------------------------- quick refresh (user, 2026-12-29: "re-read only the pages that changed")
# A full refresh reads ~70 boards (over a minute). It leaves what it read in _monday_cache.json; the quick refresh re-reads only
# the changed parents, puts them in place of the old ones and then does everything else in main() the same way. Anything unusual
# (no / old cache, another owner, a page monday did not return) = full refresh.
CACHE = HERE / "_monday_cache.json"
CACHE_MAX_MIN = 60
QUICK_FIELDS = ITEM_FIELDS.replace('"link_mkypndq6"]) { id text }', '"link_mkypndq6","person"]) { id text value }').replace("id name parent_item", "id name state parent_item", 1)


def arg_ids(name):
    a = next((x.split("=", 1)[1] for x in sys.argv if x.startswith(f"--{name}=")), "")
    return [int(x) for x in a.split(",") if x.strip().isdigit()]


def load_cache(owner_id):
    try:
        c = json.loads(CACHE.read_text(encoding="utf-8"))
        age = (datetime.now() - datetime.strptime(c["full_at"], "%Y-%m-%d %H:%M:%S")).total_seconds() / 60
        return c if c.get("owner_id") == owner_id and c.get("raw") and 0 <= age <= CACHE_MAX_MIN else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def is_mine(sub, owner_id):
    """The owner is a PERSON on this subitem (same as the full read's person rule - a team does not count)."""
    v = next((c.get("value") for c in sub.get("column_values") or [] if c["id"] == "person"), None)
    try:
        who = (json.loads(v or "null") or {}).get("personsAndTeams") or []
    except ValueError:
        who = []
    return any(p.get("kind") == "person" and str(p.get("id")) == str(owner_id) for p in who)


def quick_read(parents, new, cache, owner_id):
    """(all assigned subitems with the changed parents re-read, the parents that were re-read) or (None, why not)."""
    parents = {int(p) for p in parents}
    if new:
        d = gql("query($ids:[ID!]) { items(ids:$ids, limit:100) { id parent_item { id } } }", {"ids": [str(i) for i in new]})
        got = {int(i["id"]): int((i.get("parent_item") or {}).get("id") or 0) for i in d["items"]}
        if any(not got.get(int(i)) for i in new):
            return None, "a new assignment was not returned"
        parents |= {got[int(i)] for i in new}
    if not parents:
        return None, "no changed page given"
    fresh = {}
    for ids in chunks(sorted(parents), 20):
        d = gql("query($ids:[ID!]) { items(ids:$ids, limit:100) { id state subitems { %s } } }" % QUICK_FIELDS, {"ids": [str(i) for i in ids]})
        for it in d["items"]:
            if it.get("state") == "active":
                fresh[int(it["id"])] = [s for s in it.get("subitems") or [] if s.get("state") == "active" and is_mine(s, owner_id)]
    if set(fresh) != parents:
        return None, "a changed page was not returned"
    for subs in fresh.values():      # exactly the shape the full read has
        for s in subs:
            s.pop("state", None)
            s["column_values"] = [{"id": c["id"], "text": c.get("text")} for c in s["column_values"] if c["id"] != "person"]
    if any(int(n) not in {int(s["id"]) for subs in fresh.values() for s in subs} for n in new):
        return None, "a new assignment is not on its page"
    out, placed = [], set()
    for it in cache["raw"]:
        pid = int((it.get("parent_item") or {}).get("id") or 0)
        if pid not in fresh:
            out.append(it)
        elif pid not in placed:
            placed.add(pid)
            out += fresh[pid]
    for pid in sorted(parents - placed):
        out += fresh[pid]
    return out, parents


def review_status(ids):
    """monday status right now of these subitems and of every subitem beside them (Mark as posted, user 2026-12-29).
    One read-only call, writes nothing: {subitem id: {"status": .., "subs": {subitem name: status}}}."""
    st = 'column_values(ids:["status"]) { text }'
    d = gql("query($ids:[ID!]) { items(ids:$ids, limit:100) { id %s parent_item { subitems { name %s } } } }" % (st, st), {"ids": [str(i) for i in ids]})
    txt = lambda x: ((x.get("column_values") or [{}])[0].get("text") or "").strip()
    return {str(i["id"]): {"status": txt(i), "subs": {(s.get("name") or "").strip().lower(): txt(s)
                                                       for s in (i.get("parent_item") or {}).get("subitems") or []}} for i in d["items"]}


def drop_assigned_now(raw):
    """Quick refresh: a page that just got a developer (you) leaves the "No developer yet" list without re-reading the boards."""
    f = HERE / "webapp" / "unassigned.json"
    try:
        j = json.loads(f.read_text(encoding="utf-8"))
        mine = {int(i["id"]) for i in raw}
        keep = [u for u in j["items"] if int(u["subitem_id"]) not in mine]
        if len(keep) != len(j["items"]):
            write_json(f, dict(j, items=keep), indent=1, ensure_ascii=False)
    except (OSError, ValueError, KeyError, TypeError):
        pass


def page_all(page, fields, limit):
    """Every item of one items_page answer: follows next_items_page cursors like owner_subitems (2026-12-28 - a board
    with more than `limit` items was cut off silently)."""
    found, cur = list(page.get("items") or []), page.get("cursor")
    while cur:
        nx = gql('query($c:String!) { next_items_page(limit:%d, cursor:$c) { cursor items { %s } } }' % (limit, fields), {"c": cur})
        found += nx["next_items_page"]["items"]
        cur = nx["next_items_page"].get("cursor")
    return found


def to_record(it):
    p = it.get("parent_item") or {}
    pname = (p.get("name") or "").strip()
    # a city page = parent named "City Pages" OR a subitem named after a place ("Orlando, FL", "Kansas City, MO/KS").
    # 2026-11-20: One Legacy Motors' city pages sit under "Month 3-4 - We Buy Page [NOV-DEC]" and were skipped.
    city = "city page" in pname.lower() or bool(re.search(r",\s*[A-Z]{2}\b", it.get("name") or ""))
    if not city and "final mlp" not in (it.get("name") or "").lower():
        return None
    cv = {c["id"]: c.get("text") or "" for c in it.get("column_values") or []}
    rec = {"subitem_id": int(it["id"]), "dealer": (p.get("board") or {}).get("name", "").strip(),
           "board_id": int((p.get("board") or {}).get("id") or 0), "item_id": int(p.get("id") or 0),
           "mlp": (it["name"].strip() if city else pname), "status": cv.get("status") or "",
           "assigned": cv.get("date0") or None, "due": cv.get("date_mkyp4bky") or None,
           "live_url": link_url(cv.get("link_mkypndq6")), "type": "City Page" if city else "MLP"}
    return rec


# finished statuses of a page besides Approved (2026-12-18), stnorm form. "Sitemap Only" added 2026-12-28: the web app
# already counts it as live (index.html liveIsLive) - 10 Mercedes-Benz of Alexandria city pages stayed open forever.
LIVE_DONE = ("on sitemap", "sitemap only", "site live", "live")


def is_done(status):
    """Approved or one of the LIVE_DONE statuses (case / spaces do not count)."""
    s = stnorm(status)
    return s == "approved" or s in LIVE_DONE
SIDE_TASKS = ("final mlp", "final mobile check", "metatags & metadata", "seo review", "site live")


def save_unplaced(raw):
    """Never drop an assignment silently (user, 2026-11-20 #1 - One Legacy Motors' 6 city pages were missing because
    their parent was not named "City Pages"). Every subitem assigned to the owner that is NOT a tracker page and NOT one
    of the known side tasks, and not Approved yet, goes to webapp/unplaced.json -> one amber line in the tracker."""
    out = []
    for it in raw:
        name = (it.get("name") or "").strip()
        cv = {c["id"]: c.get("text") or "" for c in it.get("column_values") or []}
        status = (cv.get("status") or "").strip()
        if to_record(it) or name.lower() in SIDE_TASKS or stnorm(status) == "approved":
            continue
        p = it.get("parent_item") or {}
        out.append({"subitem_id": int(it["id"]), "name": name, "status": status or "-", "parent": (p.get("name") or "").strip(),
                    "item_id": int(p.get("id") or 0), "dealer": ((p.get("board") or {}).get("name") or "").strip(),
                    "board_id": int((p.get("board") or {}).get("id") or 0)})
    out = list({u["subitem_id"]: u for u in out}.values())
    write_json(HERE / "webapp" / "unplaced.json", {"checked_at": datetime.now().strftime("%Y-%m-%d %H:%M"), "items": out},
               indent=1, ensure_ascii=False)
    if out:
        print(f"  {len(out)} assigned task(s) the tracker could not place: " + "; ".join(f"{u['dealer']} - {u['name']}" for u in out))


META_TITLE = re.compile(r"^\W*meta\s*title\s*[:\-\u2013]\s*(.+)$", re.I | re.M)
META_DESC = re.compile(r"^\W*meta\s*description\s*[:\-\u2013]\s*(.+)$", re.I | re.M)


def meta_revisions(projects, owner_id):
    """Revisions tab (user, 2026-12-29: "put if the revision is for metatags or for MLP"): a Metatags & Metadata subitem on Needs
    Revision gets QA's newest comment + the newest meta title / description written there (SEO posts them). One read-only call,
    only when there is one. Never raises: the rest of the refresh must keep working."""
    subs = {s["subitem_id"]: s for p in projects for s in p["subitems"]
            if s["name"].lower() == "metatags & metadata" and stnorm(s["status"]) == "needs revision"}
    try:
        for ids in chunks(sorted(subs), 50):
            d = gql("query($ids:[ID!]) { items(ids:$ids, limit:100) { id updates(limit:20) { created_at creator { id name } text_body "
                    "replies { created_at creator { id name } text_body } } } }", {"ids": [str(i) for i in ids]})
            for it in d["items"]:
                posts = sorted((x for u in it.get("updates") or [] for x in [u, *(u.get("replies") or [])]), key=lambda x: x["created_at"], reverse=True)
                s = subs[int(it["id"])]
                ask = next((x for x in posts if str((x.get("creator") or {}).get("id")) != str(owner_id)), None)
                if ask:
                    s["comment"] = {"by": (ask.get("creator") or {}).get("name") or "", "at": ask["created_at"], "text": (ask.get("text_body") or "").strip()[:600]}
                for key, rx in (("meta_title", META_TITLE), ("meta_desc", META_DESC)):
                    m = next((m for m in (rx.search(x.get("text_body") or "") for x in posts) if m), None)
                    if m:
                        s[key] = m.group(1).strip()
    except Exception as e:   # noqa: BLE001
        print(f"  ! metatags comments not read: {type(e).__name__}")


def save_assigned(raw):
    """Assigned tab (user, 2026-11-18: "add a tab for assigned projects even the projects that is not done yet or claude
    is not working for it yet"): EVERY subitem assigned to the owner (Final MLP, Final Mobile Check, Metatags & Metadata,
    SEO Review, Site Live, city pages...), grouped by project. Same data as the full refresh - no extra monday call."""
    projects = {}
    for it in raw:
        p = it.get("parent_item") or {}
        if not p.get("id"):
            continue
        cv = {c["id"]: c.get("text") or "" for c in it.get("column_values") or []}
        pr = projects.setdefault(p["id"], {"item_id": int(p["id"]), "project": (p.get("name") or "").strip(),
                                           "dealer": (p.get("board") or {}).get("name", "").strip(),
                                           "board_id": int((p.get("board") or {}).get("id") or 0),
                                           "site_live": parent_site_live(p), "subitems": []})
        if any(s["subitem_id"] == int(it["id"]) for s in pr["subitems"]):
            continue
        pr["subitems"].append({"subitem_id": int(it["id"]), "name": (it.get("name") or "").strip(),
                               "status": (cv.get("status") or "").strip(), "assigned": cv.get("date0") or None,
                               "due": cv.get("date_mkyp4bky") or None})
    meta_revisions(projects.values(), settings.get("owner_id"))
    out = {"refreshed_at": datetime.now().strftime("%Y-%m-%d %H:%M"), "projects": list(projects.values())}
    write_json(HERE / "webapp" / "assigned.json", out, indent=1, ensure_ascii=False)


def unassigned_mlps(boards_by_name):
    """MLPs with no developer yet in the user's own dealerships (user, 2026-12-07: "if there are no assigned developer
    under those dealership in their MLP show them to the tracker"). Dealers = settings "my_dealers" (the user's 20).
    An MLP = a parent item with a "Final MLP" subitem; no developer = that subitem's People column has no PERSON
    (team tags like "Web Developers" / "Quality Analysts" don't count) and it is not Approved yet. READ-ONLY, ~5 calls,
    only on a full refresh. Written to webapp/unassigned.json -> "No developer yet" section on the Assigned tab.
    Never raises: the normal refresh must keep working."""
    try:
        want = {norm(d): d for d in settings.get("my_dealers") or []}
        ids, missing = {}, []
        for n, dn in want.items():
            b = boards_by_name.get(n)
            if b:
                ids[b] = dn
            else:
                missing.append(dn)
        sub = 'subitems { id name column_values(ids:["person","status"]) { id text value } }'
        fields = 'id name group { title } ' + sub
        out = []
        for grp in chunks(sorted(ids), 4):
            d = gql('query($ids:[ID!]) { boards(ids:$ids) { id name items_page(limit:500) { cursor items { %s } } } }' % fields,
                    {"ids": [str(i) for i in grp]})
            for b in d["boards"]:
                for it in page_all(b["items_page"], fields, 500):   # all pages of the board, not the first 500 (2026-12-28)
                    subs = {(s.get("name") or "").strip().lower(): s for s in it.get("subitems") or []}
                    fm = subs.get("final mlp")
                    if not fm:
                        continue
                    cv = {c["id"]: c for c in fm.get("column_values") or []}
                    status = ((cv.get("status") or {}).get("text") or "").strip()
                    if stnorm(status) == "approved":
                        continue
                    try:
                        pt = (json.loads((cv.get("person") or {}).get("value") or "null") or {}).get("personsAndTeams") or []
                    except ValueError:
                        pt = []
                    if any(p.get("kind") == "person" for p in pt):
                        continue

                    def st(name):
                        s = subs.get(name)
                        if not s:
                            return None
                        c = {x["id"]: x for x in s.get("column_values") or []}.get("status") or {}
                        return (c.get("text") or "").strip()
                    out.append({"dealer": ids.get(int(b["id"])) or b["name"], "board_id": int(b["id"]), "item_id": int(it["id"]),
                                "mlp": (it.get("name") or "").strip(), "group": ((it.get("group") or {}).get("title") or "").strip(),
                                "subitem_id": int(fm["id"]), "status": status, "team": (cv.get("person") or {}).get("text") or "",
                                "design": st("page design"), "content": st("mlp content")})
        out.sort(key=lambda u: (u["dealer"].lower(), u["mlp"].lower()))
        write_json(HERE / "webapp" / "unassigned.json", {"checked_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                   "dealers": sorted(want.values()), "missing_boards": missing, "items": out}, indent=1, ensure_ascii=False)
        print(f"  {len(out)} MLP(s) with no developer yet in your {len(ids)} dealerships"
              + (f" (no monday board for: {', '.join(missing)})" if missing else ""))
    except Exception as e:   # noqa: BLE001
        print(f"  ! no-developer check failed: {e}"[:300])


# ---------------------------------------------------------------- step 2b
# updates(limit:50) (2026-12-28, was 15): a busy subitem's older QA comments fell off the list. 5 parents per call instead
# of 10 keeps the query cost about where it was (today's busiest subitem has 7 updates).
UPD_LIMIT = 50
UPD = '''updates(limit:%d) { id created_at creator { id name } text_body assets { id name public_url }
  replies { id created_at creator { id name } text_body } }''' % UPD_LIMIT


def parent_updates(parent_ids):
    items = []
    for ids in chunks(sorted(set(parent_ids)), 5):
        d = gql('query($ids:[ID!]) { items(ids:$ids, limit:100) { id subitems { id name board { id } column_values(ids:["status","person"]) { id text } %s } } }' % UPD,
                {"ids": [str(i) for i in ids]})
        items += d["items"]
        for it in d["items"]:
            for s in it.get("subitems") or []:
                warn_full(f"updates of subitem {s.get('id')} ({(s.get('name') or '').strip()})", len(s.get("updates") or []), UPD_LIMIT)
    return {"items": items}


# ---------------------------------------------------------------- step 3b
def refresh_cms():
    """Dealer Login and Setup board: CMS name + CMS link (the column's URL) + the item id (= Credentials button, 2026-11-20)."""
    fields = 'id name column_values(ids:["link_mkzsam3e"]) { text value }'
    d = gql('query { boards(ids:[%d]) { items_page(limit:500) { cursor items { %s } } } }' % (CMS_BOARD, fields))
    cms, links = {}, {}
    for it in page_all(d["boards"][0]["items_page"], fields, 500):   # every dealer, not the first 500 (2026-12-28)
        cv = it["column_values"][0] if it["column_values"] else {}
        t = (cv.get("text") or "").strip()
        try:
            url = (json.loads(cv.get("value") or "null") or {}).get("url") or ""
        except ValueError:
            url = ""
        name = it["name"].strip()
        if t:
            cms[name] = t.split(" - ", 1)[0].strip()
        links[name] = {"cms": url.strip() if url.strip().lower().startswith("http") else "", "item": str(it["id"])}
    write_json(HERE / "cms_directory.json", {"source": f"monday board 'Dealer Login and Setup' ({CMS_BOARD}), column CMS (link_mkzsam3e)",
               "checked_at": date.today().isoformat(), "board": CMS_BOARD, "cms": cms, "links": links}, indent=1, ensure_ascii=False)
    return len(cms)


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def run(*args):
    r = subprocess.run([PY, "-I", *[str(a) for a in args]], cwd=str(HERE), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    global TOKEN
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    TOKEN = token()
    if "--signature" in sys.argv:
        print(json.dumps(signature()))
        return
    if arg_ids("review"):
        print(json.dumps(review_status(arg_ids("review"))))
        return
    if "--check" in sys.argv:
        me = gql("{ me { id name } }")["me"]
        print(f"Token OK - monday user: {me['name']} ({me['id']})")
        return
    if "--usage" in sys.argv:            # monday API calls used today by the whole account (Settings tab)
        d = gql("{ platform_api { daily_limit { base } daily_analytics { by_day { day usage } } } }")["platform_api"]
        days = (d.get("daily_analytics") or {}).get("by_day") or []
        print(json.dumps({"limit": (d.get("daily_limit") or {}).get("base"), "days": days[:7]}))
        return
    old = json.load(open(DATA, encoding="utf-8")) if DATA.exists() else {}
    owner, owner_id = settings.get("owner_name"), int(settings.get("owner_id") or 0)
    if not owner_id:   # first refresh on this PC: the monday user of the token owns the tracker
        me = gql("{ me { id name } }")["me"]
        owner, owner_id = me["name"], int(me["id"])
        settings.save({"owner_name": owner, "owner_id": owner_id})
        print(f"First refresh: tracker owner set to {owner} ({owner_id}) from your monday token")
    t0 = time.time()
    only, new_ids = arg_ids("only"), arg_ids("new")
    cache, quick = (load_cache(owner_id), None) if only or new_ids else (None, None)
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S}  refresh (direct, read-only)")
    if only or new_ids:
        raw, quick = quick_read(only, new_ids, cache, owner_id) if cache else (None, "no recent full read")
        if raw is None:
            print(f"  quick refresh not possible ({quick}) - reading everything")
            quick = None
    full_at = cache["full_at"] if quick else datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if quick:
        boards = []
        print(f"  quick refresh: {len(quick)} changed page(s) re-read")
    else:
        boards = subitem_boards()
        raw = owner_subitems(boards, owner_id)
    raw_read = json.loads(json.dumps(raw))      # as monday sent it, for the cache
    recs = [r for r in (to_record(i) for i in raw) if r]
    recs = list({r["subitem_id"]: r for r in recs}.values())
    # Final Mobile Check subitems (same query, no extra monday call): an MLP whose Final MLP is Approved stays in the
    # tracker while its Final Mobile Check still needs work (user, 2026-11-16: 2026 Buick Envision had a Final Mobile
    # Check revision but was dropped because the Final MLP was approved).
    fmc = {}
    for it in raw:
        if (it.get("name") or "").strip().lower() == "final mobile check" and it.get("parent_item"):
            cv = {c["id"]: c.get("text") or "" for c in it.get("column_values") or []}
            fmc[int(it["parent_item"]["id"])] = {"status": cv.get("status") or "", "id": int(it["id"])}
    print(f"  {'quick read' if quick else str(len(boards)) + ' dealer boards read'}, {len(recs)} Final MLP / city page subitems of {owner}")
    n_ready = design_ready(recs)
    if n_ready:
        print(f"  {n_ready} Final MLP with a blank monday status but a Figma design - counted as Assigned (Claude's turn)")
    recs, held = design_hold(recs)
    save_assigned(raw)
    save_unplaced(raw)
    drop_assigned_now(raw) if quick else unassigned_mlps(DEALER_BOARDS)

    old_items = {int(i["subitem_id"]): i for i in old.get("items", [])}
    old_appr = {int(a["subitem_id"]): a for a in old.get("approved", [])}
    # An MLP counts as Approved only when BOTH its Final MLP and its Final Mobile Check are Approved on monday
    # (user, 2026-11-16: "it will not be set to approved not until the Final MLP and the Final Mobile check" are approved).
    # No Final Mobile Check assigned to the owner = nothing to wait for.
    def mobile_open(r):
        f = fmc.get(r["item_id"])
        if r["type"] != "MLP" or stnorm(r["status"]) != "approved" or not f:
            return None
        return f if stnorm(f["status"]) != "approved" else None
    for r in recs:
        f = mobile_open(r)
        if f:
            r.update({"status": f["status"], "mobile_only": True, "final_mlp_status": "Approved", "fmc_subitem_id": f["id"]})
    # finished like Approved (user, 2026-12-18): a city page set to On Sitemap / Site Live / Live on monday is done - it
    # leaves the work lists (it fell into On hold) and goes on the Approved list with that status. Folder clean-up still
    # waits for a real "Approved" (project_folders.json keeps the monday status).
    done = lambda r: is_done(r["status"])
    items = [r for r in recs if not done(r)]
    approved = []
    for r in recs:
        if not done(r):
            continue
        a = {k: r[k] for k in ("dealer", "mlp", "subitem_id", "item_id", "board_id", "assigned", "due", "live_url")}
        if stnorm(r["status"]) != "approved":
            a["done_as"] = r["status"]
        prev = old_appr.get(r["subitem_id"])
        a["first_seen_approved"] = (prev or {}).get("first_seen_approved") or date.today().isoformat()
        a["approved_before_tracking"] = (prev or {}).get("approved_before_tracking", r["subitem_id"] not in old_items)
        if r["type"] == "City Page":
            a["type"] = "City Page"
        approved.append(a)
    items.sort(key=lambda i: (i["dealer"].lower(), i["type"] != "MLP", i["mlp"]))

    added = [i for i in items if i["subitem_id"] not in old_items]
    gone = [old_items[s] for s in old_items if s not in {i["subitem_id"] for i in items}]
    changed = [(old_items[i["subitem_id"]]["status"], i) for i in items
               if i["subitem_id"] in old_items and old_items[i["subitem_id"]].get("status") != i["status"]]

    data = {"owner": owner, "owner_id": owner_id, "checked_at": date.today().isoformat(),
            "items": items, "refreshed_at": datetime.now().strftime("%Y-%m-%d %H:%M"), "approved": approved}
    write_json(DATA, data, indent=1, ensure_ascii=False)   # temp name with the pid (2026-12-28)

    # 2b revisions
    upd_file = HERE / f"_updates_query.{os.getpid()}.json"   # pid: two overlapping runs never share it (2026-12-28)
    open_ids = {int(i["item_id"]) for i in items}
    kept = {int(u["id"]): u for u in (cache or {}).get("updates") or [] if int(u["id"]) in open_ids - quick} if quick else {}
    upd = {"items": list(kept.values()) + parent_updates(open_ids - set(kept))["items"]}
    with open(upd_file, "w", encoding="utf-8") as fh:
        json.dump(upd, fh, ensure_ascii=False)
    write_json(CACHE, {"full_at": full_at, "owner_id": owner_id, "raw": raw_read, "updates": upd["items"]}, ensure_ascii=False)
    code, out = run(HERE / "make_updates_raw.py", upd_file)
    upd_file.unlink(missing_ok=True)
    if code:
        print("  ! make_updates_raw.py failed:\n" + out[-800:])

    # 3b CMS list only when a dealer is missing
    try:
        cmsf = json.load(open(HERE / "cms_directory.json", encoding="utf-8"))
    except (OSError, ValueError):
        cmsf = {}
    known = {norm(k) for k in cmsf.get("cms", {})}
    # at most once a day: a dealer that is not on the Dealer Login board (e.g. Dalton Toyota) would otherwise re-trigger it
    if "links" not in cmsf or (cmsf.get("checked_at") != date.today().isoformat() and any(norm(i["dealer"]) not in known for i in items)):
        print(f"  CMS list refreshed ({refresh_cms()} dealers) - a dealer was missing")
    # CMS logins backup (2026-12-10): encrypted copy for when monday is down - at most every 12 hours, counts only in the log
    try:
        import creds
        note = creds.maybe_sync(gql)
        if note:
            print("  " + note)
    except Exception as e:   # never let the backup break a refresh; no message text (it could echo data)
        print(f"  ! CMS logins backup skipped ({type(e).__name__})")

    # intake for new Assigned MLPs
    # 2026-12-28: never when brief.json is already there - a page back from the design hold (or back on the tracker) counts
    # as "added" and intake rewrote its brief (and its intake_at) every time.
    added_ids = {i["subitem_id"] for i in added}
    for i in items:
        dr = i.get("design_ready")
        has_brief = (Path(settings.get("mlp_root") or "") / i["dealer"] / f"{i['mlp']}, {i['dealer']}" / "brief.json").exists()
        if i["type"] == "MLP" and stnorm(i["status"]) == "assigned" and (i["subitem_id"] in added_ids or dr) and not has_brief:
            ids = [str(i["subitem_id"])] + ([str(dr["page_design_id"]), str(i["item_id"])] if dr else [])
            d = gql('query($ids:[ID!]) { items(ids:$ids) { updates(limit:30) { id created_at creator { name } text_body body } } }',
                    {"ids": ids})
            if dr:      # the brief may sit on Page Design / the parent; the Figma + content doc come from the subitem links
                d["design"] = {"figma": dr["figma"], "content_doc": dr["content_doc"]}
            f = HERE / f"_intake_query.{os.getpid()}.json"   # pid (2026-12-28)
            with open(f, "w", encoding="utf-8") as fh:
                json.dump(d, fh, ensure_ascii=False)
            code, out = run(HERE / "production.py", "intake", f, i["dealer"], i["mlp"])
            f.unlink(missing_ok=True)
            print(f"  intake {i['dealer']} - {i['mlp']}: {'ok' if code == 0 else 'FAILED'}")

    # 4 build the tracker
    code, out = run(HERE / "build_mlp_tracker.py")
    if code:
        print("  ! build_mlp_tracker.py failed:\n" + out[-1500:])
        sys.exit(1)

    # 4c project folder status + clean-up of approved projects
    # 2026-12-28: a broken project_folders.json is reported and left alone (never overwritten); written in one step
    pf = HERE / "project_folders.json"
    cleanup = ""
    try:
        cfg = json.load(open(pf, encoding="utf-8"))
        if not isinstance(cfg.get("projects"), list):
            raise ValueError("no projects list")
    except (OSError, ValueError, AttributeError) as e:
        cfg = None
        print(f"  ! project_folders.json could not be read ({type(e).__name__}: {str(e)[:120]}) - folder status and clean-up "
              "skipped; the file was not changed. Fix it or restore a copy.")
    if cfg is not None:
        by_key = {(r["dealer"], r["mlp"]): r["status"] for r in recs}
        newly_approved = 0
        for e in cfg["projects"]:
            st = by_key.get((e["dealer"], e["mlp"]))
            if st and e.get("status") != st:
                newly_approved += stnorm(st) == "approved"
                if stnorm(e.get("status")) == "approved":     # back from Approved (Final Mobile Check revision): clean again later
                    e.pop("cleaned", None)
                e["status"] = st
        write_json(pf, cfg, indent=1)
        if any(e.get("status") == "Approved" and not e.get("cleaned") for e in cfg["projects"]):
            code, cleanup = run(HERE / "cleanup_approved.py", "--delete")

    # 5 report
    st = json.load(open(HERE / "tracker_state.json", encoding="utf-8"))
    revs = [i for i in st["items"] if (i.get("claude") or "").startswith("Revision")]
    lines = [f"Rows: {len(items)} ({sum(i['type'] == 'MLP' for i in items)} MLPs, {sum(i['type'] == 'City Page' for i in items)} city pages); approved list: {len(approved)}",
             "Added: " + (", ".join(f"{i['dealer']} {i['mlp']} ({i['status']})" for i in added) or "none"),
             "Left the tracker: " + (", ".join(f"{g['dealer']} {g['mlp']}" for g in gone) or "none"),
             "Status changes: " + (", ".join(f"{i['dealer']} {i['mlp']}: {a} -> {i['status']}" for a, i in changed) or "none"),
             "Revisions open: " + (", ".join(f"{i['dealer']} {i['mlp']}" for i in revs) or "none")]
    if cleanup.strip():
        lines.append("Clean-up: " + cleanup.strip().splitlines()[-1][:200])
    lines.append(f"Done in {time.time() - t0:.0f}s, no Claude tokens used.")
    print("\n".join("  " + l for l in lines))
    short = f"Refresh (direct): {len(items)} rows; added {len(added)}, left {len(gone)}, status changes {len(changed)}, revisions open {len(revs)}"
    if added or gone or changed:                 # quiet refreshes are not logged (keeps "Other work" honest)
        run(HERE / "summary.py", "--log", short)


if __name__ == "__main__":
    main()
