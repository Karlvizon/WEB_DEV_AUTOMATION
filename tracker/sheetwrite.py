"""Write SEO audit ticks into the audit's Google Sheet (user, 2026-12-24: "editing the spreadsheet when I'm done with one task"
- "yes build it with the apps script").

Done - next item already writes Status = Done and Date done into the local Excel copy. With this set up, the same cells are
also written in the SEO team's Google Sheet, through a small Google Apps Script web app the user deploys once under their own
Google account ("Execute as: Me"). The tracker never holds a Google password, token or service account: only the web app URL
and a random key that is pasted into the script, both kept encrypted like the CMS logins backup (Windows DPAPI for the
signed-in user / Mac Keychain), outside the tracker folder, never logged or put in a Claude prompt.

One web app works for every audit sheet the user's Google account can edit (any dealer). The script finds the column by its
header text and checks the row still holds the same page before writing (rows added in the sheet since the last sync are
followed). A write that fails is kept and tried again on the next sheet sync. Un-ticking puts back what the sheet had.

    python -I sheetwrite.py status
"""
import json
import secrets
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import plat  # noqa: E402

STORE = plat.app_dir() / "sheet_writer.dat"
ENTROPY = b"MLP Tracker sheet writer v1"
KEYCHAIN = "MLP Tracker sheet writer"
SKIP_HDR = ("status", "assigned", "date", "dev notes", "notes", "owner", "who does", "checklist")

SCRIPT = r"""// MLP Tracker - writes the SEO audit ticks into your Google Sheets.
// Deploy > New deployment > Web app: Execute as "Me", Who has access "Anyone". Paste the Web app URL into the tracker.
// Only a request with this key can write. Do not share the key or the URL.
const KEY = '__KEY__';

function doPost(e) {
  let out;
  try {
    const b = JSON.parse(e.postData.contents);
    if (b.key !== KEY) throw new Error('wrong key');
    if (b.ping) {
      out = {ok: true, ping: true};
    } else {
      const ss = SpreadsheetApp.openById(b.id);
      const norm = s => String(s == null ? '' : s).replace(/\s+/g, ' ').trim();
      const res = (b.writes || []).map(w => {
        const sh = ss.getSheetByName(w.tab);
        if (!sh) return {tab: w.tab, row: w.row, error: 'tab not found'};
        const width = sh.getLastColumn(), last = sh.getLastRow();
        const hdr = sh.getRange(w.hr, 1, 1, width).getDisplayValues()[0].map(h => norm(h).toLowerCase());
        const col = hdr.indexOf(norm(w.header).toLowerCase()) + 1;
        if (!col) return {tab: w.tab, row: w.row, error: 'column "' + w.header + '" not found'};
        let row = w.row;
        const checks = (w.check || []).map(c => ({col: hdr.indexOf(norm(c.header).toLowerCase()) + 1, value: norm(c.value)}))
                                      .filter(c => c.col);
        if (checks.length) {
          const vals = sh.getRange(1, 1, last, width).getDisplayValues();
          const same = r => r >= 1 && r <= last && checks.every(c => norm(vals[r - 1][c.col - 1]) === c.value);
          if (!same(row)) {
            const hits = [];
            for (let r = w.hr + 1; r <= last; r++) if (same(r)) hits.push(r);
            if (hits.length !== 1) return {tab: w.tab, row: w.row, error: hits.length ? 'row found more than once' : 'row not found (moved or changed)'};
            row = hits[0];
          }
        }
        const cell = sh.getRange(row, col);
        const was = cell.getDisplayValue();
        cell.setValue(w.value == null ? '' : w.value);
        return {tab: w.tab, row: row, header: w.header, was: was, ok: true};
      });
      SpreadsheetApp.flush();
      out = {ok: res.every(r => r.ok), results: res};
    }
  } catch (err) {
    out = {ok: false, error: String(err && err.message || err)};
  }
  return ContentService.createTextOutput(JSON.stringify(out)).setMimeType(ContentService.MimeType.JSON);
}
"""


# ------------------------------------------------------------------ encrypted store (URL + key)
def _save(data):
    raw = json.dumps(data).encode("utf-8")
    if plat.IS_WIN:
        import creds
        blob = creds._dpapi("protect", raw, ENTROPY)   # 2026-12-28: own entropy passed in, no swap of creds.ENTROPY (threads)
        STORE.parent.mkdir(parents=True, exist_ok=True)
        tmp = STORE.with_suffix(".tmp")
        tmp.write_bytes(blob)
        tmp.replace(STORE)
    elif plat.IS_MAC:
        import creds   # 2026-12-28: via stdin, never "-w <secret>" on the command line (creds.keychain_set)
        creds.keychain_set(KEYCHAIN, raw, "the sheet writer settings")
    else:
        raise OSError("No safe store on this system - writing to the Google Sheet is off")


def _load(strict=False):
    """{} when nothing is stored. A store that is there but cannot be opened is also {} - unless strict, then it raises
    (2026-12-28: setup() used to take a decrypt error for 'empty' and save over the stored URL + key)."""
    try:
        if plat.IS_WIN:
            if not STORE.is_file():
                return {}
            import creds
            return json.loads(creds._dpapi("unprotect", STORE.read_bytes(), ENTROPY).decode("utf-8"))   # 2026-12-28: no swap
        if plat.IS_MAC:
            import creds
            raw = creds.keychain_get(KEYCHAIN)
            return json.loads(raw) if raw else {}
    except Exception:
        if strict:
            raise OSError("The stored sheet writer settings could not be opened") from None
        return {}
    return {}


def status():
    d = _load()
    return {"ok": True, "on": bool(d.get("url") and d.get("key")), "pending_key": bool(d.get("key") and not d.get("url")),
            "since": d.get("since"), "supported": plat.IS_WIN or plat.IS_MAC}


def setup():
    """New key -> the Apps Script text to paste (the URL is set after the user deploys it)."""
    try:
        d = _load(strict=True)
    except OSError as e:   # 2026-12-28: keep what is stored - do not overwrite it with a new key on a decrypt error
        return {"error": f"{e} - nothing was changed"}
    key = d.get("new_key") or secrets.token_urlsafe(32)
    d["new_key"] = key
    _save(d)
    return {"ok": True, "script": SCRIPT.replace("__KEY__", key)}


def _call(url, payload, timeout=40):
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:   # Google answers with a redirect to the result (followed as GET)
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except ValueError:
        if "accounts.google.com" in body or "<html" in body.lower():
            return {"ok": False, "error": "Google showed a sign-in page - set the web app's 'Who has access' to Anyone and deploy again"}
        return {"ok": False, "error": "the web app did not answer with JSON"}


def connect(url):
    url = str(url or "").strip()
    if not url.startswith("https://script.google.com/") or not url.rstrip("/").endswith("/exec"):
        return {"error": "Paste the Web app URL from Deploy (it starts with https://script.google.com/ and ends with /exec)"}
    d = _load()
    key = d.get("new_key") or d.get("key")
    if not key:
        return {"error": "Click 'Show the script' first - the key is made there"}
    try:
        r = _call(url, {"key": key, "ping": True}, timeout=30)
    except Exception as e:
        return {"error": f"Could not reach the web app ({type(e).__name__}) - check the URL"}
    if not r.get("ok"):
        err = r.get("error") or "no answer"
        if err == "wrong key":
            err = "the web app has a different key - paste the script shown here again, save, and deploy a new version"
        return {"error": f"The web app answered, but: {err}"}
    _save({"url": url, "key": key, "since": datetime.now().strftime("%Y-%m-%d %H:%M")})
    return {"ok": True}


def off():
    _save({})
    return {"ok": True}


# ------------------------------------------------------------------ writes
def _norm(v):
    return " ".join(str(v).split())


def plan(folder, st, n, value):
    """The cell writes for a tick of item n: what seo_audit.tick_cells writes in Excel, by header text + a row check."""
    import openpyxl
    import seo_audit
    folder = Path(folder)
    cells = seo_audit.tick_cells(folder, st, n, value)
    if not cells:
        return []
    orig = folder / (st.get("original") or "")
    wb = openpyxl.load_workbook(orig if orig.is_file() else folder / st["owners_file"], data_only=True)
    hrows = st.get("hrows") or {}
    out = []
    for tab, r, c, v in cells:
        ws, hr = wb[tab], int(hrows.get(tab, 1))
        hdr = [_norm(x.value) if x.value is not None else "" for x in ws[hr]]
        check = []
        for i, h in enumerate(hdr):
            if not h or any(s in h.lower() for s in SKIP_HDR):
                continue
            val = ws.cell(r, i + 1).value
            if isinstance(val, str) and val.strip() and not val.startswith("="):
                check.append({"header": h, "value": _norm(val)})
            if len(check) == 2:
                break
        if isinstance(v, datetime):
            v = v.strftime("%Y-%m-%d")
        out.append({"tab": tab, "hr": hr, "row": r, "header": hdr[c - 1], "check": check, "value": "" if v is None else v})
    return out


def send(sheet, writes):
    d = _load()
    if not (d.get("url") and d.get("key")):
        return {"ok": False, "off": True}
    try:
        r = _call(d["url"], {"key": d["key"], "id": sheet, "writes": writes})
    except Exception as e:
        return {"ok": False, "error": f"Google Sheet not reached ({type(e).__name__})"}
    if not r.get("ok") and not r.get("results"):
        return {"ok": False, "error": r.get("error") or "the web app refused"}
    bad = [x for x in r.get("results") or [] if not x.get("ok")]
    if bad:
        return {"ok": False, "results": r.get("results"),
                "error": "; ".join(f"{b.get('tab')} row {b.get('row')}: {b.get('error')}" for b in bad)[:300]}
    return {"ok": True, "results": r.get("results")}


def tick(folder, st, n, done, day):
    """Write one tick (or un-tick) to the sheet. Returns {"sheet": "written"|"off"|"queued"|"skipped", ...};
    the caller saves st (sheet_prev / sheet_pending)."""
    import seo_audit
    sid = seo_audit.sheet_id(st.get("link") or "")
    if not sid or not status()["on"]:
        return {"sheet": "off"}
    key = str(n)
    prev = st.setdefault("sheet_prev", {})
    pend = st.setdefault("sheet_pending", {})
    if done:
        writes = plan(folder, st, n, day)
    else:
        old = prev.get(key)
        if not old:   # ticked before writing to the sheet was on: the tracker does not know what the sheet had
            pend.pop(key, None)
            return {"sheet": "skipped", "msg": "un-ticked here only - change Status in the Google Sheet if needed"}
        writes = old
    if not writes:
        return {"sheet": "skipped", "msg": "this item has no Status / Date done cells"}
    r = send(sid, writes)
    if r.get("ok"):
        pend.pop(key, None)
        if done:
            by = {(w["tab"], w["header"]): w for w in writes}
            prev[key] = [dict(by.get((x["tab"], x["header"]), {}), row=x["row"], value=x.get("was", ""))
                         for x in r["results"] if (x["tab"], x["header"]) in by]
        else:
            prev.pop(key, None)
        return {"sheet": "written"}
    if r.get("off"):
        return {"sheet": "off"}
    pend[key] = {"done": bool(done), "day": day, "error": r.get("error"), "at": datetime.now().strftime("%Y-%m-%d %H:%M")}
    return {"sheet": "queued", "msg": r.get("error")}


def retry(folder):
    """Sheet sync: send the ticks that did not reach the Google Sheet. Returns how many were written."""
    import seo_audit
    folder = Path(folder)
    st = seo_audit.read_json(folder / seo_audit.STATE, {})
    pend = dict(st.get("sheet_pending") or {})
    if not pend or not status()["on"]:
        return 0
    n_ok = 0
    for key, p in pend.items():
        # still what the tracker says? (ticked again / un-ticked since) - send the current state
        done = key in (st.get("done") or {})
        r = tick(folder, st, int(key), done, (st.get("done") or {}).get(key) or p.get("day"))
        n_ok += r.get("sheet") == "written"
    seo_audit.write_json(folder / seo_audit.STATE, st)
    return n_ok


if __name__ == "__main__":
    print(json.dumps(status()))
