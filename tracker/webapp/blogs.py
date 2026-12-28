"""Blogs tab (user, 2026-11-17): the blog folders grouped under the dealerships assigned to you for blogs.

Blogs live in one folder each under the blogs folder (default D:/WORK FOLDER/Blogs): cms.html + preview.html + images/.
A blog belongs to a dealer when its cms.html links to the dealer's website (domains in blog_dealers.json),
or, for a dealer with no domain yet, when the dealer's name is in the blog title or the cms.html text.
The dealer list is ../blog_dealers.json (edit it when the assignment changes). Read-only: nothing here changes a file.
"""
import json
import os
import re
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parent / "blog_dealers.json"
DEFAULT_DIR = r"D:\WORK FOLDER\Blogs"
LINK = re.compile(r"https?://(?:www\.)?([a-z0-9.-]+)", re.I)


def config():
    try:
        c = json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception:
        c = {}
    c.setdefault("folder", DEFAULT_DIR)
    c.setdefault("dealers", [])
    return c


def _key(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _blog(path):
    cms = path / "cms.html"
    text = cms.read_text(encoding="utf-8", errors="ignore") if cms.is_file() else ""
    hosts = {}
    for h in LINK.findall(text):
        h = h.lower()
        if "dealerinspire" in h or "dealer.com" in h or "amazonaws" in h or "youtube" in h or "google" in h:
            continue   # image hosts / embeds, not the dealer's own site
        hosts[h] = hosts.get(h, 0) + 1
    files = [f for f in (path / "images").glob("*") if f.is_file()] if (path / "images").is_dir() else []
    times = [f.stat().st_mtime for f in path.glob("*") if f.is_file()] or [path.stat().st_mtime]
    title = re.sub(r"\s+", " ", path.name).strip()
    half = len(title) // 2
    if len(title) % 2 == 0 and title[:half] == title[half:]:
        title = title[:half]   # folder name pasted twice ("...SUV!2027 Audi Q3...SUV!")
    return {"name": path.name, "title": title,
            "hosts": sorted(hosts, key=lambda h: -hosts[h]), "text": _key(re.sub(r"<[^>]+>", " ", text)),
            "has_cms": cms.is_file(), "has_preview": (path / "preview.html").is_file(), "images": len(files),
            "changed": datetime.fromtimestamp(max(times)).strftime("%Y-%m-%d %H:%M")}


def _match(b, dealers):
    for i, d in enumerate(dealers):   # 1) the dealer's own website is linked most in the blog
        doms = [x.lower().removeprefix("www.") for x in d.get("domains", [])]
        if b["hosts"] and b["hosts"][0] in doms:
            return i
    for i, d in enumerate(dealers):   # 2) any of its websites linked
        doms = [x.lower().removeprefix("www.") for x in d.get("domains", [])]
        if any(h in doms for h in b["hosts"]):
            return i
    title = _key(b["title"])
    for i, d in enumerate(dealers):   # 3) the dealer's name in the title or the blog text
        names = [_key(n) for n in [d["name"]] + d.get("aliases", [])]
        if any(n and (n in title or n in b["text"]) for n in names):
            return i
    return None


# ---- monday links (user, 2026-11-17: "a button where it will direct me to the monday location") ----
# Blogs are subitems on one board per dealer in the "Content Team Workspace" (monday_workspace in blog_dealers.json).
# Read-only, cached in blog_monday.json for 30 minutes (Refresh on the tab reads monday again).
MCACHE = HERE / "blog_monday.json"
# columns of the blog boards (same template on every dealer board)
COLS = {"status": "color_mkys6rqp", "date": "date_mkysvqwz", "live": "text_mkyws26", "doc": "file_mkyxkbm6", "writer": "multiple_person_mkys9nyb"}
YOUR_TURN = ["For Web Posting"]   # the web posting step = ours (2026-11-17); change in blog_dealers.json "your_turn"
DONE = ["Published"]
SEO_LIVE = "For SEO Review"   # rule 2026-11-20 (user): For SEO Review + a live link = done, not your turn


def is_done(x):
    st = x.get("status") or ""
    return st in DONE or (st == SEO_LIVE and bool((x.get("live") or "").strip()))
MLOCK = threading.Lock()


def _gql(query):
    sys.path.insert(0, str(HERE.parent))
    import refresh_monday as rm   # read-only helper: refuses anything that is not a query
    if not rm.TOKEN:
        rm.TOKEN = rm.token()
    return rm.gql(query)


def _changed_at(cols):
    """When the Status column last changed, local time "YYYY-MM-DD HH:MM" (monday stores changed_at in UTC)."""
    try:
        v = json.loads(next(x["value"] for x in cols if x["id"] == COLS["status"]) or "{}")
        t = datetime.fromisoformat(v["changed_at"].replace("Z", "+00:00"))
        return t.astimezone().strftime("%Y-%m-%d %H:%M")
    except Exception:
        return ""


COLLAB = "multiple_person_mkzma1fj"   # blog boards' "Collaborator" people column = who the blog is assigned to
DISCOVER_EVERY = 6 * 3600


def discover_dealers(c, m, fresh=False):
    """user, 2026-11-26: "add the blogs that are being assigned to me" - Briggs Kia and Koeppel Subaru blogs had the
    user as Collaborator but never showed, because only the dealers in blog_dealers.json were read. Every 6 hours (or on
    the tab's Refresh) the "Subitems of <dealer>" boards are searched for open blogs with the owner as Collaborator
    (~8 read-only calls); a dealer that is not in the list yet is added to blog_dealers.json ("auto_added")."""
    if not fresh and time.time() - m.get("discovered_at", 0) < DISCOVER_EVERY:
        return c
    sys.path.insert(0, str(HERE.parent))
    import settings
    me = int(settings.get("owner_id") or 0)
    ws = c.get("monday_workspace")
    if not me or not ws:
        m["discovered_at"] = time.time()   # nothing to discover without an owner: not due again for 6 h (2026-12-28)
        return c
    boards = _gql("query { boards(workspace_ids:[%d], limit:500) { id name } }" % int(ws))["boards"]
    sub = [b for b in boards if b["name"].startswith("Subitems of ")]
    found = set()   # monday ignores items_page rules on subitem boards (tested 2026-11-26) -> read 3 columns, match the id
    for k in range(0, len(sub), 10):
        # column ids differ per board (Koeppel Subaru's Collaborator is not COLLAB) -> match by column title
        d = _gql('query { boards(ids:[%s]) { name items_page(limit:500) { items { column_values(types:[people,status,text]) { text value column { title } } } } } }'
                 % ",".join(b["id"] for b in sub[k:k + 10]))
        for b in d["boards"]:
            for it in b["items_page"]["items"]:
                cv = {(x.get("column") or {}).get("title", "").strip().lower(): x for x in it["column_values"]}
                try:
                    who = json.loads((cv.get("collaborator") or {}).get("value") or "{}").get("personsAndTeams") or []
                except ValueError:
                    who = []
                if not any(w.get("kind") == "person" and int(w.get("id") or 0) == me for w in who):
                    continue
                t = lambda c: ((cv.get(c) or {}).get("text") or "")
                if not is_done({"status": t("status"), "live": t("live url")}):
                    found.add(b["name"][len("Subitems of "):].strip())
    known = {_key(n) for d in c["dealers"] for n in [d["name"]] + d.get("aliases", []) + d.get("monday", [])}
    new = sorted(n for n in found if _key(n) not in known)
    if new:
        raw = json.loads(CONFIG.read_text(encoding="utf-8"))
        for n in new:
            raw["dealers"].append({"name": n, "domains": [], "auto_added": datetime.now().strftime("%Y-%m-%d")})
        tmp = CONFIG.with_suffix(".tmp")
        tmp.write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, CONFIG)
        c = config()
    m["discovered_at"] = time.time()
    m["added"] = new
    return c


def _is_mine(cols):
    """The owner is a person in the blog's Collaborator column (matched by title - column ids differ per board)."""
    sys.path.insert(0, str(HERE.parent))
    import settings
    me = int(settings.get("owner_id") or 0)
    for x in cols:
        if ((x.get("column") or {}).get("title") or "").strip().lower() == "collaborator":
            try:
                who = json.loads(x.get("value") or "{}").get("personsAndTeams") or []
            except ValueError:
                return False
            return any(w.get("kind") == "person" and int(w.get("id") or 0) == me for w in who)
    return False


def _monday(c, fresh=False, discover=None):
    with MLOCK:
        try:
            m = json.loads(MCACHE.read_text(encoding="utf-8"))
        except Exception:
            m = {}
        ws = c.get("monday_workspace")
        due_discover = time.time() - m.get("discovered_at", 0) >= DISCOVER_EVERY
        if not ws or (not fresh and not due_discover and m.get("ws") == ws and time.time() - m.get("at", 0) < 600):   # 10 min (was 30; user 2026-12-10: "Why the blogs are not updating?")
            return m
        try:
            try:
                c = discover_dealers(c, m, fresh if discover is None else discover)
            except Exception as e:   # discovery failing must never break the Blogs tab
                m["discover_error"] = str(e)[:160]
                m["discovered_at"] = time.time() - DISCOVER_EVERY + 1800   # retry in 30 min, not on every tab load (2026-12-28)
            boards = _gql("query { account { slug } boards(workspace_ids:[%d], limit:500) { id name } }" % int(ws))
            slug = boards["account"]["slug"]
            names = {_key(n): d["name"] for d in c["dealers"] for n in [d["name"]] + d.get("aliases", []) + d.get("monday", [])}
            mine = {b["id"]: names[_key(b["name"])] for b in boards["boards"] if _key(b["name"]) in names}
            out = {"ws": ws, "at": time.time(), "slug": slug, "boards": {}, "items": [],
                   "discovered_at": m.get("discovered_at", 0), "added": m.get("added", [])}
            ids = list(mine)
            for k in range(0, len(ids), 10):
                d = _gql('query { boards(ids:[%s]) { id items_page(limit:500) { items { name group { title } subitems { id name board { id } '
                         'column_values(ids:[%s]) { id text value } collab: column_values(types:[people]) { value column { title } } } } } } }' % (",".join(ids[k:k + 10]), ",".join(f'"{v}"' for v in COLS.values())))
                for b in d["boards"]:
                    dealer = mine[b["id"]]
                    out["boards"][dealer] = f"https://{slug}.monday.com/boards/{b['id']}"
                    for it in b["items_page"]["items"]:
                        for si in it.get("subitems") or []:
                            cv = {x["id"]: x["text"] for x in si["column_values"]}
                            row = {"dealer": dealer, "name": si["name"], "key": _key(si["name"]),
                                   "url": f"https://{slug}.monday.com/boards/{si['board']['id']}/pulses/{si['id']}",
                                   "group": ((it.get("group") or {}).get("title") or "").strip(),
                                   "parent": (it.get("name") or "").strip()}   # parent row "ON HOLD" = on hold (2026-11-26)
                            row.update({k: (cv.get(v) or "").strip() for k, v in COLS.items()})
                            row["status_at"] = _changed_at(si["column_values"])   # shift summary: published this shift
                            row["mine"] = _is_mine(si.get("collab") or [])
                            out["items"].append(row)
            MCACHE.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
            return out
        except BaseException as e:   # no token / offline: keep the last links, say why
            m["error"] = str(e)[:160]
            return m


def _find(title, dealer, items):
    k = _key(title)
    pool = [x for x in items if x["dealer"] == dealer] or items
    for x in pool:
        if x["key"] == k:
            return x
    words = set(k.split())   # titles differ a little (":" "?" dropped in folder names)
    best, score = None, 0.0
    for x in pool:
        w = set(x["key"].split())
        s = len(words & w) / max(len(words | w), 1)
        if s > score:
            best, score = x, s
    return best if score >= 0.75 else None


def cms_of(d):
    """The dealer's CMS (Dealer Inspire, DDC, Apollo...): "cms" in blog_dealers.json, else the monday Dealer Login and
    Setup list (../cms_directory.json) matched on the name or an alias. Blogs tab groups the dealers by it (2026-11-25)."""
    if d.get("cms"):
        return d["cms"]
    try:
        cms = json.loads((HERE.parent / "cms_directory.json").read_text(encoding="utf-8")).get("cms") or {}
    except (OSError, ValueError):
        return ""
    norm = lambda s: frozenset(_key(s.replace("Mercedes-Benz", "Mercedes Benz")).split()) - {"of", "the"}
    have = {norm(k): v for k, v in cms.items() if v}
    for n in [d["name"]] + list(d.get("aliases") or []):
        if norm(n) in have:
            return have[norm(n)]
    return ""


# user, 2026-11-26: "if there is a blog for the CMS of dealer on and Motive put them still on the tracker but indicate that it
# is not compatible for automation or building the blog post" -> listed as usual, no Build it / Start for these CMSs
NO_AUTO = ("dealeron", "motive")


def auto_ok(cms):
    return not any(k in (cms or "").lower().replace(" ", "") for k in NO_AUTO)


def _doc_id(u):
    m = re.search(r"/d/([A-Za-z0-9_-]{20,})", u or "")
    return m.group(1) if m else (u or "").strip()


def _same(a, b):
    """Two monday items that are one blog (user, 2026-12-24, Audi Stuart): the content team copied the "2026 Content" group
    into "2027 Content", so the same blog (same title, same Google Doc) is on monday twice."""
    if a["key"] != b["key"]:
        return False
    da, db = _doc_id(a.get("doc")), _doc_id(b.get("doc"))
    return not da or not db or da == db


def _pulse(x):
    m = re.search(r"/pulses/(\d+)", x.get("url") or "")
    return int(m.group(1)) if m else 0


def _dedupe(items):
    """One row per blog: copies collapse into the newest monday item (highest id); x["copies"] = the other links."""
    out = []
    for x in sorted(items, key=_pulse, reverse=True):
        twin = next((y for y in out if y["dealer"] == x["dealer"] and _same(x, y)), None)
        if twin:
            twin.setdefault("copies", []).append(x["url"])
        else:
            out.append(dict(x))
    return out


def on_hold(x):
    """user, 2026-11-26: "Dont put the blogs in your turn if they are on hold" - On Hold is never your turn."""
    # 2026-11-26 (user screenshot, BMW i4): a blog under a monday parent row named "ON HOLD" (or in an On Hold group)
    # is on hold too, even when its own status still says For SEO Review / For Web Posting
    return any("hold" in str(x.get(k) or "").lower() for k in ("status", "parent", "group"))


def blogs_by_dealer(fresh=False, discover=None):
    c = config()
    root = Path(c["folder"])
    dealers = c["dealers"]
    out = [{"name": d["name"], "cms": cms_of(d), "blogs": []} for d in dealers]
    for d in out:
        d["auto"] = auto_ok(d["cms"])
    other = []
    if root.is_dir():
        for p in sorted(root.iterdir(), key=lambda p: p.name.lower()):
            if not p.is_dir() or p.name.startswith((".", "_")):
                continue
            b = _blog(p)
            i = _match(b, dealers)
            site = b["hosts"][0] if b["hosts"] else ""
            row = {k: b[k] for k in ("name", "title", "has_cms", "has_preview", "images", "changed")} | {"site": site}
            (out[i]["blogs"] if i is not None else other).append(row)
    for d in out:
        d["blogs"].sort(key=lambda r: r["changed"], reverse=True)
    other.sort(key=lambda r: r["changed"], reverse=True)
    m = _monday(c, fresh, discover)
    if m.get("added"):   # discovery added dealers to blog_dealers.json: list them too
        c = config()
        dealers = c["dealers"]
        have = {d["name"] for d in out}
        out += [{"name": d["name"], "cms": cms_of(d), "blogs": [], "auto": auto_ok(cms_of(d))} for d in dealers if d["name"] not in have]
    turn = c.get("your_turn") or YOUR_TURN
    auto_added = {d["name"]: True for d in c["dealers"] if d.get("auto_added")}
    pick = lambda x: {k: x.get(k, "") for k in ("name", "url", "status", "date", "live", "doc", "writer", "group", "parent", "copies")}
    yours = 0
    for d in out:
        d["monday"] = (m.get("boards") or {}).get(d["name"], "")
        mine = _dedupe([x for x in m.get("items") or [] if x["dealer"] == d["name"]])
        if auto_added.get(d["name"]):   # user, 2026-11-26: on auto-added dealers show only the blogs that list you as Collaborator
            mine = [x for x in mine if x.get("mine")]
        used = set()
        for b in d["blogs"]:   # built blogs (a folder in the Blogs folder) + their monday item
            x = _find(b["title"], d["name"], mine)
            if x:
                used.add(x["url"])
                b["copies"] = x.get("copies") or []
                b.update(monday=x["url"], status=x["status"], pub=x["date"], live=x.get("live", ""), doc=x.get("doc", ""), group=x.get("group", ""), parent=x.get("parent", ""))
            else:
                b["nomatch"] = bool(m.get("items"))
            b["done"] = is_done(b)
            b["hold"] = on_hold(b)
            b["turn"] = b.get("status") in turn and not b["done"] and not b["hold"]
        rest = [pick(x) for x in mine if x["url"] not in used]   # on monday, no folder yet
        for x in rest:
            x["done"] = is_done(x)
            x["hold"] = on_hold(x)
            x["turn"] = x["status"] in turn and not x["done"] and not x["hold"]
        d["upcoming"] = sorted([x for x in rest if not x["done"]], key=lambda x: (not x["turn"], x["date"] or "9999"))
        d["published"] = sorted([x for x in rest if x["done"]], key=lambda x: x["date"], reverse=True)
        d["total"] = len(d["blogs"]) + len(rest)
        yours += sum(1 for x in d["blogs"] + d["upcoming"] if x.get("turn"))
    return {"folder": str(root), "found": root.is_dir(), "dealers": out, "other": other, "your_turn": yours,
            "turn_labels": turn, "monday_error": m.get("error", "")}


# ---- Blog check (2026-11-17): the blog rules (memory: blog-deliverable-format, blog-keep-doc-bold) on cms.html ----
def check_blog(name):
    import ssl
    import urllib.request
    from concurrent.futures import ThreadPoolExecutor
    # Python 3.13+ strict X.509 check rejects some hosts' chains; keep verification, drop that one check (2026-12-01)
    ssl_ctx = ssl.create_default_context()
    ssl_ctx.verify_flags &= ~getattr(ssl, "VERIFY_X509_STRICT", 0)
    f = blog_path(name)
    if not f:
        return {"error": "not found in the blogs folder"}
    out = []
    cms, prev = f / "cms.html", f / "preview.html"
    out.append("OK  preview.html" if prev.is_file() else "FIX no preview.html")
    if not cms.is_file():
        return {"ok": True, "lines": out + ["FIX no cms.html"]}
    t = cms.read_text(encoding="utf-8", errors="ignore")
    add = lambda bad, fix, ok: out.append(fix if bad else ok)
    add(re.search(r"<h1[\s>]", t, re.I), "FIX cms.html has an H1 - leave the title out (the CMS title field holds it)", "OK  no H1 (title goes in the CMS title field)")
    add(re.search(r"\n[ \t]*\n", t), "FIX blank lines in cms.html - WordPress turns them into empty paragraphs", "OK  no blank lines")
    left = re.findall(r"\[(?:IMAGE|LINK|URL|TODO|INSERT)[^\]]*\]|\bTODO\b|\bXXX\b|\{\{[^}]*\}\}|lorem ipsum", t, re.I)
    add(left, f"FIX leftover placeholders: {', '.join(sorted(set(left))[:5])}", "OK  no placeholders")
    notes = re.findall(r">\s*(Note:|Image Alt Text:)", t, re.I)
    add(notes, f"FIX writer instruction lines left in ({', '.join(sorted(set(notes)))})", "OK  no writer notes")
    imgs = re.findall(r"<img[^>]+src=[\"']([^\"']+)", t, re.I)
    local = [u for u in imgs if not u.lower().startswith("http")]
    add(local, f"FIX images with local paths (upload them and use the hosted URL): {', '.join(u.split('/')[-1] for u in local[:5])}", f"OK  {len(imgs)} images use hosted URLs")
    noalt = re.findall(r"<img(?![^>]*\balt=[\"'][^\"']+)[^>]*>", t, re.I)
    add(noalt, f"FIX {len(noalt)} image(s) without alt text", "OK  every image has alt text")
    web = [u for u in imgs if u.startswith("http")]
    # online picture check (user, 2026-12-11: "make sure that it checks online"): each image is downloaded from the CMS and
    # compared with the blog's own image - Apollo answers a wrong link with a "Photo Not Available" picture
    try:
        sys.path.insert(0, str(HERE.parent))
        import ddc_links
        ck = ddc_links.check(f)
        bad = [(b["url"], b["why"]) for b in ck["broken"]]
        add(bad, f"FIX {len(bad)} image(s) wrong online: " + "; ".join(f"{ddc_links.fname(u)} ({w.split(' (')[0]})" for u, w in bad[:4])
            + " - use Image links", f"OK  all {ck['total']} hosted images load and show the right picture (checked online)")
    except Exception as e:
        out.append(f"CHECK image check failed ({type(e).__name__}) - open the images in the browser")
    # Apollo takes images of 2 MB or less (user, 2026-12-11)
    jd = f / "images" / "jpg"
    if jd.is_dir():
        big = [p for p in jd.iterdir() if p.is_file() and p.stat().st_size > 2_000_000]
        add(big, f"FIX {len(big)} JPG(s) over 2 MB - Apollo refuses them: " + ", ".join(f"{p.name} ({p.stat().st_size / 1e6:.1f} MB)" for p in big[:4]),
            "OK  every JPG is 2 MB or less (Apollo limit)")
    links = re.findall(r"<a[^>]+href=[\"']([^\"']*)", t, re.I)
    badl = [h for h in links if not h or h == "#" or not re.match(r"(https?:|mailto:|tel:|/)", h)]
    add(badl, f"FIX {len(badl)} empty or broken link(s): {', '.join(h or '(empty)' for h in badl[:4])}", f"OK  {len(links)} links look right")
    strong = len(re.findall(r"<(strong|b)[\s>]", t, re.I))
    add(not strong, "CHECK no bold text - every bold run in the Google Doc must be bold (read the .docx, not plain text)", f"OK  {strong} bold runs (compare with the doc)")
    for lab in ("Also Read:", "Read Next:"):
        if lab.lower() in t.lower() and not re.search(r"<(strong|b)[^>]*>\s*" + re.escape(lab), t, re.I):
            out.append(f"FIX '{lab}' label is not bold")
    if "mercedesbenzfwb.com" in t and re.search(r"<strong>", t):
        out.append("FIX Mercedes-Benz of Fort Walton Beach: use the inline-styled <strong> (plain <strong> does not show bold there)")
    fixes = sum(1 for l in out if l.startswith("FIX"))
    out.append(f"RESULT {fixes} FIX line(s)" if fixes else "RESULT no FIX lines - ready to post")
    return {"ok": True, "lines": out}


def blog_path(name, file=None):
    """Folder (or a file in it) of one blog, only inside the blogs folder."""
    root = Path(config()["folder"]).resolve()
    p = (root / str(name or "")).resolve()
    if p.parent != root or not p.is_dir():
        return None
    if file:
        p = p / file
        return p if p.is_file() else None
    return p


def open_blog(name, what):
    import features   # 2026-11-26 fix: Folder / Preview crashed (features was only imported for VS Code)
    if what == "vscode":   # user, 2026-11-17: "a button where it will go to the VS code project when it is built"
        import subprocess
        p = blog_path(name)
        if not p:
            return {"error": "not found in the blogs folder"}
        subprocess.Popen([features.vscode(), str(p)], creationflags=features.NOWIN,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "msg": f"Opening {p.name} in VS Code"}
    p = blog_path(name, {"preview": "preview.html", "cms": "cms.html"}.get(what)) if what != "folder" else blog_path(name)
    if not p:
        return {"error": "not found in the blogs folder"}
    features.plat.open_path(p)
    return {"ok": True}


def blog_html(name):
    p = blog_path(name, "cms.html")
    return {"text": p.read_text(encoding="utf-8", errors="ignore")} if p else {"error": "no cms.html in this blog folder"}


# ---- Pop-up when a blog becomes your turn (user, 2026-11-17: picks 1, 3, 4 + 2) ----
SEEN = HERE / "blog_seen.json"
WATCH_MIN = 10   # minutes between monday reads for the blog pop-up (only inside the shift window)


def turn_items(r):
    out = []
    for k, d in enumerate(r["dealers"], 1):
        for b in d["blogs"]:
            if b.get("turn") and b.get("monday"):
                out.append({"url": b["monday"], "name": b["title"], "dealer": d["name"], "no": k, "built": True})
        for x in d["upcoming"]:
            if x.get("turn"):
                out.append({"url": x["url"], "name": x["name"], "dealer": d["name"], "no": k, "built": False})
    return out


def watch_loop(features, settings):
    """Background thread (server.py): pop-up for each blog that newly reached a your-turn status."""
    last = 0.0
    while True:
        time.sleep(30)
        try:
            cfg = settings.load()
            if not settings.token() or not cfg.get("watch_enabled") or not features.in_window(cfg):
                continue
            if time.time() - last < WATCH_MIN * 60:
                continue
            last = time.time()
            r = blogs_by_dealer(fresh=True, discover=False)   # fresh board reads; discovery keeps its 6-hour rule (2026-12-28)
            if r.get("monday_error"):
                continue
            now = turn_items(r)
            try:
                seen = json.loads(SEEN.read_text(encoding="utf-8"))
            except Exception:
                seen = None
            SEEN.write_text(json.dumps({"urls": [x["url"] for x in now], "at": time.strftime("%Y-%m-%d %H:%M:%S")}), encoding="utf-8")
            if seen is None:
                continue   # first run: remember what is already your turn, no pop-up storm
            new = [x for x in now if x["url"] not in set(seen.get("urls", []))]
            if len(new) == 1:
                x = new[0]
                features.toast(f"Blog ready: {x['dealer']}", "Built - ready to post" if x["built"] else "Click Build it", f"blogs={x['no']}")
            elif new:
                features.toast(f"{len(new)} blogs ready", ", ".join(sorted({x['dealer'] for x in new})), "blogs")
        except Exception:
            pass


# ---- "Build it" (Claude builds the blog from its Google Doc) ----
def folder_name(title):
    return re.sub(r"\s+", " ", re.sub(r'[<>:"/\|?*]', "", title)).strip().rstrip(".")


def build_prompt(url):
    try:
        m = json.loads(MCACHE.read_text(encoding="utf-8"))
    except Exception:
        return None, None
    x = next((i for i in m.get("items", []) if i["url"] == url), None)
    if not x:
        return None, None
    c = config()
    d = next((d for d in c["dealers"] if d["name"] == x["dealer"]), None)
    if d and not auto_ok(cms_of(d)):
        return f"{x['dealer']} - {x['name']}", ""   # DealerOn / MotiveHQ: not built by Claude
    folder = Path(c["folder"]) / folder_name(x["name"])
    home = Path.home()
    same = [p.name for p in Path(c["folder"]).iterdir() if p.is_dir()] if Path(c["folder"]).is_dir() else []
    name = f"{x['dealer']} - {x['name']}"
    label = re.sub(r"[^\w .,&()+#-]", "", name).strip()   # shell-safe in any shell: an apostrophe broke '{name}' (2026-12-28)
    return name, (
        f"blog  (sent from the Web Dev Tracker 'Build it' button). Build ONE dealer blog post: '{x['name']}' for {x['dealer']} "
        f"(monday item {url}, status {x['status']}, publication date {x.get('date') or '-'}). Source Google Doc: {x.get('doc') or 'MISSING - stop and report it'}.\n"
        f"Folder: {folder} (create it). Deliver exactly as the user's blog rules say:\n"
        "- preview.html (full page, local image paths) and cms.html (body only, hosted image URLs, no blank lines, no H1 - "
        "the CMS title field holds the title). No other HTML files.\n"
        "- Every bold run in the doc must be bold: download the .docx (Google Drive download_file_content) and read the bold "
        "runs from word/document.xml - the plain-text reader drops bold. Include 'Also Read:' / 'Read Next:' labels. Skip the "
        "writer instruction lines ('Note:', 'Image Alt Text:'), but use the Image Alt Text lines as the images' alt text.\n"
        "- Images: take them from the .docx (word/media) or from images/original if the user put them there; save originals in "
        "images/original and upload-ready WebP (max 1920x1080) in images/webp.\n"
        "- Apollo dealers (service.secureoffersites.com links): Apollo takes JPG ONLY, never WebP - make a JPG copy of every image "
        "in images/jpg (same name, .jpg), each 2 MB or less (Apollo refuses bigger files; lower the JPG quality, then the size, until it fits), and point cms.html at images/jpg/<name>.jpg. NEVER use the file-name link "
        "fileNameOrId=<name>.jpg - Apollo shows a 'Photo Not Available' placeholder for it. After the user uploads the JPGs, the "
        "tracker's Image links fills the Image ID links (fileNameOrId=<ID>).\n"
        f"- Hosted image URLs: copy the upload URL pattern from another built blog of {x['dealer']} in {c['folder']} (its cms.html), "
        f"or from the *media-url.md memory files under {home / '.claude' / 'projects'} (folders named d--WORK-FOLDER-Blogs-*). "
        "Use this month's upload path and the WebP file names.\n"
        f"- Follow the CMS format rules in {home / '.claude' / 'memory' / 'topics' / 'wordpress-deployment-format.md'} and "
        f"{home / '.claude' / 'projects' / 'd--WORK-FOLDER' / 'memory' / 'projects' / 'Blog Template'} (cms-formats.md) and "
        "any dealer quirk in the memory files (e.g. Mercedes-Benz of Fort Walton Beach needs the inline-styled <strong>).\n"
        f"Then run the blog check: python -I \"{HERE / 'blogs.py'}\" check \"{folder.name}\" - fix every FIX line and run it "
        "again until there are none. monday is READ-ONLY. No questions to the user - decide by these rules and say what you "
        f"decided in the report. Report progress with: python progress.py \"{label}\" \"<step>\" \"<n>/5\" (steps: Reading the doc, "
        "Images, Building HTML, Blog check, Done). Finish with a short plain report: folder, image count, check result, anything "
        f"the user must do (upload the images in images/webp before pasting cms.html). Existing blog folders: {', '.join(same[:40])}.")


if __name__ == "__main__":   # python blogs.py check "<blog folder name>"
    if len(sys.argv) >= 3 and sys.argv[1] == "check":
        r = check_blog(sys.argv[2])
        print("\n".join(r.get("lines") or [r.get("error", "?")]))
