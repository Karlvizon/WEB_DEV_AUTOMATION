"""CMS logins backup (user, 2026-12-10: "if ever monday is down we can still access the credentials").

A copy of monday's "Dealer Login and Setup" Backend Logins (only those subitems - not Compliance Login; link, username,
password, status, contacts, notes), kept on this PC so the tracker can show them when monday is down. monday stays the source:
the copy is replaced from monday (read-only) at most twice a day on refresh, or with "Update now" in Settings.

Safe storage, never plain text:
  - Windows: encrypted with DPAPI (CryptProtectData) for the signed-in Windows user. Only that user on this PC can open it;
    the file is useless when copied to another PC or account.
  - Mac: kept in the login Keychain (item "MLP Tracker CMS logins").
  - Other systems: no backup (refused rather than written in plain text).
The file lives in the app folder (%APPDATA%\\MLP Tracker), outside the tracker folder, so no zip, team package, GitHub push
or transfer copy can include it. Names-only index (no usernames/passwords) is in cms_logins_index.json for the search list.
Passwords are never logged, printed or put in a Claude prompt.

    python -I creds.py status        names-only summary
"""
import base64
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import plat  # noqa: E402

BOARD = 18392876953
STORE = plat.app_dir() / "cms_logins.dat"
INDEX = plat.app_dir() / "cms_logins_index.json"
ENTROPY = b"MLP Tracker CMS logins v1"
KEYCHAIN = "MLP Tracker CMS logins"
EVERY_HOURS = 12
ONLY = "backend"   # user, 2026-12-10: "just put the back end logins" - Compliance and other logins are not kept


# ------------------------------------------------------------------ encryption
def supported():
    return plat.IS_WIN or plat.IS_MAC


if plat.IS_WIN:
    import ctypes
    from ctypes import wintypes

    class _Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def _blob(data):
        buf = ctypes.create_string_buffer(data, len(data))
        return _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf

    def _dpapi(fn, data):
        crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
        src, _keep = _blob(data)
        ent, _keep2 = _blob(ENTROPY)
        out = _Blob()
        args = (ctypes.byref(src), "MLP Tracker CMS logins", ctypes.byref(ent), None, None, 0x1, ctypes.byref(out)) if fn == "protect" \
            else (ctypes.byref(src), None, ctypes.byref(ent), None, None, 0x1, ctypes.byref(out))
        ok = (crypt32.CryptProtectData if fn == "protect" else crypt32.CryptUnprotectData)(*args)
        if not ok:
            raise OSError(f"Windows could not {'encrypt' if fn == 'protect' else 'open'} the logins backup (DPAPI error {kernel32.GetLastError()})")
        try:
            return ctypes.string_at(out.pbData, out.cbData)
        finally:
            kernel32.LocalFree(out.pbData)


def _save_secret(data):
    if plat.IS_WIN:
        STORE.parent.mkdir(parents=True, exist_ok=True)
        tmp = STORE.with_suffix(".tmp")
        tmp.write_bytes(_dpapi("protect", data))
        os.replace(tmp, STORE)
    elif plat.IS_MAC:
        r = subprocess.run(["security", "add-generic-password", "-U", "-a", "mlp-tracker", "-s", KEYCHAIN,
                            "-w", base64.b64encode(data).decode()], capture_output=True, text=True)
        if r.returncode:
            raise OSError("The Mac Keychain refused the logins backup")
    else:
        raise OSError("No safe store on this system - the logins backup is off")


def _load_secret():
    if plat.IS_WIN:
        return _dpapi("unprotect", STORE.read_bytes()) if STORE.is_file() else None
    if plat.IS_MAC:
        r = subprocess.run(["security", "find-generic-password", "-a", "mlp-tracker", "-s", KEYCHAIN, "-w"],
                           capture_output=True, text=True)
        return base64.b64decode(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
    return None


def load():
    raw = _load_secret()
    return json.loads(raw.decode("utf-8")) if raw else None


def index():
    try:
        return json.loads(INDEX.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# ------------------------------------------------------------------ monday (read-only)
Q = """query($cursor:String) { boards(ids:[%d]) { items_page(limit:200, cursor:$cursor) { cursor items { id name
  subitems { id name column_values { id text value column { title } } } } } } }"""
Q_NEXT = """query($cursor:String!) { next_items_page(limit:200, cursor:$cursor) { cursor items { id name
  subitems { id name column_values { id text value column { title } } } } } }"""


def _login(sub):
    cols = {}
    for cv in sub.get("column_values") or []:
        title = ((cv.get("column") or {}).get("title") or cv.get("id") or "").strip().lower()
        text = (cv.get("text") or "").strip()
        if title == "link":
            try:
                url = (json.loads(cv.get("value") or "null") or {}).get("url") or ""
            except ValueError:
                url = ""
            text = url.strip() or text
        cols[title] = text
    rec = {"name": sub.get("name") or "Login", "status": cols.get("login status", ""), "link": cols.get("link", ""),
           "username": cols.get("username", ""), "password": cols.get("password", ""), "notes": cols.get("notes", ""),
           "contacts": [cols[k] for k in ("contact 1", "contact 2", "contact 3") if cols.get(k) and cols[k].lower() not in ("none", "n/a", "-")]}
    return rec if rec["link"] or rec["username"] or rec["password"] else None


def sync(gql):
    """Replace the backup from monday. Keeps the old copy unless monday answered with logins."""
    if not supported():
        return {"error": "No safe store on this system - the logins backup is off"}
    d = gql(Q % BOARD, {"cursor": None})["boards"][0]["items_page"]
    items = list(d["items"])
    while d.get("cursor"):
        d = gql(Q_NEXT, {"cursor": d["cursor"]})["next_items_page"]
        items += d["items"]
    dealers = []
    for it in items:
        logins = [x for x in (_login(s) for s in it.get("subitems") or [] if ONLY in (s.get("name") or "").lower() and "do not use" not in (s.get("name") or "").lower()) if x]
        if logins:
            dealers.append({"item": str(it["id"]), "dealer": it["name"].strip(), "logins": logins})
    n = sum(len(x["logins"]) for x in dealers)
    if not n:
        return {"error": "monday sent no logins - the old backup is kept"}
    at = datetime.now().strftime("%Y-%m-%d %H:%M")
    _save_secret(json.dumps({"synced_at": at, "board": BOARD, "dealers": dealers}, ensure_ascii=False).encode("utf-8"))
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(json.dumps({"synced_at": at, "logins": n, "dealers": [
        {"item": x["item"], "dealer": x["dealer"], "names": [l["name"] for l in x["logins"]]} for x in dealers]},
        ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": True, "dealers": len(dealers), "logins": n, "synced_at": at}


def due():
    at = index().get("synced_at")
    try:
        return not at or datetime.now() - datetime.strptime(at, "%Y-%m-%d %H:%M") > timedelta(hours=EVERY_HOURS)
    except ValueError:
        return True


def maybe_sync(gql):
    """Called by each refresh: at most every EVERY_HOURS. Returns a one-line note (counts only) or ''."""
    if not supported() or not due():
        return ""
    r = sync(gql)
    return f"CMS logins backup updated ({r['logins']} logins, {r['dealers']} dealers)" if r.get("ok") else f"CMS logins backup: {r['error']}"


def status():
    ix = index()
    return {"ok": True, "supported": supported(), "synced_at": ix.get("synced_at"), "logins": ix.get("logins", 0),
            "dealers": ix.get("dealers", []), "where": "Windows encryption (DPAPI), this user only" if plat.IS_WIN
            else "Mac Keychain" if plat.IS_MAC else "off on this system"}


def get(item):
    data = load()
    if not data:
        return {"error": "No logins backup yet - Settings > CMS logins backup > Update now"}
    x = next((d for d in data["dealers"] if d["item"] == str(item)), None)
    if not x:
        return {"error": "This dealer has no logins in the backup"}
    return {"ok": True, "dealer": x["dealer"], "logins": x["logins"], "synced_at": data.get("synced_at")}


if __name__ == "__main__":
    s = status()
    print(json.dumps({k: (len(v) if k == "dealers" else v) for k, v in s.items()}))
