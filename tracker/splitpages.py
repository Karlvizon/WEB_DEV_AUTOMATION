"""One monday update that asks for several pages = one tracker row per page, shown together (user, 2026-12-22:
"separate them in the tracker but make it show like they are in 1 monday update"; first case: Mercedes-Benz of South Orlando
2027 GLE = GLE SUV + GLE Coupe).

A page counts as split when the building instructions list 2+ page URLs under "Structure of the URL of the landing page".
The first page keeps the monday subitem id; page n gets <subitem id>*100+n (still a safe number in the browser).
Found splits are kept in split_pages.json, so the rows stay split when the update is edited later. monday is never touched.
"""
import json
import os
import re
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(HERE, "split_pages.json")
HEAD = re.compile(r"structure of the url", re.I)
END = re.compile(r"^\W*(button links?|view inventory|figma|please put|meta (title|description)|get a quote|thank you|cc:)", re.I)
URL = re.compile(r"(?:https?://|www\.)[^\s<>\")]+", re.I)


def _read(p, default):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _n(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def pages_in(text):
    """[(page name, url), ...] when the instructions name 2+ landing page URLs, else []."""
    lines = [re.sub(r"[\u200b\ufeff\xa0]", " ", l).strip() for l in str(text or "").splitlines()]
    at = next((k for k, l in enumerate(lines) if HEAD.search(l)), None)
    if at is None:
        return []
    out, label = [], ""
    for k, l in enumerate(lines[at:]):
        if k and END.search(l):
            break
        m = URL.search(l)
        name = (l[:m.start()] if m else l).strip(" :-\u2013*")
        if name and not HEAD.search(name):
            label = name
        if not m:
            continue
        url = m.group(0).rstrip(".,;")
        if "?" in url or not re.search(r"\.\w+/[^/]", url):      # an inventory link or a bare domain is not a page URL
            continue
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        out.append((label if 0 < len(label) <= 80 else slug.replace("-", " ").title(), url))
        label = ""
    if len({_n(a) for a, _ in out}) != len(out) or len({u.lower().rstrip("/") for _, u in out}) != len(out):
        return []
    return out if len(out) > 1 else []


def _texts(o):
    if isinstance(o, dict):
        if isinstance(o.get("text_body"), str):
            yield str(o.get("created_at") or ""), o["text_body"]
        for v in o.values():
            yield from _texts(v)
    elif isinstance(o, list):
        for v in o:
            yield from _texts(v)


def detect(entry):
    for _, t in sorted(_texts(entry or {}), key=lambda x: x[0], reverse=True):
        if HEAD.search(t):                     # the newest instructions decide
            return pages_in(t)
    return []


def store():
    return _read(STORE, {})


def _part_folder(parent, name):
    """The page's own project inside the shared folder ("GLE SUV" for "2027 Mercedes-Benz GLE SUV")."""
    if not parent or not Path(parent).is_dir():
        return None
    subs = [s for s in Path(parent).iterdir() if s.is_dir() and (s / "preview.html").is_file() and _n(name).endswith(_n(s.name))]
    return str(max(subs, key=lambda s: len(s.name))) if subs else None


def expand(items, raw, prev):
    """Split the rows; returns (items, [ids split for the first time]). prev (kept values) gets a copy for each new page."""
    st, new, out, dirty = store(), [], [], False
    for i in items:
        sid = str(i["subitem_id"])
        rec = st.get(sid)
        if not rec and i.get("type", "MLP") == "MLP":
            pages = detect(raw.get(sid))
            if pages:
                rec = {"dealer": i["dealer"], "mlp": i["mlp"], "parts": [
                    {"id": int(sid) if k == 0 else int(sid) * 100 + k + 1, "mlp": n, "url": u} for k, (n, u) in enumerate(pages)]}
                st[sid], dirty = rec, True
        if not rec:
            out.append(i)
            continue
        ids = [p["id"] for p in rec["parts"]]
        old = prev.get(int(sid))
        if old and old.get("mlp") and old["mlp"] == rec["mlp"] and all(x not in prev for x in ids[1:]):   # was one row until now
            folder = old.get("folder")
            mine = {p["id"]: _part_folder(folder, p["mlp"]) for p in rec["parts"]}
            for p in rec["parts"]:
                q = dict(old, mlp=p["mlp"])
                if any(mine.values()):
                    q["folder"] = mine[p["id"]]
                    if not mine[p["id"]]:
                        q = {"mlp": p["mlp"], "dealer": i["dealer"], "status": old.get("status"), "due": old.get("due"),
                             "monday_read": old.get("monday_read"), "claude": "Not started", "first_seen": old.get("first_seen")}
                elif old.get("claude") == "Claude is done" and p["id"] != ids[0]:   # built as one page: that build is the first page's
                    q = {"mlp": p["mlp"], "dealer": i["dealer"], "status": old.get("status"), "due": old.get("due"),
                         "monday_read": old.get("monday_read"), "claude": "Not started", "first_seen": old.get("first_seen")}
                prev[p["id"]] = q
                new.append(p["id"])
        for k, p in enumerate(rec["parts"]):
            out.append(dict(i, subitem_id=p["id"], mlp=p["mlp"], live_url=p["url"] if i.get("live_url") else i.get("live_url"),
                            split={"sid": int(sid), "name": rec["mlp"], "n": k + 1, "of": len(ids), "ids": ids, "url": p["url"]}))
    if dirty and os.path.exists(STORE) and _read(STORE, None) is None:   # broken file: report, never overwrite it (2026-12-28)
        print(f"! {STORE} could not be read - new split pages are not saved; fix or restore the file", file=sys.stderr)
        dirty = False
    if dirty:
        tmp = f"{STORE}.{os.getpid()}.tmp"   # pid: two overlapping runs never share the temp file (2026-12-28)
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(st, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, STORE)
    return out, new


def expand_approved(rows):
    st, out = store(), []
    for a in rows or []:
        rec = st.get(str(a.get("subitem_id")))
        out += [dict(a, subitem_id=p["id"], mlp=p["mlp"], live_url=p["url"] if a.get("live_url") else a.get("live_url"))
                for p in rec["parts"]] if rec else [a]
    return out


def alias(raw):
    """updates_raw.json is by monday subitem: every page of a split reads the same updates."""
    for sid, rec in store().items():
        if sid in raw:
            for p in rec["parts"][1:]:
                raw[str(p["id"])] = raw[sid]
    return raw


def names(i):
    """Names this row had in the history: its own and the shared one from before the split."""
    return {i["mlp"], i["split"]["name"]} if i.get("split") else {i["mlp"]}


def prompt_rule(it):
    s = (it or {}).get("split")
    if not s:
        return ""
    others = [p["mlp"] for p in (store().get(str(s["sid"])) or {}).get("parts", []) if p["id"] != it["subitem_id"]]
    return (f" ONE MONDAY UPDATE, {s['of']} PAGES (monday subitem {s['sid']} '{s['name']}'): this tracker row is only "
            f"{it['mlp']}, page URL {s['url']}. The other page(s) - {', '.join(others)} - have their own tracker rows and "
            f"runs: do not build or change them. Read monday, the brief and the QA comments under {s['sid']}, but use "
            f"{it['subitem_id']} as the id for every tracker command (--set, --note, --folder, seo_fix --sid). Take the Figma frame, View Inventory link, meta "
            f"title/description and QA points that belong to {it['mlp']}; a point that names no page counts for this page too. "
            f"The page has its own project folder; images it shares with the other page(s) keep the same file names, and tabs or buttons to "
            f"the other page(s) use their page URLs. The update on monday is posted once for all pages.")


def shared_images(rows):
    """How many images the pages of one update have in common (same name and size) - they are uploaded once."""
    groups = {}
    for r in rows:
        if r.get("split"):
            groups.setdefault(r["split"]["sid"], []).append(r)
    for g in groups.values():
        sets = []
        for r in g:
            d = Path(r["folder"]) / "assets" / "webp" if r.get("folder") else None
            sets.append({(f.name, f.stat().st_size) for f in d.glob("*.webp")} if d and d.is_dir() else set())
        n = len(set.intersection(*sets)) if len(sets) > 1 else 0
        for r in g:
            r["split"] = dict(r["split"], shared=n)
