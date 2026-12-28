"""CMS link check (user, 2026-12-10: "ron carter cms link is not working. can you try them first before putting the link
on the tracker").

Every CMS link the tracker shows (dealer line "CMS" from monday, and the Link of each backend login) is checked before it
is shown:
  1. cleaned without visiting it: a one-time sign-in link someone copied from the browser (Auth0 / OAuth "state=...",
     "nonce=...") expires after one use - the site's own admin address is taken from its redirect_uri instead
  2. a plain request (no browser, no tricks): ok / broken (400, 404, 410, 5xx, no such site) / blocked (401, 403, 429 -
     the site refuses automated checks, so the link cannot be judged and is shown as "not checked")
  3. a broken WordPress admin link is tried at the other Dealer Inspire address (/wp-admin <-> /wp/wp-admin)
Results (links only - no usernames or passwords) are saved in the app folder: cms_link_check.json.

    python -I linkcheck.py "<url>" ...      check links and print the result
"""
import json
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import plat  # noqa: E402

STORE = Path(plat.app_dir()) / "cms_link_check.json"
EVERY_HOURS = 24
UA = "MLP-Tracker-LinkCheck/1.0"


def clean(url):
    """(stable link, note) - a one-time sign-in link becomes the site's admin address."""
    u = str(url or "").strip()
    if not u.startswith("http"):
        return u, ""
    p = urllib.parse.urlparse(u)
    q = urllib.parse.parse_qs(p.query)
    one_time = ("state" in q and ("nonce" in q or "auth0" in p.netloc or "/authorize" in p.path or "/login" in p.path))
    if one_time:
        ru = (q.get("redirect_uri") or [""])[0]
        if ru.startswith("http"):
            r = urllib.parse.urlparse(ru)
            base = f"{r.scheme}://{r.netloc}"
            admin = base + ("/wp/wp-admin/" if r.path.startswith("/wp/") else "/wp-admin/")
            return admin, "monday has a one-time sign-in link (it expires after one use) - using the site's admin address"
        return u, "one-time sign-in link - it may have expired"
    return u, ""


def alt(url):
    m = re.match(r"^(https?://[^/]+)(/wp)?/wp-admin/?$", url or "", re.I)
    return (m.group(1) + ("/wp-admin/" if m.group(2) else "/wp/wp-admin/")) if m else ""


def online():
    """True when well-known sites resolve - tells "the site is gone" apart from "this PC has no internet"."""
    for host in ("www.google.com", "www.cloudflare.com", "www.microsoft.com"):
        try:
            socket.getaddrinfo(host, 443)
            return True
        except OSError:
            continue
    return False


def probe(url, retry=True):
    """'ok' | 'broken' | 'blocked', detail"""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return "ok", str(r.status)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 405, 429, 503):
            return "blocked", str(e.code)
        return "broken", str(e.code)
    except urllib.error.URLError as e:
        reason = str(getattr(e, "reason", e))
        if "getaddrinfo" in reason or "Name or service" in reason or "nodename" in reason:
            # a name that does not resolve is only "no such site" when the internet itself is up (2026-12-21: every
            # link was marked "no such site" during an internet outage) - and it must fail twice
            if not online():
                return "offline", "no internet"
            if not retry:   # 2026-12-28: tried once again already - stop (it used to call itself without end)
                return "blocked", reason[:60]
            time.sleep(2)
            try:
                socket.getaddrinfo(urllib.parse.urlparse(url).hostname, 443)
                return probe(url, retry=False)
            except OSError:
                return ("broken", "no such site") if online() else ("offline", "no internet")
        return "blocked", reason[:60]
    except Exception as e:
        return "blocked", type(e).__name__


def check(url):
    """{link (what to open), source (as on monday), status, detail, note}"""
    link, note = clean(url)
    if not link.startswith("http"):
        return {"source": url, "link": link, "status": "none", "detail": "", "note": note}
    st, det = probe(link)
    out = {"source": url, "link": link, "status": st, "detail": det, "note": note, "at": time.strftime("%Y-%m-%d %H:%M")}
    if st == "broken" and alt(link):
        a = alt(link)
        st2, det2 = probe(a)
        if st2 == "ok":
            out.update(link=a, status="ok", detail=det2, note=(note + " - " if note else "") + f"{link} gave {det}, the other WordPress address works")
        else:
            out["alt"] = a
            out["alt_status"] = st2
    return out


def load():
    try:
        return json.loads(STORE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"links": {}, "at": 0}


def run(urls):
    """Check every url (deduplicated) and save. Returns the saved data."""
    urls = [u for u in dict.fromkeys(str(x).strip() for x in urls) if u]
    if not online():   # no internet: keep the last results, try again at the next 10-minute round
        return load()
    with ThreadPoolExecutor(max_workers=6) as ex:
        res = list(ex.map(check, urls))
    prev = load().get("links") or {}
    links, lost = {}, False
    for r in res:
        if r["status"] == "offline":   # the internet dropped mid-check: keep what was known before
            lost = True
            r = prev.get(r["source"]) or dict(r, status="none", detail="")
        links[r["source"]] = r
    data = {"at": 0 if lost else time.time(), "links": links}
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return data


def due():
    return time.time() - load().get("at", 0) > EVERY_HOURS * 3600


if __name__ == "__main__":
    for u in sys.argv[1:]:
        print(json.dumps(check(u)))
