"""Shared settings for the MLP tracker (user, 2026-11-13: "lets add a setting in web app").

Values live in tracker_config.json (edited on the web app's Settings tab). Every script reads them through get().
The monday API token is NOT in tracker_config.json: it stays in %APPDATA%\\MLP Tracker\\monday_token.txt (or the
MONDAY_API_TOKEN environment variable) and the web app only ever shows its last 4 characters.
"""
import json
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "tracker_config.json"
import plat  # noqa: E402   (Windows: %APPDATA%\MLP Tracker - Mac: ~/Library/Application Support/MLP Tracker)
TOKEN_FILE = plat.app_dir() / "monday_token.txt"

DEFAULTS = {
    "excel": False,
    "owner_name": "",   # filled from your monday token on the first refresh
    "owner_id": 0,
    "workspace_id": 4849162,
    "skip_boards": ["Admin", "Content", "SEO", "Account Management", "Dealer Login", "GA4", "Looker", "Mailing",
                    "SEO Implementation", "November", "Monthly Report", "DL Board Template"],
    "shift_start": 19,
    "shift_hours": 8,
    "mlp_root": "",      # empty = <folder that holds MLP Automation>\MLP
    "city_root": "",     # empty = <folder that holds MLP Automation>\CITY PAGES
    "toolkit_root": "",  # empty = MLP Automation\toolkit
    "seo_root": "",      # empty = <folder that holds MLP Automation>\SEO   # SEO audits tab (2026-12-09): one folder per audited dealer
    "platform_overrides": {},
    # auto-update + pop-ups (user, 2026-11-13: "build it with pop ups")
    "watch_enabled": True,
    "watch_minutes": 3,   # team default (2026-11-19): every tracker shares the account's 10,000 monday calls/day
    "watch_when": "shift",
    "alert_revision": True,
    "alert_new": True,
    "alert_approved": True,
    "alert_due": True,
    "alert_not_posted": True,   # pop-up when a page Claude finished waits more than a day to be posted (2026-12-02)
    "fix_from_popup": True,
    "auto_qa": True,
    "qa_report_day": "Fri",     # weekly QA report is made after this day's shift (user 2026-11-14)            # run the QA sweep by itself on every ready page that changed (user 2026-11-14)
    "alert_claude_done": True,
    # automation stops (no next page / no Start) once Claude's 5-hour or weekly usage reaches this % (user, 2026-12-09)
    "claude_stop_at": 80,
    # two new pages at once while the Start queue runs; lane 2 paused at this RAM % (user, 2026-12-16)
    "parallel_builds": 2,
    "ram_cap": 90,
    # header switches (user, 2026-12-16): Normal / Rush build mode, and how many pages "Many" builds at once
    "build_mode": "normal",
    "parallel_many": 3,
    # Build first (user, 2026-12-16: "a feature on what Dealership it can build first"): these dealers' pages (revisions
    # and new pages) go to the top of Claude's queue, in this order; everything else stays by due date
    "first_dealers": [],
    # header switch (user, 2026-12-18: "add the new pages first switch"): "revisions" = revisions, then new pages;
    # "new" = new pages (creating MLPs), then revisions. Build first dealers still go on top of either order
    "queue_order": "revisions",
    # access key (user, 2026-12-19: "I want the gaming account cannot access the work tools"): when on, the tracker only
    # answers a browser that opened it once from start_tracker.cmd (key file in this Windows account's own app folder).
    # Off by default so teammates' trackers work as before.
    "require_key": False,
    "usage_pause": True,     # False = never pause the builds for Claude usage (user, 2026-12-16: "just for now dont stop")
    # rulebook trial (user, 2026-12-09: "use the next one in the queue"): the next N fix/build runs read the page's
    # RULES.md from _mlp-toolkit/rulebook/assemble.py instead of the old rule files; counts down per run
    "rulebook_trial_runs": 0,
    # pop-ups only while the tracker page is open in a browser (user, 2026-11-24: "its sending notification even tho its not open")
    "popups_only_when_open": True,
    # "new version available" (user, 2026-11-19 #8): the shared folder (Google Drive for desktop / OneDrive / network)
    # where the team zips + latest.json are published. Teammates: the folder they get updates from. Lead: the builder
    # (make_team_package.py) copies the new zips there. Empty = no update check.
    # new-user setup form (2026-11-23): False until the first-open setup is finished; then the tracker opens normally
    "setup_done": False,
    # other web developers (user, 2026-11-26): a page whose latest QA note / dev reply is theirs is their project -> Team revisions tab
    "team_devs": ["Aileen Olitoquit", "Ryan Paul Marcelino"],
    # the user's own 20 dealerships (user, 2026-12-07): MLPs on these boards with no developer on the Final MLP are
    # listed on the Assigned tab ("No developer yet"), see refresh_monday.unassigned_mlps()
    "my_dealers": ["Bridgeton CDJR", "Bridgeton Chevrolet", "Bridgeton Cadillac", "Bridgeton GMC", "Bridgeton Auto Mall",
                   "Drive Philly", "BMW of Fort Walton Beach", "Mazda of Fort Walton Beach",
                   "Mercedes-Benz of Fort Walton Beach", "Toyota of Fort Walton Beach", "Singing River CDJR",
                   "Singing River Honda", "Singing River Nissan", "Ron Carter CDJR", "Mercedes-Benz of South Orlando",
                   "Parks Lincoln of Longwood", "Lithia Hyundai of Reno", "Geri Lynn Nissan", "Bayside Volkswagen",
                   "Audi Stuart"],
    "github_repo": "Karlvizon/WEB_DEV_AUTOMATION",   # team updates from GitHub (2026-12-02): owner/name of the repo
    "updates_folder": "",  # pop-up when a Start / Fix it now run finishes or stops on its own     # "Fix it now" button on revision pop-ups (always asks before Claude starts)
}

# what the Settings tab may change, with a type check each
TYPES = {"owner_name": str, "owner_id": int, "workspace_id": int, "skip_boards": list, "shift_start": int,
         "shift_hours": int, "mlp_root": str, "city_root": str, "toolkit_root": str, "seo_root": str, "platform_overrides": dict,
         "watch_enabled": bool, "watch_minutes": int, "watch_when": str, "alert_revision": bool, "alert_new": bool,
         "alert_approved": bool, "alert_due": bool, "alert_not_posted": bool, "fix_from_popup": bool, "alert_claude_done": bool, "popups_only_when_open": bool, "auto_qa": bool, "qa_report_day": str,
         "updates_folder": str, "github_repo": str, "claude_stop_at": int, "rulebook_trial_runs": int, "setup_done": bool, "team_devs": list, "my_dealers": list, "parallel_builds": int, "ram_cap": int, "usage_pause": bool, "build_mode": str, "parallel_many": int, "first_dealers": list, "queue_order": str, "require_key": bool}
PLATFORMS = ["Dealer Inspire", "DealerOn", "DDC", "Dealer.com", "Apollo", "Dealer eProcess", "Sincro", "Fox Dealer",
             "Dealer Spike", "Other"]


def load():
    try:
        cfg = json.load(open(CONFIG, encoding="utf-8"))
    except (OSError, ValueError):
        cfg = {}
    out = dict(DEFAULTS)
    out.update({k: v for k, v in cfg.items() if v is not None})
    base = HERE.parent                                   # the MLP Automation folder
    out["toolkit_root"] = out.get("toolkit_root") or str(base / "toolkit")
    out["mlp_root"] = out.get("mlp_root") or str(base.parent / "MLP")
    out["city_root"] = out.get("city_root") or str(base.parent / "CITY PAGES")
    out["seo_root"] = out.get("seo_root") or str(base.parent / "SEO")
    return out


def get(key):
    return load().get(key, DEFAULTS.get(key))


def validate(changes):
    """Return (clean dict, error or None) for values sent from the Settings tab."""
    clean = {}
    for k, v in changes.items():
        if k not in TYPES:
            return None, f"unknown setting: {k}"
        t = TYPES[k]
        try:
            if t is bool:
                v = v if isinstance(v, bool) else str(v).strip().lower() in ("1", "true", "yes", "on")
            elif t is int:
                v = int(str(v).strip())
            elif t is str:
                v = str(v).strip()
            elif t is list:
                v = [s.strip() for s in (v if isinstance(v, list) else str(v).split(",")) if str(s).strip()]
            elif t is dict:
                if not isinstance(v, dict):
                    raise ValueError
                v = {str(a).strip(): str(b).strip() for a, b in v.items() if str(a).strip() and str(b).strip()}
        except (TypeError, ValueError):
            return None, f"{k}: wrong value"
        if k == "shift_start" and not 0 <= v <= 23:
            return None, "Shift start must be an hour from 0 to 23"
        if k == "shift_hours" and not 1 <= v <= 16:
            return None, "Shift length must be 1 to 16 hours"
        if k in ("mlp_root", "city_root", "toolkit_root") and not Path(v).is_dir():
            return None, f"Folder not found: {v}"
        if k == "watch_minutes" and v not in (1, 2, 5, 10, 15):
            return None, "Check every 1, 2, 5, 10 or 15 minutes"
        if k == "watch_when" and v not in ("shift", "always"):
            return None, "Auto-update runs during your shift or always"
        if k == "claude_stop_at" and not 50 <= v <= 100:
            return None, "Stop Claude at a usage from 50% to 100%"
        if k == "owner_name" and not v:
            return None, "Your monday name can't be empty"
        clean[k] = v
    return clean, None


def save(changes):
    clean, err = validate(changes)
    if err:
        return err
    try:
        cfg = json.load(open(CONFIG, encoding="utf-8"))
    except (OSError, ValueError):
        cfg = {}
    cfg.update(clean)
    tmp = CONFIG.with_suffix(".tmp")
    json.dump(cfg, open(tmp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    os.replace(tmp, CONFIG)
    return None


def token():
    t = os.environ.get("MONDAY_API_TOKEN", "").strip()
    if not t and TOKEN_FILE.exists():
        t = TOKEN_FILE.read_text(encoding="utf-8").strip()
    return t


def save_token(t):
    t = (t or "").strip()
    if len(t) < 20 or any(c.isspace() for c in t):
        return "That doesn't look like a monday token (it's one long line with no spaces)."
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(t + "\n", encoding="utf-8")
    return None


FIGMA_TOKEN_FILE = plat.app_dir() / "figma_token.txt"   # Figma key (2026-11-20): read-only design measurements, no Claude tokens


def figma_token():
    t = os.environ.get("FIGMA_TOKEN", "").strip()
    if not t and FIGMA_TOKEN_FILE.exists():
        t = FIGMA_TOKEN_FILE.read_text(encoding="utf-8").strip()
    return t


def save_figma_token(t):
    t = (t or "").strip()
    if len(t) < 20 or any(c.isspace() for c in t):
        return "That doesn't look like a Figma key (it's one long line with no spaces, usually starting with figd_)."
    FIGMA_TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    FIGMA_TOKEN_FILE.write_text(t + chr(10), encoding="utf-8")
    return None


# When the Figma key expires (user, 2026-11-20: "if the token is nearly expired give notification to the tracker").
# Figma does not tell the API when a key expires, so the date the user saw in Figma is kept here (no secret in it).
FIGMA_META = plat.app_dir() / "figma_key.json"
FIGMA_REFUSED = plat.app_dir() / "figma_refused.txt"


def figma_meta():
    try:
        return json.loads(FIGMA_META.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_figma_meta(expires, saved=None):
    """expires = 'YYYY-MM-DD' from Figma, or '' = not given (then 90 days after saving is assumed and shown as a guess)."""
    from datetime import date, timedelta
    m = figma_meta()
    if saved:
        m["saved"] = saved
    m.setdefault("saved", date.today().isoformat())
    if expires:
        m["expires"], m["estimated"] = expires, False
    elif saved or not m.get("expires"):
        m["expires"], m["estimated"] = (date.fromisoformat(m["saved"]) + timedelta(days=90)).isoformat(), True
    FIGMA_META.parent.mkdir(parents=True, exist_ok=True)
    FIGMA_META.write_text(json.dumps(m), encoding="utf-8")
    return m


def figma_hint():
    t = figma_token()
    return ("..." + t[-4:]) if t else ""


def token_hint():
    t = token()
    return ("..." + t[-4:]) if t else ""


# ---------------------------------------------------------------- folders (2026-11-24)
def _n(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def dealer_folder(dealer, kind="MLP"):
    """<mlp_root or city_root>/<dealer>, matched loosely ("Huston CDJR " = "Huston CDJR"). None if missing."""
    cfg = load()
    root = Path(cfg["city_root"] if kind == "City Page" else cfg["mlp_root"])
    if (root / dealer).is_dir():
        return root / dealer
    if root.is_dir():
        for d in root.iterdir():
            if d.is_dir() and _n(d.name) == _n(dealer):
                return d
    return None


def page_folder(dealer, mlp, kind="MLP", known=None):
    """The page's own folder (never the dealer folder): `known` if it exists, else the dealer subfolder named after the
    page ("2027 Audi RS Q8, Audi Stuart", "Mulberry, FL"). None if the page has no folder yet.
    (user, 2026-11-24: "it cant see the preview.html in the tracker but its there" - the saved folder was often empty)"""
    if known and Path(known).is_dir():
        return Path(known)
    d = dealer_folder(dealer, kind)
    if not d:
        return None
    page, full = _n(mlp), _n(f"{mlp}, {dealer}")
    subs = [s for s in d.iterdir() if s.is_dir()]
    for s in subs:
        if _n(s.name) in (page, full):
            return s
    for s in subs:
        if page and _n(s.name).startswith(page):
            return s
    return None
