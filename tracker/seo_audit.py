"""SEO audits (user, 2026-12-09): one tool for ANY dealer's SEO audit spreadsheet - not built around one dealer.
Two kinds of sheet are read (2026-12-14): a Technical SEO Audit (tabs with a 'Suggested Action' column) and an SEO
handover workbook (tabs with URL / NEW title / NEW meta / copy / FAQ / code / From-To URL plus Status / Assigned to /
Date done columns). Handover columns are found by their header words, so any handover layout works; its Status and
Assigned to columns decide who does each row, and rows already Done start ticked.

The only input is the audit spreadsheet (Google Sheets link). Everything else comes out of it:
    SEO\\<Client>\\<title> (original).xlsx     the audit as downloaded - never changed
    SEO\\<Client>\\<title> (with owners).xlsx  + "Who does it" and "Checklist #" on every tab, owner counts on Overview
    SEO\\<Client>\\CMS Checklist.md            the CMS items, numbered, one per page
    SEO\\<Client>\\CMS Worklist.html           steps + paste-ready copy for each item (copy taken from the audit)
    SEO\\<Client>\\Vendor Ticket.txt           everything the platform vendor has to do, grouped
    SEO\\<Client>\\Confirm First.md            what the audit says must be confirmed before it is done
    SEO\\<Client>\\seo_audit.json              state for the tracker: rows, owners, tasks, ticks, verify results

    python -I seo_audit.py fetch <google sheets link> [--root DIR]      public "anyone with the link" sheets only
    python -I seo_audit.py import <saved download file> --link <link> [--name <title>] [--root DIR]
                                    (a Google Drive download_file_content result saved to a file, or an .xlsx)
    python -I seo_audit.py build <folder>       owners + all files (re-run after review.json changes)
    python -I seo_audit.py review <folder>      the rows no rule could place, grouped by pattern (for Claude)
    python -I seo_audit.py tick <folder> <n> [--undo]   item n done in the CMS: date into Implementation Date
    python -I seo_audit.py verify <folder> [n ...]      check the live pages for the CMS items
    python -I seo_audit.py list [--root DIR]    every audit, for the tracker
    python -I seo_audit.py sync <folder>        re-read the Google Sheet (public), rebuild if it changed
    python -I seo_audit.py meta <folder> [--gids '{"<tab>": <sheetId>}'] [--monday <monday link>]
                                    Google Sheet tab ids (row links open the sheet) and the monday link of the audit
Each command prints one JSON line last.
"""
import base64
import copy
import html
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, OrderedDict
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
RULES = HERE / "seo_rules.json"
DEFAULT_ROOT = r"D:\WORK FOLDER\SEO"
STATE = "seo_audit.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

ME, BOTH, MAYBE, VENDOR, HOLD, NONE, REVIEW = "cms", "both", "redirect", "vendor", "hold", "none", "review"
OTHER = "other"   # another team does it (SEO, marketing, content, GBP) - from handover workbooks (2026-12-14)
OWNERS = [ME, BOTH, MAYBE, VENDOR, HOLD, OTHER, NONE, REVIEW]   # REVIEW stays last
FILL = {ME: "D9F2D0", BOTH: "D9F2D0", MAYBE: "FFF2CC", VENDOR: "DDEBF7", HOLD: "FCE4D6", OTHER: "E8E0F5", NONE: "EDEDED",
        REVIEW: "F4CCCC"}


def out(obj):
    print(json.dumps(obj), flush=True)


def read_json(p, default):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(p, data):
    p = Path(p)
    tmp = p.with_suffix(p.suffix + ".tmp")
    json.dump(data, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def rules():
    return read_json(RULES, {"platforms": {}, "learned": []})


def _platform_match(pl, platform):
    """The seo_rules.json platform named in the text, by whole words, longest name first (2026-12-28: the alias 'DI'
    matched inside 'Audi' and 'Cadillac', so other dealers got the Dealer Inspire vendor)."""
    low = str(platform or "").lower()
    names = sorted(((n, k) for k in pl for n in [k] + list(pl[k].get("aliases") or []) if str(n).strip()),
                   key=lambda x: -len(x[0]))
    return next((k for n, k in names if re.search(r"(?<![a-z0-9])" + re.escape(str(n).lower()) + r"(?![a-z0-9])", low)), None)


def platform_info(platform):
    """{'vendor': 'Team Velocity', 'cms': 'Apollo CMS', 'words': [...], 'redirect_tool': 'maybe'} for the audit's platform."""
    pl = rules().get("platforms") or {}
    key = _platform_match(pl, platform)
    info = dict(pl.get(key) or {})
    info.setdefault("vendor", (platform or "").strip() or "the platform vendor")
    info.setdefault("cms", "the CMS")
    info.setdefault("redirect_tool", "maybe")
    info["words"] = [w for w in [info["vendor"], key or ""] + info.get("aliases", []) if w]
    return info


def label(owner, info):
    v = info["vendor"]
    return {ME: "Me (CMS)", BOTH: f"Me (CMS) + {v} ticket",
            MAYBE: f"Me (CMS) if I have the Redirects tool, otherwise {v} ticket",
            VENDOR: f"{v} ticket", HOLD: "Waiting on dealership", OTHER: "Other team (not web dev)", NONE: "No action",
            REVIEW: "Review"}[owner]


# ------------------------------------------------------------------ reading the audit
def load_audit(xlsx):
    import openpyxl
    wb = openpyxl.load_workbook(xlsx, data_only=True)
    meta, rows = {}, []
    tables = {}
    for ws in wb:
        th = tech_header(ws)
        if not th:
            hr = handover_header(ws)
            if hr:
                tables[ws.title] = hr
                continue
            meta_from_tab(ws, meta)     # Overview / README (or any key/value tab): "Client | Wray Ford" pairs, "Site: ..." lines
            continue
        hrow, act_col, url_cols, note_col = th
        for r in range(hrow + 1, ws.max_row + 1):
            vals = [ws.cell(r, c).value for c in [act_col, note_col] + url_cols if c]
            if not any(v not in (None, "") for v in vals):
                continue
            url = next((str(ws.cell(r, c).value).strip() for c in url_cols if ws.cell(r, c).value not in (None, "")), "")
            us = re.findall(r"https?://[^\s,]+", url)
            if len(us) > 1 and not re.sub(r"https?://[^\s,]+|[\s,;]", "", url):   # a cell with only URLs: first one is the page
                url = us[0]
            rows.append({"tab": ws.title, "row": r, "url": url, "action": str(ws.cell(r, act_col).value or "").strip(),
                         "notes": str(ws.cell(r, note_col).value or "").strip() if note_col else ""})
    if tables:
        handover_rows(wb, tables, meta, rows)
    return meta, rows


TECH_URLS = ["page url", "link url", "url", "sitemap url"]   # the first audits' names, in this order of preference


def tech_header(ws):
    """A Technical audit tab (2026-12-28: any dealer's layout, not one exact sheet): the header row in rows 1-8 that has a
    'Suggested Action' column (any case/spacing) -> (row, action col, URL cols best first, notes col or None), else None."""
    norm = lambda v: re.sub(r"\s+", " ", str(v or "")).strip().lower()
    for i, r in enumerate(ws.iter_rows(min_row=1, max_row=min(ws.max_row, 8), values_only=True), 1):
        head = [norm(v) for v in r]
        act = next((c for c, h in enumerate(head, 1) if re.fullmatch(r"(suggested|recommended) actions?", h)), None)
        if not act:
            continue
        bare = [re.sub(r"\s*\([^)]*\)", "", h).strip() for h in head]
        urls = [c for n in TECH_URLS for c, h in enumerate(head, 1) if h == n]
        urls += [c for c, h in enumerate(head, 1) if c not in urls and (role_of(h) == "url" or bare[c - 1] in ("url", "urls")
                                                                         or re.fullmatch(r"(page |affected )?(address|link)", h))]
        note = next((c for c, h in enumerate(head, 1) if re.fullmatch(r"notes?|comments?", bare[c - 1])), None)
        return i, act, urls, note
    return None


def meta_from_tab(ws, meta):
    for r in ws.iter_rows(values_only=True):
        vals = [v for v in r if v not in (None, "")]
        if len(vals) == 2 and isinstance(vals[0], str):
            meta.setdefault(vals[0].strip(), str(vals[1]).strip())
        elif len(vals) == 1 and isinstance(vals[0], str):
            # a README line: "Prepared by A3 · Site: https://... · Platform: Dealer Inspire" or "Name: Lithia Hyundai of Reno [CONFIRM]"
            txt = vals[0].strip()
            if "_title" not in meta and re.search(r"\s[\u2014\u2013-]\s.*\b(seo|handover|audit|implementation)\b", txt, re.I):
                meta["_title"] = re.split(r"\s[\u2014\u2013-]\s", txt)[0].strip()
            for m in re.finditer(r"(?:^|[\u00b7|\u2022]\s*)([A-Z][A-Za-z ]{1,24}):\s*([^\u00b7|\u2022]+)", txt):
                v = re.sub(r"\[[^\]]*\]", "", m.group(2)).strip()
                if v:
                    meta.setdefault(m.group(1).strip(), v)


# ------------------------------------------------------------------ handover workbooks (user, 2026-12-14)
# SEO also hands over "implementation handover" workbooks instead of a Technical SEO Audit: one tab per kind of work
# (Meta & H1, Page Copy, FAQs, JSON-LD, Redirects, Technical, ...) with the exact values plus Status / Assigned to / Date done.
# Universal: every column is found by its header words - never by tab name, dealer or file - so any handover layout works.
ROLES = [   # (role, header regex on the lowercased header) - first match wins, so the order matters
    ("details_tab", r"^details? tabs?$|^see tab$"),
    ("pass", r"^pass( condition| criteria)?$"),
    ("to", r"^to( url)?$|^new url$|^target( url)?$|^destination( url)?$|^redirect to$|^redirect( to)? url$|^(suggested )?new slug$"),
    ("url", r"^(page |link |broken link |current |affected |old |source |from |sitemap )?url$|^page$|^applies to$|^from$|^source$"),
    ("cur_title", r"^(current|old|existing) (seo |page )?title"),
    ("cur_meta", r"^(current|old|existing) meta"),
    ("cur_h1", r"^(current|old|existing) h1"),
    ("title", r"^(add )?(new|recommended|proposed|suggested|updated) (seo |page |meta )?title( tag)?\b"),
    ("meta", r"^(add )?(new|recommended|proposed|suggested|updated) meta( description)?\b"),
    ("h1", r"^(add )?(new|recommended|proposed|suggested|updated) h1\b"),
    ("find", r"^content containing|^(current|existing|old) (text|copy|wording)$|^text found$|^find$"),
    ("replace", r"suggested replacement|^replace(ment)?( with)?\b|^new (text|copy|wording)$"),
    ("keep_h1", r"^h1 ?#?1\b.*keep|^h1 to keep$"),
    ("extra_h1", r"^h1 ?#?2\b|^(second|extra|duplicate) h1"),
    ("question", r"^(faq )?question\b"),
    ("answer", r"^(faq )?answer\b"),
    ("code", r"^(?!.*\b(http|status|response|error|zip|postal|area)\b).*\bcode\b|^json-?ld$|^script$"),
    ("copy", r"^copy\b|copy to publish|^(content|text) to publish"),
    ("heading", r"^heading( text)?$"),
    ("tag", r"^(html )?tag$"),
    ("placement", r"^placement|^where on (the )?page|^position on page"),
    ("where", r"^where\b"),
    ("type", r"^(redirect |status )?type$"),
    ("value", r"^exact value$|^value$|^change to\b"),
    ("what", r"^what to do$|^action$|^task$|^fix$|^recommendation$|^to do$|^title pattern$|^change$"),
    ("status", r"^status$"),
    ("assigned", r"^assigned( to)?$|^done by$"),
    ("owner", r"^owner$|^who$|^responsible$|^who can fix$|^fixed by$"),
    ("date", r"^date done$|^date completed$|^completed( on)?$|^implementation date$|^done on$"),
    ("notes", r"^dev notes$|^notes?$|^why ?/ ?notes$|^reason$|^why$|^comments?$"),
    ("skip", r"\bchars?\b|^characters$|^effort$|^priority$|^id$|^#$"),
]
TRACK = {"status", "assigned", "owner", "date", "notes", "skip", "details_tab"}
DATE_COLS = ("implementation date", "date done", "date completed", "completed", "completed on", "done on")
DONE_ST = re.compile(r"^(done|complete(d)?|corrected|live|published|finished|fixed|implemented|ok\b|no (update|change)s? needed)", re.I)
HOLD_ST = re.compile(r"dealer input|waiting on (the )?(dealer|client)|on hold|^hold\b|needs? (client|dealer)", re.I)
EMPTY = re.compile(r"^\(?(none|n/?a|-+|same|no change|keep( as is)?|missing|blank|empty)\)?\.?$", re.I)
OTHER_WORK = re.compile(r"\bgbp\b|\bgmb\b|google my business|google business|business profile|search console|\bgsc\b|\bcrm\b|lead forms?\b|citations?\b", re.I)
HOLD_TAB = re.compile(r"dealer (inputs?|confirm\w*|questions?)|client (inputs?|confirm\w*|questions?)|questions? for the (dealer|client)|"
                      r"needs? (dealer|client) (confirm\w*|input)", re.I)
SITEWIDE = re.compile(r"\bcls\b|\blcp\b|\binp\b|core web vitals|pagespeed|\bpsi\b|site-?wide|all pages|every page|\bheader\b|\bfooter\b|\bglobal\b|\bserver\b|\bcdn\b|tag manager|plugin|\bcach(e|ing)\b|"
                      r"preconnect|lighthouse|\blcp\b|\btbt\b|page ?speed|core web vitals|\bnoindex\b|robots|sitemap|canonical|\bhead\b|"
                      r"template|\btheme\b|weglot|translat|subdomain|\bvdps?\b|\bsrps?\b|inventory|pagination|\b5xx\b|\bmodal\b|geolocation", re.I)
CMS_WORK = re.compile(r"\b(broken|dead|internal|deleted) (links?|posts?)\b|links? to \d+ deleted|\balt text\b|\bpage content\b|"
                      r"\bblog posts?\b|\b(page|unique|new|more|original) (copy|content)\b|\brewrite\b", re.I)


def role_of(h):
    low = re.sub(r"\s+", " ", h.lower()).strip()
    if not low:
        return None
    bare = re.sub(r"\s*\([^)]*\)", "", low).strip()   # "Redirect to (exact)" -> "redirect to"
    return next((r for r, p in ROLES if re.search(p, low)), None) or next((r for r, p in ROLES if bare and re.search(p, bare)), None)


def handover_header(ws):
    """The header row (1-8) of a handover table: 3+ short text cells, 2+ of them known columns, one a value or tracking column."""
    for i, r in enumerate(ws.iter_rows(min_row=1, max_row=min(ws.max_row, 8), values_only=True), 1):
        cells = [str(v).strip() for v in r if v not in (None, "")]
        # bracketed hints do not count toward the length: "New Meta Description (150-160 chars, include city + brand)" is a header (2026-12-28)
        if len(cells) < 3 or any(len(re.sub(r"\s*[(\[][^)\]]*[)\]]", "", c)) > 60 for c in cells):
            continue
        roles = [role_of(c) for c in cells]
        known = [x for x in roles if x and x != "skip"]
        if len(known) >= 2 and ({"status", "assigned", "url", "pass", "details_tab"} & set(known)):
            return i
    return None


def clean(v):
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d")
    s = str(v).strip()
    return "" if EMPTY.match(s) else s


def who_owner(text):
    """'Assigned to' / 'Owner' text -> owner. Words only, no names: a vendor, the dealer, another team, or (a person) web dev."""
    t = text.lower().strip()
    # TBD / Unassigned / Pending / Open mean nobody yet - not a person's name (2026-12-28)
    if not t or re.fullmatch(r"[\s(]*(tbd|tba|tbc|unassigned|not assigned|pending|open|n/?a|none|nobody|blank|-+|\?+)[\s).]*", t):
        return None
    vendors = [w.lower() for k, p in (rules().get("platforms") or {}).items() for w in [k, p.get("vendor", "")] + p.get("aliases", [])
               if len(w) > 3 and w.lower() not in ("wordpress", "elementor", "the site developer")]
    if re.search(r"\bticket\b|\bsupport\b|\bvendor\b|\bplatform\b", t) or any(v in t for v in vendors):
        return VENDOR
    if re.search(r"account manag|\bam\b", t):
        return OTHER
    if re.search(r"\bdealer(ship)?\b|\bclient\b|\bgm\b|general manager|\bstore\b|manager|director|\bowner\b|\bstaff\b|\bbdc\b", t):
        return HOLD     # the dealership (GM, parts manager, internet director ...)
    # web-dev words before the other-team words: "Dev team" / "Web Dev Team" is us, not another team (2026-12-28)
    if re.search(r"web ?dev|developer|\bdevs?\b|\bme\b|\bcms\b", t):
        return ME
    if re.search(r"\bseo\b|marketing|content|\bam\b|account manag|corporate|\bteam\b|agency|analyst|writer|\bppc\b|social|\bit\b", t):
        return OTHER
    if re.fullmatch(r"[a-z][a-z .'-]{1,40}", t):
        return ME   # a person's name: the web dev team
    return None


def handover_rows(wb, tables, meta, rows):
    """Every handover table row -> an audit row with what to do already worked out ('ho') and who does it ('preset')."""
    names = {n.lower() for n in wb.sheetnames}
    qa = meta.setdefault("_qa", [])
    for tab, hr in tables.items():
        ws = wb[tab]
        head = [str(c.value).strip() if c.value is not None else "" for c in ws[hr]]
        roles = [role_of(h) for h in head]
        hint = " ".join(clean(c.value) for c in ws[hr - 1] if clean(c.value)) if hr > 1 else ""
        hint = "" if hint.lower().strip() == tab.lower() else hint
        for r in range(hr + 1, ws.max_row + 1):
            vals = [ws.cell(r, i + 1).value for i in range(len(head))]
            if not any(clean(v) for v in vals):
                continue
            got, extra, notes = {}, [], []
            for h, ro, v in zip(head, roles, vals):
                v = clean(v)
                if not v:
                    continue
                if ro == "notes":
                    notes.append(v)
                elif ro and ro != "skip" and ro not in got:
                    got[ro] = v
                elif not ro and h:
                    extra.append((h, v))
            first = clean(vals[0]) if vals else ""
            if "pass" in got:       # a QA checklist tab: checks before sign-off, not work items
                qa.append(f"{first}: {got['pass']}" + (f" ({got['what']})" if got.get("what") else ""))
                continue
            dt = [x.strip().lower() for x in re.split(r"[;,/]", got.get("details_tab", ""))]
            if dt and dt[0] and all(x in names for x in dt if x):
                continue            # a task index row ("Task Tracker"): its details tab holds the real rows
            rows.append(handover_row(tab, r, hr, got, extra, notes, first, hint, " ".join([tab, hint] + head), " ".join([tab] + head)))


def handover_row(tab, r, hr, g, extra, notes, first, hint, ctx="", cols=""):
    url = g.get("url", "")
    us = re.findall(r"https?://[^\s,;]+", url)
    if us:
        url = us[0]
    if g.get("type") and not re.search(r"\b[1-5]\d\d\b|redirect|perman|temporar|gone", g["type"], re.I):
        g.pop("type")      # a "Type" column that is not a redirect type ("Placeholder link in blog post")
    if g.get("to") and not re.search(r"https?://|^/|\b4\d\d\b|\bgone\b", g["to"], re.I):
        g["what"] = (g.get("what", "") + " " + g.pop("to")).strip()   # "(remove link; fix menu target)": an instruction, not a redirect
    real = bool(re.match(r"https?://[^\s{}*]+$", url))
    ho = {"fields": {}, "steps": [], "snips": [], "expect": {}, "faq": None, "redirect": None,
          "subject": first if first and first != g.get("url") else (g.get("where") or tab), "hint": hint}
    parts = []
    # redirects: From URL + To URL
    if g.get("to") and url:
        typ = g.get("type", "301")
        if re.search(r"https?://", g["to"]) and not re.search(r"\b4\d\d\b", typ):
            ho["redirect"] = (url, g["to"].split()[0])
            parts.append(f"301 redirect {url} to {g['to']}")
        else:
            parts.append(f"Return {typ} for {url} ({g['to']})")
    # page fields: title / meta / H1 (only when they change)
    for k, cur in (("title", "cur_title"), ("meta", "cur_meta"), ("h1", "cur_h1")):
        v = g.get(k)
        if v and v != g.get(cur):
            ho["fields"][k] = v
            parts.append(f"{FIELD_NAME[k]}: {v}")
    # pages with two H1s
    if g.get("keep_h1") or g.get("extra_h1"):
        keep, ex = g.get("keep_h1", ""), g.get("extra_h1", "")
        dup = re.search(r"\(\s*delete\b[^)]*\)", ex, re.I)
        ex_t = re.sub(r"\s*\([^)]*\)\s*$", "", ex).strip()
        s = (f"Keep the H1 \"{keep}\"" if keep else "Keep one H1") + (
            f"; delete the second H1 \"{ex_t}\" (it repeats the first)" if dup else
            f"; change the second H1 \"{ex_t}\" to an H2 (same look)" if ex_t else "")
        ho["steps"].append(s)
        parts.append(s)
        if keep:
            ho["expect"]["h1"] = keep
    # FAQ rows: one block per page later
    if g.get("question"):
        ho["faq"] = (g["question"], g.get("answer", ""))
        parts.append(f"FAQ: {g['question']}")
    # page copy: placement + tag + heading + exact copy
    if g.get("copy") or g.get("heading"):
        tag = (g.get("tag") or "p").lower().strip("<>/ ")
        cp, hd = g.get("copy", ""), g.get("heading", "")
        where = g.get("placement") or g.get("where") or ""
        instr = cp and re.match(r"(replace|change|keep|remove|add|move|delete|swap|update)\b", cp, re.I)
        if instr:
            ho["steps"].append((f"{where}: " if where else "") + cp + (f" (\"{hd}\")" if hd else ""))
            parts.append(ho["steps"][-1])
        else:
            code = "\n".join(([f"<{tag if re.match(r'h[1-6]$', tag) else 'h2'}>{hd}</{tag if re.match(r'h[1-6]$', tag) else 'h2'}>"] if hd else [])
                             + ([f"<{tag if tag in ('p', 'li', 'div', 'span') else 'p'}>{cp}</{tag if tag in ('p', 'li', 'div', 'span') else 'p'}>"] if cp else []))
            ho["steps"].append(f"Add the copy below" + (f" - {where}" if where else "") + ". Use it word for word.")
            ho["snips"].append([("Heading + copy" if hd and cp else "Heading" if hd else "Copy") + (f" ({where[:40]})" if where else ""), code])
            ho["expect"].setdefault("text", []).append(hd or cp[:60])
            parts.append(f"Add copy ({where or tag}): {(hd or cp)[:90]}")
    # find and replace wording on a page ("Content containing ..." -> "Suggested replacement")
    if g.get("replace"):
        where = g.get("placement") or g.get("where") or ""
        s = (f"{where}: " if where else "") + (f"replace \"{g.get('find', '')[:300]}\" with:" if g.get("find") else "use this wording:")
        ho["steps"].append(s)
        ho["snips"].append(["New wording", g["replace"]])
        parts.append(s + " " + g["replace"][:200])
    # code to paste (JSON-LD, scripts, robots lines)
    if g.get("code"):
        what = next((v for h, v in extra if re.search(r"type|schema", h, re.I)), "code")
        ho["steps"].append(f"Paste the {what} code" + (f" in: {g['where']}" if g.get("where") else "") + ".")
        ho["snips"].append([f"{what} code", g["code"]])
        parts.append(f"Paste {what} code" + (f" ({g['where']})" if g.get("where") else ""))
    if g.get("value"):
        v = g["value"]
        if "\n" in v or len(v) > 120:
            ho["snips"].append([g.get("what") or "Exact value", v])
        parts.append((f"{g['what']}: " if g.get("what") else "Set to: ") + v.split("\n")[0][:200])
    elif g.get("what"):
        parts.append(g["what"])
    if not parts:
        parts.append(" - ".join(v for _, v in extra[:2]) or first or tab)
    ho["core"] = " ".join(["; ".join(parts), g.get("where", ""), ho["subject"] if ho["subject"] != tab else ""]
                          + [v for h, v in extra if not re.search(r"current|existing|old", h, re.I)])
    ho["ctx"], ho["cols"], ho["real"] = ctx, cols, real
    subj = ho["subject"] if not real and ho["subject"] != tab and ho["subject"] not in parts[0] else ""
    if real and url not in " ".join(parts):
        subj = url
    action = (f"{subj}: " if subj else "") + "; ".join(p.replace("\n", " / ") for p in parts)
    for h, v in extra:
        if re.search(r"done when|acceptance|pass|current", h, re.I) and len(v) < 200:
            action += f" ({h}: {v})"
    done = DONE_ST.match(g.get("status", "")) is not None
    row = {"tab": tab, "row": r, "hrow": hr, "url": url, "action": action[:1500], "notes": " | ".join(notes),
           "status": g.get("status", ""), "ho": ho, "done": (g.get("date", "")[:10] or "sheet") if done else None}
    row["preset"] = handover_owner(row, g)
    return row


def handover_owner(row, g):
    """(owner, why) for a handover row: who the sheet assigned it to first, then the status, then what it is."""
    ho = row["ho"]
    who = who_owner(g.get("assigned", "")) or who_owner(g.get("owner", ""))
    if G_NONE.search(g.get("what", "") or g.get("value", "")) and not row["ho"]["fields"]:
        return NONE, "the sheet says no action"
    if who == OTHER:      # another team's work stays theirs, waiting on the dealer or not
        return OTHER, "assigned in the sheet: " + (g.get("assigned") or g.get("owner"))
    if HOLD_ST.search(row["status"]) and not row["done"]:
        return HOLD, "the sheet says it needs dealer input"
    if who:
        return who, "assigned in the sheet: " + (g.get("assigned") or g.get("owner"))
    # nobody assigned (a fresh handover): decide from what the row is, using the tab's own words (name, title line, columns)
    core, ctx, real = ho["core"], ho["ctx"], ho["real"]
    if ho["redirect"] or g.get("to"):
        pattern = not real or re.search(r"\b4\d\d\b", g.get("type", ""))
        return (VENDOR, "redirect rule (pattern or 410)") if pattern else (MAYBE, "redirect")
    if HOLD_TAB.search(ctx) and not row["done"]:
        return HOLD, "the sheet lists it for the dealer to confirm"
    page_edit = real and (ho["fields"] or ho["faq"] or g.get("keep_h1") or g.get("copy") or g.get("heading") or g.get("replace"))
    if OTHER_WORK.search(ho["cols"]) and not page_edit or OTHER_WORK.search(core) and not real:
        return OTHER, "not website work (GBP, Search Console, CRM)"
    if re.search(r"\[\s*(hold|confirm|tbd|to confirm)\b", core, re.I) and not row["done"]:
        return HOLD, "the sheet marks it for the dealer to confirm"
    if re.search(r"\[\s*replace\b", core, re.I) and not row["done"]:
        return HOLD, "the sheet leaves a value to be decided first"
    if re.search(r"content writer|copywriter|writer task|seo team", core, re.I) and not page_edit:
        return OTHER, "the sheet gives it to the content / SEO team"
    if real and re.search(r"\b(remove|fix|edit|update|change|repoint)\b.{0,25}\b(links?|hrefs?|menu)\b", g.get("what", ""), re.I):
        return ME, "link edit in the CMS"
    instr = " ".join(g.get(k, "") for k in ("keep_h1", "extra_h1", "what", "placement"))
    if re.search(r"\btemplate\b|\btheme\b|\bvia (the )?(srp|vdp|platform)\b|\bplatform\b", instr, re.I):
        return VENDOR, "the sheet says the template does it"
    if page_edit and not g.get("code"):
        return ME, "page edit from the sheet"
    if real and any(g.get(k) for k in ("title", "meta", "h1")) and not (ho["fields"] or ho["steps"] or ho["snips"]):
        return NONE, "the new values are the same as today's"
    if re.search(r"\bticket\b|\bsupport\b", core, re.I) or re.search(r"\{[^}]+\}", core):
        return VENDOR, "template / platform work"
    if CMS_WORK.search(core):
        return ME, "content edit"
    if SITEWIDE.search(core) or TEMPLATE.search(core):
        return VENDOR, "template / platform work"
    if real and ho["steps"]:
        return ME, "content edit"
    return None   # no rule fits: the usual rules (and the Claude review) decide


CLIENT_KEYS = ("Client", "Dealer", "Dealership", "Dealer name", "Business name", "Name", "_title")


def task_key(t):
    return t["page"].rstrip("/").lower() + "|" + t["title"]


def meta_get(meta, *keys):
    for k in keys:
        for mk, v in meta.items():
            if mk.lower() == k.lower():
                return v
    return ""


# ------------------------------------------------------------------ owners
NONE_LINE = re.compile(r"^(no action|no change|no title change|no h1 action|no page-level|no separate action|no content change|"
                       r"no url change|keep as-is|keep this page|nothing to do|leave as is)", re.I)
CMS_LINE = re.compile(r"^(paste this content|update (the )?meta (title|description)|add (an |the )?h1|keep this h1 tag|"
                      r"remove (the )?(duplicate )?h1|change (the )?h1|rewrite (the )?h1|add a contextual link|add a link|"
                      r"add a '[^']+' (link|list)|add crawlable|on https?://\S+,? add|unpublish|copy the current|"
                      r"on the (homepage|home page)|update (the )?(page )?(title|copy|content)|add (more |unique )?content|"
                      r"add (an? )?(alt|image alt)|fix the (link|anchor)|change the link|replace the link|remove the link|"
                      r"update the link|add internal links?|link to this page from)", re.I)
REDIRECT_LINE = re.compile(r"^(also )?(301 redirect|then 301|redirect \S+ (here|to)|set up a 301|add a 301)", re.I)
TEMPLATE = re.compile(r"\btemplate\b|\btheme\b|server html|server-rendered|rendered (client-side|by javascript)|angularjs|"
                      r"javascript 'load more'|\bsitemap\b|<url> entry|canonical tag on|robots\.txt|pagination link", re.I)
TEMPLATE_STRICT = re.compile(r"\btemplate\b|\btheme\b|server html|server-rendered|rendered (client-side|by javascript)|angularjs|"
                             r"javascript 'load more'|pagination link", re.I)
TEMPLATE_NOTE = re.compile(r"template (issue|fix|change)|not cms|not editable|theme (issue|fix)", re.I)
HOLD_LINE = re.compile(r"^confirm\b|dealership (must|to|needs to) (confirm|decide)|ask the dealer(ship)?\b|on hold", re.I)
PAGED = re.compile(r"[?&](page|pg|p)=\d|\bpage \d+\b", re.I)


def norm(text):
    """The pattern of an instruction: URLs, quoted text and numbers taken out, so 200 rows of one kind are one pattern."""
    t = re.sub(r"https?://\S+", "<url>", text.split("\n")[0])
    t = re.sub(r"'[^']*'|\"[^\"]*\"", "<q>", t)
    t = re.sub(r"\d[\d,.]*", "<n>", t)
    return re.sub(r"\s+", " ", t).strip()[:160]


def classify(row, info, learned):
    a, n = row["action"], row["notes"]
    pat = norm(a)
    for lr in learned:
        if pat.startswith(lr["pattern"]) and (not lr.get("platform") or lr["platform"].lower() in info["vendor"].lower()):
            return lr["owner"], "learned rule"
    kinds = [k for k in (line_kind(ln, row, info) for ln in split_lines(a)) if k]
    k = set(kinds) - {REVIEW} if set(kinds) - {REVIEW, NONE} or (kinds and kinds[0] == NONE) else set(kinds)
    if HOLD in k:
        return HOLD, "needs a confirmation"
    if ME in k:
        return (BOTH, "CMS part + vendor part") if VENDOR in k or TEMPLATE_NOTE.search(n) else (ME, "CMS edit")
    if MAYBE in k:
        return MAYBE, "redirect" + (" + template work" if VENDOR in k else "")
    if VENDOR in k:
        return VENDOR, "template / platform work"
    if k == {NONE}:
        return NONE, "audit says no action"
    return REVIEW, "no rule fits"


G_NONE = re.compile(r"^\W*(no (copy |content |page |)(action|change|update|copy)s? (needed|required)|no action|nothing to (do|change)|"
                    r"keep as[- ]is|leave as is|already (in place|done|fixed|live|correct)|not needed|ok\b|n/?a\b|url working)", re.I)
G_HOLD = re.compile(r"\b(confirm|check) with (the )?(dealer(ship)?|client|gm)\b|\bask the (dealer(ship)?|client)\b|"
                    r"\b(dealer|client) (to|must|should) (confirm|decide|provide|approve)\b", re.I)
G_REDIRECT = re.compile(r"\b30[1278]\b|\bredirect", re.I)
G_PAGE = re.compile(r"\b(title( tag)?|meta (title|description)|description|h1|h2|heading|copy|content|text|words?|paragraph|faq|"
                    r"alt|links?|anchor|href|slug|blog|post|image|button|cta)\b", re.I)
G_DO = re.compile(r"\b(add|change|update|replace|rewrite|remove|delete|fix|use|set|keep|rename|retitle|merge|move|insert|link|"
                  r"edit|unpublish|swap)\b", re.I)


def guess_owner(r, info):
    """Who does a row no strict rule placed, from its words - any audit format. None = still unsure (Claude reviews it)."""
    a, n, tab = r["action"], r.get("notes", ""), r["tab"]
    if not a.strip():
        return None
    real = bool(re.match(r"https?://[^\s{}*]+$", r.get("url") or ""))
    words = re.compile("|".join(re.escape(w) for w in info["words"] if len(w) > 3) or "$^", re.I)
    if G_NONE.search(a):
        return NONE, "the audit says nothing to do"
    # the action cell is just the new value ("Missing H1 Tags" tab: "BMW EV Charging Solutions in Atlanta, GA")
    fld = re.search(r"\bh1\b|meta description|\bdescription\b|\btitle\b", tab, re.I)
    if real and fld and not G_DO.match(a) and "\n" not in a.strip() and len(a) < 320 and not re.search(r"https?://", a):
        k = fld.group(0).lower()
        r["action"] = (f"Add H1: {a.strip()}" if k == "h1" else f"Change the title tag to: {a.strip()}" if k == "title"
                       else f"Change the meta description to: {a.strip()}")
        return ME, f"the audit gives the new {FIELD_NAME['h1' if k == 'h1' else 'title' if k == 'title' else 'meta']}"
    if OTHER_WORK.search(a) or OTHER_WORK.search(tab):
        return OTHER, "not website work (GBP, Search Console, CRM)"
    if G_HOLD.search(a):
        return HOLD, "needs a confirmation"
    if real and re.match(r"\W*(update|change|replace|fix|remove|correct|point)\b.{0,40}\b(links?|urls?|hrefs?)\b", a, re.I):
        return ME, "link edit on the page"
    if G_REDIRECT.search(a):
        return (VENDOR, "redirect rule") if (SITEWIDE.search(a) or words.search(a) or not real) else (MAYBE, "redirect")
    if words.search(a) or re.search(r"\bticket\b|\b(raise|ask) .*\b(vendor|support|platform)\b", a, re.I):
        return VENDOR, "the audit names the platform vendor"
    if real and G_DO.search(a) and G_PAGE.search(a) and not TEMPLATE_STRICT.search(a):
        return ME, "page edit (from the wording)"
    if SITEWIDE.search(a) or TEMPLATE.search(a) or SITEWIDE.search(tab):
        return VENDOR, "template / platform work (from the wording)"
    if real and G_PAGE.search(tab) and G_DO.search(a):
        return ME, "page edit (from the tab)"
    return None


def split_lines(action):
    return [x.strip(" -\u2022\t") for x in action.splitlines() if x.strip()]


def line_kind(ln, row, info):
    """What one instruction line is: cms / redirect / vendor / hold / none / review, or None (an 'If ...' option)."""
    low = ln.lower()
    strict = re.compile("|".join([TEMPLATE_STRICT.pattern] + [r"\b" + re.escape(w) + r"\b" for w in info["words"]]), re.I)
    paged = PAGED.search(row["url"])
    if HOLD_LINE.search(ln):
        return HOLD
    if re.search(r"\(see (the )?[^)]*\btabs?\)\.?$", ln, re.I) and not low.startswith(("paste", "update meta", "add ")) or re.match(r"^then 301 .*\bsee\b", low):
        return NONE                                         # done on another tab's row
    if NONE_LINE.match(ln) and re.search(r"\b301 redirect (it|this page) to\b", ln, re.I):
        return VENDOR if strict.search(ln) else MAYBE       # "No content change. 301 redirect it to ..."
    if REDIRECT_LINE.match(ln):
        return VENDOR if strict.search(ln) or paged else MAYBE
    if NONE_LINE.match(ln):
        return VENDOR if strict.search(ln) else NONE      # "no page-level action ... fixed by the template change"
    if CMS_LINE.match(ln):
        if paged or (re.match(r"update (the )?meta", low) and PAGED.search(ln)):
            return VENDOR                                   # page 2, 3 ... of a results page: set by the template
        if strict.search(ln) and not low.startswith(("paste", "unpublish")):
            return VENDOR
        return ME
    if low.startswith(("if ", "optional")):
        return None
    if strict.search(ln) or TEMPLATE.search(ln):
        return VENDOR
    return REVIEW


def owners_for(rows, info, folder):
    learned = rules().get("learned") or []
    decided = read_json(Path(folder) / "review.json", {})
    for r in rows:
        key = f"{r['tab']}!{r['row']}"
        pat = norm(r["action"])
        d = decided.get(key) or decided.get(pat)
        if d and d.get("owner") in OWNERS:
            r["owner"], r["why"] = d["owner"], d.get("why") or "decided on review"
        elif r.get("preset"):   # handover row: the sheet says who does it
            r["owner"], r["why"] = r["preset"]
        else:
            r["owner"], r["why"] = classify(r, info, learned)
            if r["owner"] == REVIEW:   # any other audit wording (2026-12-15): a best guess from its words before asking Claude
                r["owner"], r["why"] = guess_owner(r, info) or (REVIEW, r["why"])
        r["pattern"] = pat


# ------------------------------------------------------------------ CMS tasks (one per page to edit)
FROM_URL = re.compile(r"\b(?:from|on|On)\s+(https?://[^\s,)'\"]+)")
ANCHOR = re.compile(r"anchor text '(.+?)'")
A_TAG = re.compile(r"<a href=\"([^\"]+)\">([^<]+)</a>")


def page_title(url, site):
    path = re.sub(r"^https?://[^/]+", "", url).split("?")[0].rstrip("/") or "/"
    return "Homepage" if path == "/" else path


def lines_to_html(text):
    """Audit copy -> HTML: 'H2 - x' / 'H3 - x' headings, "Link: 'A' -> url" lines as links at the end, rest <p>."""
    body, links = [], []
    for ln in [l.strip() for l in text.splitlines() if l.strip()]:
        m = re.match(r"Link:\s*'(.+?)'\s*(?:→|->|-)\s*(\S+)", ln)
        h = re.match(r"(H[1-4])\s*[-:–]\s*(.+)", ln)
        if m:
            links.append(f'<a href="{html.escape(m.group(2))}">{html.escape(m.group(1))}</a>')
        elif h:
            body.append(f"<{h.group(1).lower()}>{html.escape(h.group(2))}</{h.group(1).lower()}>")
        else:
            body.append(f"<p>{html.escape(ln)}</p>")
    if links:
        body.append("<p>" + " | ".join(links) + "</p>")
    return "\n".join(body)


def h1_text(ln):
    """The new H1 text when the line gives one: '... (recommended rewrite: X)', 'Recommended H1 - X', 'Change the H1 to: X'."""
    m = (re.search(r"recommended (?:rewrite|h1)\s*[:\-–]\s*(.+?)\)?\s*$", ln, re.I)
         or re.match(r"(?:change|rewrite|update) (?:the )?h1 (?:text )?to\s*[:\-]?\s*['\"]?(.+?)['\"]?\.?$", ln, re.I))
    return m.group(1).strip().strip("'\"") if m else None


WORDS = {"suv": "SUV", "suvs": "SUVs", "ev": "EV", "evs": "EVs", "cpo": "CPO", "srw": "SRW", "drw": "DRW", "gmc": "GMC",
         "bmw": "BMW", "awd": "AWD", "4wd": "4WD", "hd": "HD", "ltd": "LTD", "amg": "AMG", "and": "and", "for": "for", "of": "of"}
GENERIC = {"inventory", "new", "used", "cpo", "certified", "blog", "vehicles", "new-vehicles", "used-vehicles", "research-models",
           "research", "specials", "vehicle-specials", "models", "model"}


def slug_label(url):
    """A readable link text from a URL: /inventory/used/ford/escape -> 'Ford Escape', /research-models/2026/ford/f-150 -> '2026 Ford F-150'."""
    segs = [x for x in re.sub(r"^https?://[^/]+", "", url).split("?")[0].strip("/").split("/") if x]
    if not segs:
        return "Home"
    take = [segs[-1]]
    for x in reversed(segs[:-1]):
        if x.lower() in GENERIC or len(take) >= 3:
            break
        take.insert(0, x)

    def word(w):
        return WORDS.get(w.lower()) or (w.upper() if re.search(r"\d", w) else w.capitalize())
    out = []
    for seg in take:
        ws = [w for w in re.split(r"[-_]", seg) if w]
        i = 0
        while i < len(ws):
            if len(ws[i]) == 1 and ws[i].isalpha() and i + 1 < len(ws):   # f-150, e-transit stay joined
                out.append(word(ws[i]) + "-" + word(ws[i + 1]))
                i += 2
            else:
                out.append(word(ws[i]))
                i += 1
    return " ".join(out)


# Any audit's wording (user, 2026-12-11, Huston Chevrolet audit): read the new title / meta / H1 from the whole instruction
# the value ends where the next instruction starts - not at any sentence ("Check if you qualify." is part of a meta description)
NEXT = re.compile(r"\.\s+(?=(?:Also|Then)\b|(?:Change|Add|Remove|Keep|Set|Update|Replace|Make|Use|Rewrite)\s+(?:the\s+|an?\s+|this\s+|it\b|its\b)?"
                  r"(?:seo\s+|page\s+|meta\s+)?(?:title|meta|description|h[1-6]\b|canonical|link|url|tag|heading|copy|content|\"|\u201c|it\b|this\b))", re.I)
FIELD_PATS = {
    "title": [r"(?:title tag|seo title|page title|meta title)(?: but change it)?\s+to\b:?", r"keep the title tag but change it to:?"],
    "meta": [r"meta description(?:\s+to\b:?|:)"],
    "h1": [r"\badd (?:an |the )?h1:", r"\b(?:change|set|update|rewrite) the h1(?: text)?\s+to\b:?"],
}


def grab(prefix, text):
    m = re.search(prefix, text, re.I)
    if not m:
        return None
    rest = text[m.end():].lstrip()
    q = re.match(r'["\u201c]([^"\u201d]+)["\u201d]', rest)
    if q:
        return q.group(1).strip()
    e = NEXT.search(rest)
    v = (rest[:e.start()] if e else rest).strip()
    return v or None


def fields_in(text):
    """{'title': ..., 'meta': ..., 'h1': ...} that one instruction asks for."""
    out = {}
    for k, pats in FIELD_PATS.items():
        for pt in pats:
            v = grab(pt, text)
            if v:
                out[k] = v
                break
    m = re.search(r'keep ["\u201c]([^"\u201d]+)["\u201d] as the h1', text, re.I) or \
        re.search(r'remove the second ["\u201c]([^"\u201d]+)["\u201d] h1', text, re.I)
    if m and "h1" not in out:
        out["h1"] = m.group(1).strip()
    return out


def target_of(r, site):
    """(page URL, title or None): rows like '57 pages, e.g. https://...' or 'Site-wide (775 pages)' get their own item."""
    u = r["url"]
    if re.match(r"https?://\S+$", u):
        return u, None
    m = re.search(r"https?://[^\s,]+", u)
    lab = re.sub(r",?\s*e\.g\..*$", "", u, flags=re.S).strip() or "site-wide"
    return (m.group(0) if m else site or ""), f"{r['tab']} - {lab}"


FIELD_NAME = {"title": "Page title (SEO title)", "meta": "Meta description", "h1": "H1"}


def item_checks(text, has_copy, url):
    """What the developer cannot settle alone (user, 2026-12-15: 'doable by the developer without other confirmation?')."""
    out = []
    m = re.search(r"\bif\b[^.;]*\b(intended|needed|wanted|applicable|still|required|accurate|offered|correct|true)\b[^.;]*", text, re.I)
    if m:
        out.append(f"The sheet says \"{m.group(0).strip()[:160]}\" - confirm with SEO / the dealer before doing it")
    if re.search(r"\b(re)?write\b|\bunique (copy|content)\b|\badd (more )?(text|copy|content|words)\b|\b\d+ ?(to|-) ?\d+ words\b", text, re.I) and not has_copy:
        out.append("The sheet gives no copy for this - get the copy from the SEO / content team first")
    if re.search(r"/(new|used|pre-owned|certified)[-_]?(vehicles|inventory|cars)/|/inventory/|/(used|new)-(trucks|suvs|cars)\b", url, re.I) \
            and re.search(r"\bH1\b", text):
        out.append("H1s on inventory / search pages usually come from the platform template - if the CMS has no field for it, it goes in the vendor ticket")
    return out


def handover_into(r, task, redirects, site):
    """A handover row (values already read from its columns) -> its checklist item: one item per page."""
    ho = r["ho"]
    if r["owner"] == MAYBE:
        t = task(site, "maybe")
        if ho["redirect"]:
            redirects.append(ho["redirect"])
        else:
            t.setdefault("_other", []).append(f"{r['url']}  -  {r['action']}")
        return [t]
    if re.match(r"https?://[^\s{}*]+$", r["url"]):
        t = task(r["url"])
    else:
        t = task(site or r["url"], "cms", f"{r['tab']} - {ho['subject'][:70]}")
    for k in ("title", "meta", "h1"):
        v = ho["fields"].get(k)
        if v and k not in t["expect"]:
            t["expect"][k] = v
            t["steps"].append(f"{FIELD_NAME[k]}: <b>{html.escape(v)}</b>")
            t["snippets"].append([FIELD_NAME[k], f"<h1>{html.escape(v)}</h1>" if k == "h1" else v])
    for s in ho["steps"]:
        if html.escape(s) not in t["steps"]:
            t["steps"].append(html.escape(s))
    t["snippets"] += [list(x) for x in ho["snips"]]
    for k, v in ho["expect"].items():
        if k == "text":
            t["expect"].setdefault("text", []).extend(x for x in v if x not in t["expect"].get("text", []))
        else:
            t["expect"].setdefault(k, v)
    if ho["faq"]:
        t.setdefault("_faq", []).append(ho["faq"])
    if not (ho["fields"] or ho["steps"] or ho["snips"] or ho["faq"]):
        t["steps"].append(html.escape(r["action"]))
    for c in item_checks(r["action"], bool(ho["snips"] or ho["faq"] or ho["fields"]), r["url"]):
        if c not in t["checks"]:
            t["checks"].append(c)
    if ho["hint"] and len(ho["hint"]) > 25 and f"Sheet says: {ho['hint']}" not in t["notes"]:
        t["notes"].append(f"Sheet says: {ho['hint']}")
    return [t]


def build_tasks(rows, site, info):
    global INFO
    INFO = info
    tasks = OrderedDict()
    redirects = []

    def task(url, kind="cms", title=None):
        key = "redirects" if kind == "maybe" else (title or url.rstrip("/")).lower()
        if key not in tasks:
            tasks[key] = {"page": url, "title": "Redirects" if kind == "maybe" else title or page_title(url, site), "kind": kind,
                          "steps": [], "snippets": [], "rows": [], "checks": [], "notes": [], "partial": [], "expect": {}, "_links": OrderedDict()}
        return tasks[key]

    for r in rows:
        if r["owner"] not in (ME, BOTH, MAYBE):
            continue
        lines = split_lines(r["action"])
        touched = []
        if r.get("ho"):
            touched = handover_into(r, task, redirects, site)
            lines = []
        i = 0
        while i < len(lines):
            ln = lines[i]
            kind = line_kind(ln, r, INFO)
            i += 1
            if kind == MAYBE:
                t = task(site, "maybe")
                m = re.search(r"redirect\s+(?:it\s+|this page\s+)?(?:(https?://\S+)\s+)?(?:to|here)\s*(https?://[^\s,)]+)?", ln, re.I)
                if m:
                    src, dst = m.group(1) or r["url"], (m.group(2) or r["url"]).rstrip(".")
                    if src != dst:
                        redirects.append((src, dst))
                touched.append(t)
                continue
            if kind != ME:
                continue
            m = FROM_URL.search(ln)
            target = m.group(1).rstrip(".:;,") if m and not ln.lower().startswith("paste") else r["url"]
            t = task(target)
            touched.append(t)
            if ln.lower().startswith("paste this content"):
                body = "\n".join(x.strip() for x in r["action"].split("\n", 1)[1:])
                where = re.split(r"(?<=\.)\s", ln, maxsplit=1)[0]
                t["steps"].append(html.escape(where) + " Use the HTML below.")
                t["snippets"].append(["Content block", lines_to_html(body)])
                hs = re.findall(r"^\s*H[2-3]\s*[-:\u2013]\s*(.+)$", body, re.M)
                if hs:
                    t["expect"].setdefault("text", []).append(hs[0].strip())
                break
            mm = re.match(r"update (?:the )?meta (title|description) to (.+)", ln, re.I)
            if mm:
                kind_l = "Meta title" if mm.group(1).lower() == "title" else "Meta description"
                val = mm.group(2).strip()
                t["steps"].append(f"{kind_l}: <b>{html.escape(val)}</b>")
                t["snippets"].append([kind_l, val])
                t["expect"]["title" if kind_l == "Meta title" else "meta"] = val
                continue
            h1 = h1_text(ln)
            if h1 is None and re.match(r"(add|change|rewrite) (an |the )?h1\b", ln, re.I):
                h1 = next((x for x in map(h1_text, lines) if x), None)
                if h1:
                    t["steps"].append(html.escape(ln))
            if h1:
                t["steps"].append(f"H1: <b>{html.escape(h1)}</b>")
                t["snippets"].append(["H1", f"<h1>{html.escape(h1)}</h1>"])
                t["expect"]["h1"] = h1
                continue
            links, anchor = A_TAG.findall(ln), ANCHOR.search(ln)
            linky = re.search(r"\blinks?\b|\blist\b", ln, re.I) and target.rstrip("/").lower() != r["url"].rstrip("/").lower()
            if links or anchor or linky:
                names = [q for q in re.findall(r"'([^']+)'", ln) if not anchor or q != anchor.group(1)]
                where = re.findall(r"\(([^)]*)\)", re.sub(r"\(see [^)]*\)", "", ln))
                group = names[0] if names else "Links to add"
                if where and len(where[0]) < 60 and not where[0].startswith(("'", "http")):
                    group += f" ({re.sub(chr(39) + '[^' + chr(39) + ']*' + chr(39), '', where[0]).strip(' ,')})"
                group = re.sub(r"\s+", " ", group).strip()
                how = re.sub(r"<a href=.*?</a>", "the links below", ln)
                how = re.sub(r"this page", "each page below", how)
                how = how.replace(target, "this page").replace(r["url"], "each page below")
                how = re.sub(r"anchor text '.*?'", "the link text below", how)
                pairs = [(l, u) for u, l in links] or [(anchor.group(1) if anchor else slug_label(r["url"]), r["url"])]
                for lbl, u in pairs:
                    g = t["_links"].setdefault(group, {"how": html.escape(how), "links": OrderedDict()})
                    g["links"][u] = lbl
                    t["expect"].setdefault("links", []).append(u)
                continue
            step = html.escape(ln)
            if step not in t["steps"]:
                t["steps"].append(step)
            if ln.lower().startswith("unpublish"):
                t["expect"]["gone"] = True
        if r["owner"] in (ME, BOTH) and not any(x["kind"] == "cms" for x in touched) and not r.get("ho"):
            url, ttl = target_of(r, site)
            t = task(url, "cms", ttl)
            for k, v in fields_in(r["action"]).items():
                if k not in t["expect"]:
                    t["expect"][k] = v
                    t["snippets"].append([FIELD_NAME[k], f"<h1>{html.escape(v)}</h1>" if k == "h1" else v])
            step = html.escape(r["action"])
            if ttl:
                step += f" <i>(pages: {html.escape(r['url'][:300])})</i>"
            if step not in t["steps"]:
                t["steps"].append(step)
            touched.append(t)
        if r["owner"] == MAYBE and not touched:
            t = task(site, "maybe")
            t.setdefault("_other", []).append(f"{r['url']}  -  {r['action']}")
            touched.append(t)
        for t in OrderedDict((id(x), x) for x in touched).values():
            if [r["tab"], r["row"]] not in t["rows"]:
                t["rows"].append([r["tab"], r["row"]])
            if r["owner"] == BOTH or (r["owner"] == MAYBE and r["why"].endswith("template work")):
                vend = next((x for x in lines + [r["notes"]] if line_kind(x, r, INFO) == VENDOR or TEMPLATE_NOTE.search(x)), "")
                t["partial"].append([r["tab"], r["row"], vend[:220]])
            if r["notes"] and r["notes"] not in t["notes"] and t["kind"] != "maybe":
                t["notes"].append(r["notes"])
            for c in ([r["notes"]] if re.search(r"\b(check|confirm|verify)\b.*\b(before|publish|spec|number|hours)", r["notes"], re.I) else []):
                if c not in t["checks"]:
                    t["checks"].append(c)
    for t in tasks.values():
        faq = list(OrderedDict.fromkeys(t.pop("_faq", [])))
        if faq:   # handover FAQ rows: one visible FAQ block per page
            t["steps"].append(f"Add the FAQ block ({len(faq)} question{'s' if len(faq) > 1 else ''}): heading "
                              "\"Frequently Asked Questions\", each question as an H3 and its answer as a paragraph. Use the text word for word.")
            t["snippets"].append([f"FAQ block - {len(faq)} question(s)", "<h2>Frequently Asked Questions</h2>\n" + "\n".join(
                f"<h3>{html.escape(q)}</h3>\n<p>{html.escape(a)}</p>" for q, a in faq)])
            t["expect"].setdefault("text", []).append(faq[0][0])
        for group, g in t.pop("_links").items():
            t["steps"].append(f"<b>{html.escape(group)}</b>: {g['how']}")
            lis = "\n".join(f'  <li><a href="{html.escape(u)}">{html.escape(l)}</a></li>' for u, l in g["links"].items())
            t["snippets"].append([f"{group} - {len(g['links'])} link(s)", f"<ul>\n{lis}\n</ul>"])
        if "links" in t["expect"]:
            t["expect"]["links"] = list(OrderedDict.fromkeys(t["expect"]["links"]))
    if "redirects" in tasks:
        rd = list(OrderedDict.fromkeys(redirects))
        t = tasks["redirects"]
        if rd:
            t["steps"].append("Add these 301 redirects (from → to). If your CMS login has no redirect tool, these go in the vendor ticket.")
            t["snippets"].append(["301 redirects", "\n".join(f"{a}  →  {b}" for a, b in rd)])
            t["expect"]["redirects"] = rd
        other = list(OrderedDict.fromkeys(t.pop("_other", [])))
        if other:
            t["steps"].append(f"Change these {len(other)} redirects in the CMS redirect tool as each line says. If your CMS login has no redirect tool, these go in the vendor ticket.")
            t["snippets"].append([f"Redirect changes - {len(other)}", "\n".join(other)])
    order = sorted([t for k, t in tasks.items() if k != "redirects"],
                   key=lambda t: (t["title"] != "Homepage", t["title"].count("/"), t["title"].lower()))
    if "redirects" in tasks:
        order.append(tasks["redirects"])
    for i, t in enumerate(order, 1):
        t["n"] = i
    return order


# ------------------------------------------------------------------ files
def write_owners_xlsx(src, dst, rows, tasks, info):
    import openpyxl
    from openpyxl.comments import Comment
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    num = {}
    for t in tasks:
        for tab, r in t["rows"]:
            num.setdefault((tab, r), []).append(t["n"])
    part = {(tab, r): why for t in tasks for tab, r, why in t["partial"]}
    by = {(r["tab"], r["row"]): r for r in rows}
    hrows = {r["tab"]: r.get("hrow", 1) for r in rows}
    wb = openpyxl.load_workbook(src)
    counts = Counter()
    for ws in wb:
        head = [c.value for c in ws[1]]
        hr = hrows.get(ws.title) or (1 if "Suggested Action" in head else None)
        if not hr:
            continue
        if hr != 1 or "Suggested Action" not in head:   # handover table: header row hr, up to its last named column
            head = [c.value for c in ws[hr]]
            while head and head[-1] in (None, ""):
                head.pop()
        last = len(head)
        cw, cn = last + 1, last + 2
        for col, name, width in ((cw, "Who does it", 30), (cn, "Checklist #", 12)):
            c = ws.cell(hr, col, name)
            c._style = copy.copy(ws.cell(hr, last)._style)
            ws.column_dimensions[get_column_letter(col)].width = width
        for r in range(hr + 1, ws.max_row + 1):
            rec = by.get((ws.title, r))
            if not rec:
                continue
            who = label(rec["owner"], info)
            wc, nc = ws.cell(r, cw, who), ws.cell(r, cn, ", ".join(map(str, sorted(set(num.get((ws.title, r), []))))))
            for c in (wc, nc):
                c._style = copy.copy(ws.cell(r, last)._style)
                c.alignment = Alignment(vertical="top", wrap_text=True)
            wc.fill = PatternFill("solid", fgColor=FILL[rec["owner"]])
            if (ws.title, r) in part and part[(ws.title, r)]:
                wc.comment = Comment(f"{info['vendor']} part: {part[(ws.title, r)]}", "SEO audit")
            counts[rec["owner"]] += 1
        ws.auto_filter.ref = f"A{hr}:{get_column_letter(cn)}{ws.max_row}"
    ov = next((ws for ws in wb if "Suggested Action" not in [c.value for c in ws[1]] and ws.title not in hrows), None)
    if ov is not None:
        s = ov.max_row + 2
        ov.cell(s, 1, "Who does it").font = Font(bold=True)
        ov.cell(s, 2, "Rows").font = Font(bold=True)
        for i, o in enumerate([x for x in OWNERS if counts.get(x)]):
            ov.cell(s + 1 + i, 1, label(o, info)).fill = PatternFill("solid", fgColor=FILL[o])
            ov.cell(s + 1 + i, 2, counts[o])
        ov.cell(s + 2 + len([x for x in OWNERS if counts.get(x)]), 1,
                "Instructions for every 'Me (CMS)' row: CMS Worklist.html and CMS Checklist.md (same numbers as Checklist #).")
    wb.save(dst)
    return counts


def write_worklist(folder, client, info, tasks, hold_groups):
    css = """body{font:15px/1.5 system-ui,Segoe UI,Arial,sans-serif;margin:0;background:#f4f5f7;color:#1d2430}
header{background:#102b4e;color:#fff;padding:20px 28px}header h1{margin:0 0 4px;font-size:22px}header p{margin:0;opacity:.85}
main{max-width:1040px;margin:0 auto;padding:20px}.card{background:#fff;border:1px solid #dde1e7;border-radius:8px;margin:0 0 16px;padding:16px 18px}
.card h2{margin:0 0 4px;font-size:17px}.url a{color:#1458b5;word-break:break-all;font-size:13px}ol{margin:10px 0 6px 20px;padding:0}li{margin:3px 0}
.snip{margin:10px 0}.snip b{font-size:13px}.snip pre{background:#0f1720;color:#e6edf3;padding:10px 12px;border-radius:6px;overflow:auto;max-height:320px;font-size:12.5px;white-space:pre-wrap;margin:4px 0}
button{font:inherit;font-size:12px;padding:3px 10px;border:1px solid #8a96a8;border-radius:4px;background:#fff;cursor:pointer}
.check{background:#fff6e0;border-left:4px solid #e0a100;padding:6px 10px;margin:8px 0;font-size:13.5px}.rows{color:#5b6678;font-size:12.5px;margin-top:8px}
.maybe{border-style:dashed}.tag{font-size:11px;background:#e6ebf2;border-radius:10px;padding:1px 8px;font-weight:500}
section h2{font-size:16px;margin:26px 0 10px}table{border-collapse:collapse;width:100%;background:#fff}td,th{border:1px solid #dde1e7;padding:6px 8px;text-align:left;font-size:13.5px;vertical-align:top}"""
    js = """document.querySelectorAll('button[data-copy]').forEach(function(b){b.onclick=function(){
navigator.clipboard.writeText(document.getElementById(b.dataset.copy).innerText);b.textContent='Copied';setTimeout(function(){b.textContent='Copy'},1200)}});"""
    o = [f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
         f"<title>{html.escape(client)} - CMS Worklist</title><style>{css}</style></head><body><header><h1>{html.escape(client)}: CMS worklist</h1>"
         f"<p>Only what can be done in {html.escape(info['cms'])}: {len(tasks)} items. Copy is taken from the audit. "
         f"Tick each item in the tracker (SEO audits tab) when it is saved.</p></header><main>"]
    for t in tasks:
        o.append(f"<div class='card{' maybe' if t['kind'] == 'maybe' else ''}'><h2>{t['n']}. {html.escape(t['title'])}"
                 f"{' <span class=tag>only if you have a redirect tool</span>' if t['kind'] == 'maybe' else ''}</h2>"
                 f"<div class='url'><a href='{html.escape(t['page'])}' target='_blank'>{html.escape(t['page'])}</a></div><ol>")
        o += [f"<li>{s}</li>" for s in t["steps"]]
        o.append("</ol>")
        for j, (lbl, code) in enumerate(t["snippets"]):
            sid = f"s{t['n']}-{j}"
            o.append(f"<div class='snip'><b>{html.escape(lbl)}</b> <button data-copy='{sid}'>Copy</button><pre id='{sid}'>{html.escape(code)}</pre></div>")
        for c in t["checks"]:
            o.append(f"<div class='check'>Check first: {html.escape(c)}</div>")
        other = [x for x in t.get("notes") or [] if x not in t["checks"]]
        if other:
            o.append("<details class='rows'><summary>Audit notes for this page (" + str(len(other)) + ")</summary><ul>"
                     + "".join(f"<li>{html.escape(x)}</li>" for x in other[:30]) + "</ul></details>")
        tabs = OrderedDict()
        for tab, r in t["rows"]:
            tabs.setdefault(tab, []).append(r)
        o.append("<div class='rows'>Audit rows: " + "; ".join(f"{html.escape(tab)} row {', '.join(map(str, rs))}" for tab, rs in tabs.items()) + "</div>")
        if t["partial"]:
            o.append(f"<div class='rows'>The rest of these rows is in the {html.escape(info['vendor'])} ticket.</div>")
        o.append("</div>")
    if hold_groups:
        o.append("<section><h2>Waiting on the dealership</h2><table><tr><th>What</th><th>Pages</th></tr>")
        o += [f"<tr><td>{html.escape(g['action'])}</td><td>{'<br>'.join(map(html.escape, g['urls'][:8]))}</td></tr>" for g in hold_groups]
        o.append("</table></section>")
    o.append(f"</main><script>{js}</script></body></html>")
    (folder / "CMS Worklist.html").write_text("\n".join(o), encoding="utf-8")


def groups(rows, owners):
    g = OrderedDict()
    for r in rows:
        if r["owner"] in owners and not r.get("done"):
            x = g.setdefault((r["tab"], r["pattern"]), {"tab": r["tab"], "action": r["action"], "notes": r["notes"], "urls": [], "rows": []})
            x["urls"].append(r["url"])
            x["rows"].append(r["row"])
    return list(g.values())


def vendor_groups(rows, info):
    """The vendor's part of every vendor / CMS+vendor row, grouped by the kind of fix (not by page)."""
    def vnorm(x):
        t = norm(x)
        t = re.sub(r"^(update (the )?meta (title|description) to).*", r"\1 ...", t, flags=re.I)
        return re.sub(r"\b(on|from|to|of|for) <url>.*", "", t)[:90]
    g = OrderedDict()
    for r in rows:
        if r["owner"] not in (VENDOR, BOTH) or r.get("done"):
            continue
        if r.get("ho"):   # handover row: redirects become one full map; everything else is grouped per tab + page
            ho = r["ho"]
            if ho["redirect"] or re.match(r"(301 redirect|return \d{3})", r["action"], re.I):
                x = g.setdefault(("redirects",), {"lines": ["Add these redirects:"], "urls": [], "tabs": OrderedDict(), "pairs": []})
                x["pairs"].append(r["action"])
                x["tabs"][r["tab"]] = 1
                continue
            real = re.match(r"https?://[^\s{}*]+$", r["url"])
            x = g.setdefault((r["tab"], r["url"] if real else r["action"]),
                             {"lines": [], "acts": [], "urls": [r["url"]] if real else [], "tabs": OrderedDict({r["tab"]: 1}), "pairs": None})
            x["acts"].append(r["action"].replace(r["url"] + ": ", "") if real else r["action"])
            if ho["snips"]:
                x["lines"].append(f"Exact value / code: '{r['tab']}' tab, row {r['row']} of the attached sheet")
            if r["notes"] and f"Note: {r['notes'][:300]}" not in x["lines"]:
                x["lines"].append(f"Note: {r['notes'][:300]}")
            continue
        vl = [ln for ln in split_lines(r["action"]) if line_kind(ln, r, info) == VENDOR]
        if not vl:
            vl = [s.strip() for s in re.split(r"(?<=\.)\s+", r["notes"]) if TEMPLATE_NOTE.search(s) or TEMPLATE_STRICT.search(s)][:1]
        if not vl:
            vl = split_lines(r["action"])[:1]
        x = g.setdefault(tuple(vnorm(v) for v in vl), {"lines": vl, "urls": [], "tabs": OrderedDict()})
        if r["url"] not in x["urls"]:
            x["urls"].append(r["url"])
        x["tabs"][r["tab"]] = 1
    return sorted(g.values(), key=lambda x: -len(x["urls"]))


def write_texts(folder, client, site, info, tasks, rows, audit_name, qa=()):
    ck = [f"# {client} - CMS Checklist", "", f"From: {audit_name}. Only what can be done in {info['cms']}. "
          "Steps and paste-ready copy for each item: CMS Worklist.html (same numbers).", ""]
    ck += [f"- [ ] {t['n']}. {t['title']} - {html.unescape(re.sub('<[^>]+>', '', t['steps'][0])) if t['steps'] else 'see worklist'}"
           + (" (optional)" if t["kind"] == "maybe" else "") for t in tasks]
    (folder / "CMS Checklist.md").write_text("\n".join(ck) + "\n", encoding="utf-8")

    vg = vendor_groups(rows, info)
    tk = [f"Subject: SEO fixes for {site or client} ({info['vendor']})", "",
          f"Hi {info['vendor']} team,", "",
          f"Our SEO audit of {site or client} found the items below. They need template or platform changes that we cannot make in the CMS. "
          "Could you please make these changes?", ""]
    for i, g in enumerate(vg, 1):
        if "pairs" in g:   # handover groups
            if g["pairs"]:
                tk += [f"{i}. {g['lines'][0]}"] + ["   - " + p for p in g["pairs"]]
            else:
                page = f" on {g['urls'][0]}" if g["urls"] else ""
                acts = g["acts"]
                tk.append(f"{i}. {acts[0]}{page}" if len(acts) == 1 else f"{i}. {next(iter(g['tabs']))}{page}:")
                tk += ["   - " + a for a in acts] if len(acts) > 1 else []
                tk += ["   " + ln for ln in g["lines"][:4]]
            tk.append("")
            continue
        tk.append(f"{i}. {g['lines'][0]}")
        tk += ["   " + ln for ln in g["lines"][1:4]]
        tk.append(f"   Affects {len(g['urls'])} URL(s), e.g. " + ", ".join(g["urls"][:4]) + (f" (+{len(g['urls']) - 4} more)" if len(g["urls"]) > 4 else ""))
        tk.append("")
    rd = [r for r in rows if r["owner"] == MAYBE]
    if rd:
        tk += [f"Only if we cannot add redirects ourselves: {len(rd)} redirect(s) - the list is in the attached audit "
               "(rows marked 'Redirects tool').", ""]
    tk.append("Thank you!")
    (folder / "Vendor Ticket.txt").write_text("\n".join(tk), encoding="utf-8")

    hg = groups(rows, (HOLD,))
    cf = [f"# {client} - Confirm first", "", "The audit says these need a confirmation or a decision before anything is changed.", ""]
    for g in hg:
        us = [u for u in g["urls"] if u]
        cf.append(f"- [{g['tab']}] {g['action'].splitlines()[0]}" + (f"  ({len(us)} URL(s): {', '.join(us[:3])})" if us and not (len(us) == 1 and us[0] in g["action"]) else "")
                  + (f" - {g['notes'][:200]}" if g["notes"] and not us else ""))
    checks = [(t["n"], c) for t in tasks for c in t["checks"]]
    if checks:
        cf += ["", "## Check before publishing (CMS items)", ""] + [f"- Item {n}: {c}" for n, c in checks]
    og = groups(rows, (OTHER,))
    if og:   # handover rows another team owns (SEO, marketing, content, GBP): not web dev, listed so nothing is lost
        cf += ["", "## Other teams (not web dev)", ""] + [f"- [{g['tab']}] {g['action'].splitlines()[0][:220]}" for g in og]
    if qa:
        cf += ["", "## QA checks before sign-off (from the sheet)", ""] + [f"- {x}" for x in qa]
    if not hg and not checks and not og and not qa:
        cf.append("Nothing in this audit needs a confirmation.")
    (folder / "Confirm First.md").write_text("\n".join(cf) + "\n", encoding="utf-8")
    return vg, hg


# ------------------------------------------------------------------ commands
def main_site(rows):
    """The audited site when the sheet does not say it: the most common https://host in the rows."""
    hosts = Counter(m.group(0) for r in rows for m in [re.match(r"https?://[^/\s]+", r["url"])] if m)
    return hosts.most_common(1)[0][0] + "/" if hosts else ""


def site_url(s):
    """'examplehonda.com' (as overviews often write it) -> 'https://examplehonda.com/', like main_site() gives (2026-12-28)."""
    s = (s or "").strip()
    if not s:
        return ""
    if not re.match(r"[a-z][a-z0-9+.-]*://", s, re.I):
        s = "https://" + s.lstrip("/")
    return s if s.endswith("/") else s + "/"


def page_key(page, title):
    """Match key for keeping ticks across a rebuild; scheme left out so 'x.com' and 'https://x.com/' are the same page (2026-12-28)."""
    return re.sub(r"^https?://", "", page.rstrip("/").lower()) + "|" + title


def platform_from_monday(client):
    """The dealer's CMS from the tracker's monday 'Dealer Login and Setup' list (cms_directory.json), when the sheet does not say it."""
    cms = (read_json(HERE / "cms_directory.json", {}) or {}).get("cms") or {}
    key = lambda x: re.sub(r"[^a-z0-9]", "", str(x).lower())
    k = key(client)
    if not k:
        return ""
    # exact name first; a part-name match only when it points at one dealer ("BMW" must not pick "BMW of Atlanta") (2026-12-28)
    hit = next((v for d, v in cms.items() if key(d) == k), None)
    if hit is None:
        part = [v for d, v in cms.items() if key(d) and (key(d) in k or k in key(d))]
        hit = part[0] if len(part) == 1 else ""
    return {"Apollo": "Team Velocity"}.get(hit, hit) or ""


def find_original(folder):
    st = read_json(folder / STATE, {})
    if st.get("original") and (folder / st["original"]).is_file():
        return folder / st["original"]
    xs = sorted(folder.glob("*(original).xlsx"))
    return xs[0] if xs else None


def build(folder):
    folder = Path(folder)
    src = find_original(folder)
    if not src:
        return {"error": f"no '(original).xlsx' audit in {folder}"}
    meta, rows = load_audit(src)
    client = meta_get(meta, *CLIENT_KEYS) or re.sub(r"^technical seo audit\s*[-\u2013:]\s*", "", folder.name, flags=re.I)
    site = site_url(meta_get(meta, "Website", "Site", "Domain")) or main_site(rows)
    platform = meta_get(meta, "Platform", "CMS", "Website platform") or platform_from_monday(client)
    info = platform_info(platform)
    owners_for(rows, info, folder)
    tasks = build_tasks(rows, site, info)
    owned = src.name.replace("(original)", "(with owners)")
    old = read_json(folder / STATE, {})
    try:
        counts = write_owners_xlsx(src, folder / owned, rows, tasks, info)
    except PermissionError:
        return {"error": f"'{owned}' is open in Excel - close it and run again"}
    write_worklist(folder, client, info, tasks, groups(rows, (HOLD,)))
    vg, hg = write_texts(folder, client, site, info, tasks, rows, src.stem.replace(" (original)", ""), meta.get("_qa") or [])
    done = old.get("done") or {}
    by_page = {page_key(t["page"], t["title"]): t["n"] for t in old.get("tasks") or []}
    # keep ticks across a rebuild: matched by page, not by number (numbers can move when review.json changes)
    new_done = {}
    for t in tasks:
        on = by_page.get(page_key(t["page"], t["title"]))
        if on is not None and str(on) in done:
            new_done[str(t["n"])] = done[str(on)]
    # handover sheets say what is already Done: an item whose rows are all Done starts ticked (unless you un-ticked it here)
    rowdone = {(r["tab"], r["row"]): r["done"] for r in rows if r.get("done")}
    undone = set(old.get("undone") or [])
    for t in tasks:
        ds = [rowdone.get((tab, rw)) for tab, rw in t["rows"]]
        if ds and all(ds) and str(t["n"]) not in new_done and task_key(t) not in undone:
            real = sorted(d for d in ds if re.match(r"\d{4}-\d\d-\d\d", d))
            new_done[str(t["n"])] = real[-1] if real else datetime.now().strftime("%Y-%m-%d")
    st = {"client": client, "site": site, "platform": platform, "vendor": info["vendor"], "cms": info["cms"],
          "crawl_date": meta_get(meta, "Crawl date", "Crawled", "Audit date"), "prepared": meta_get(meta, "Audit prepared", "Prepared"),
          "link": old.get("link", ""), "original": src.name, "owners_file": owned, "built": datetime.now().strftime("%Y-%m-%d %H:%M"),
          "created": old.get("created") or datetime.now().strftime("%Y-%m-%d %H:%M"),
          "counts": {o: counts.get(o, 0) for o in OWNERS}, "labels": {o: label(o, info) for o in OWNERS},
          "tasks": [{k: t[k] for k in ("n", "title", "page", "kind", "rows", "expect")} | {"steps": len(t["steps"]), "partial": bool(t["partial"])}
                    for t in tasks],
          "vendor_groups": len(vg), "hold_groups": len(hg),
          "review": [{"tab": r["tab"], "row": r["row"], "url": r["url"], "pattern": r["pattern"]} for r in rows if r["owner"] == REVIEW],
          "format": "handover" if any(r.get("ho") for r in rows) else "audit",
          "hrows": {r["tab"]: r["hrow"] for r in rows if r.get("hrow")}, "undone": sorted(undone),
          "done": new_done, "verify": {str(t["n"]): (old.get("verify") or {})[str(on)] for t in tasks
                                        for on in [by_page.get(page_key(t["page"], t["title"]))]
                                        if on is not None and str(on) in (old.get("verify") or {})}}
    for k in ("monday", "gids", "sync", "handmade"):   # set outside build (monday link, sheet tab ids, sheet sync) - keep them (2026-12-17)
        if k in old and k not in st:
            st[k] = old[k]
    write_json(folder / STATE, st)
    # the owners copy was just rebuilt from the original, which wiped the tick dates: write them back (2026-12-28)
    try:
        retick(folder, st)
    except Exception:
        pass   # the ticks are safe in the JSON state; the next tick or rebuild writes them again
    # full steps + paste-ready copy per item, for "Fix the code" (seo_codefix.py, 2026-12-10)
    write_json(folder / "tasks.json", [{k: t.get(k) for k in ("n", "title", "page", "kind", "steps", "snippets", "checks", "notes", "rows")}
                                       for t in tasks])
    return {"ok": True, "folder": str(folder), "client": client, "rows": len(rows), "counts": st["counts"],
            "tasks": len(tasks), "review": len(st["review"])}


def review(folder):
    folder = Path(folder)
    src = find_original(folder)
    meta, rows = load_audit(src)
    info = platform_info(meta_get(meta, "Platform", "CMS"))
    owners_for(rows, info, folder)
    g = OrderedDict()
    for r in rows:
        if r["owner"] == REVIEW:
            x = g.setdefault(r["pattern"], {"pattern": r["pattern"], "tab": r["tab"], "rows": [], "action": r["action"][:600], "notes": r["notes"][:300]})
            x["rows"].append(r["row"])
    return {"ok": True, "vendor": info["vendor"], "owners": OWNERS[:-1], "groups": list(g.values()),
            "how": "write review.json in the audit folder: {\"<pattern>\": {\"owner\": one of owners, \"why\": \"...\"}} "
                   "(or \"<tab>!<row>\" for one row), then run build again"}


def tick_cells(folder, st, n, value, wb=None):
    """[(tab, row, col, value)] a tick writes: the date column (Implementation Date / Date done) on every row of item n and,
    on handover tabs, Status = Done. Un-tick (value '') puts back what the original sheet had."""
    import openpyxl
    t = next((t for t in st["tasks"] if t["n"] == n), None)
    hrows = st.get("hrows") or {}
    orig = folder / (st.get("original") or "")
    if wb is None:   # retick passes one loaded copy for all items (2026-12-28)
        wb = openpyxl.load_workbook(orig if orig.is_file() else folder / st["owners_file"], data_only=True)
    cells = []
    for tab, r in t["rows"]:
        if tab not in wb.sheetnames:
            continue
        ws, hr = wb[tab], int(hrows.get(tab, 1))
        low = [str(c.value).strip().lower() if c.value is not None else "" for c in ws[hr]]
        dc = next((i + 1 for i, h in enumerate(low) if h in DATE_COLS), None)
        sc = next((i + 1 for i, h in enumerate(low) if h == "status"), None) if tab in hrows else None
        was = lambda c: ws.cell(r, c).value if ws.cell(r, c).value not in ("",) else None
        if dc:
            cells.append((tab, r, dc, value or was(dc)))
        if sc:
            cells.append((tab, r, sc, "Done" if value else was(sc)))
    return cells


def set_date(folder, st, n, value):
    """Write a tick into the owners copy (value '' clears)."""
    import openpyxl
    cells = tick_cells(folder, st, n, value)
    p = folder / st["owners_file"]
    wb = openpyxl.load_workbook(p)
    for tab, r, c, v in cells:
        wb[tab].cell(r, c, v)
    wb.save(p)


def retick(folder, st):
    """Write every ticked item's date (and Status = Done) into the owners copy, in one save (after build rebuilds it)."""
    import openpyxl
    have = {t["n"] for t in st.get("tasks") or []}
    done = [(int(n), day) for n, day in (st.get("done") or {}).items() if str(n).isdigit() and int(n) in have and day]
    if not done:
        return
    orig = folder / (st.get("original") or "")
    src = openpyxl.load_workbook(orig if orig.is_file() else folder / st["owners_file"], data_only=True)
    cells = [c for n, day in done for c in tick_cells(folder, st, n, day, src)]
    if not cells:
        return
    p = folder / st["owners_file"]
    wb = openpyxl.load_workbook(p)
    for tab, r, c, v in cells:
        wb[tab].cell(r, c, v)
    wb.save(p)


# Link from a checklist item to its row in the spreadsheet (user, 2026-12-11: "a link there going to their row in excel")
ROW_PS = r"""
$ErrorActionPreference = 'Stop'
$p = $env:SEO_XL_PATH; $tab = $env:SEO_XL_TAB; $row = [int]$env:SEO_XL_ROW
try { $xl = [Runtime.InteropServices.Marshal]::GetActiveObject('Excel.Application') }
catch { $xl = New-Object -ComObject Excel.Application }
$xl.Visible = $true; $xl.UserControl = $true
$wb = $null
foreach ($w in $xl.Workbooks) { if ($w.FullName -ieq $p) { $wb = $w } }
if (-not $wb) { $wb = $xl.Workbooks.Open($p) }
$wb.Activate()
$ws = $wb.Worksheets.Item($tab); $ws.Activate()
$ws.Rows($row).Select() | Out-Null
$xl.ActiveWindow.ScrollRow = [Math]::Max(1, $row - 3)
$xl.ActiveWindow.ScrollColumn = 1
Add-Type -Namespace W -Name U -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr h);'
[W.U]::SetForegroundWindow([System.IntPtr]$xl.Hwnd) | Out-Null
"ok"
"""


def open_row(folder, tab, row):
    """Open the owners copy at one audit row: Excel jumps to the tab and selects the row."""
    import subprocess
    import plat
    folder = Path(folder)
    st = read_json(folder / STATE, {})
    row = int(row)
    if not any([tab, row] == list(r) for t in st.get("tasks") or [] for r in t["rows"]):
        return {"error": "that row is not in this audit"}
    p = folder / (st.get("owners_file") or "")
    if not st.get("owners_file") or not p.is_file():
        return {"error": "the spreadsheet is missing - click Rebuild"}
    if sys.platform == "win32":
        env = dict(os.environ, SEO_XL_PATH=str(p.resolve()), SEO_XL_TAB=str(tab), SEO_XL_ROW=str(row))
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ROW_PS], env=env,
                               capture_output=True, text=True, timeout=60, creationflags=0x08000000)
            if r.stdout.strip().endswith("ok"):
                return {"ok": True}
        except Exception:
            pass
    try:   # no Excel to drive (Mac, or Excel not installed): save the tab + row as the selection, then open the file
        import openpyxl
        wb = openpyxl.load_workbook(p)
        ws = wb[tab]
        if not wb.views:
            from openpyxl.workbook.views import BookView
            wb.views = [BookView()]
        wb.active = wb.worksheets.index(ws)
        wb.views[0].activeTab = wb.worksheets.index(ws)
        for w in wb.worksheets:
            w.sheet_view.tabSelected = w is ws
        if not ws.sheet_view.selection:
            from openpyxl.worksheet.views import Selection
            ws.sheet_view.selection = [Selection()]
        ws.sheet_view.selection[0].activeCell = f"A{row}"
        ws.sheet_view.selection[0].sqref = f"A{row}:{openpyxl.utils.get_column_letter(max(ws.max_column, 1))}{row}"
        ws.sheet_view.topLeftCell = f"A{max(2, row - 3)}"
        wb.save(p)
    except PermissionError:
        return {"error": f"'{p.name}' is open - go to the '{tab}' tab, row {row}"}
    except Exception as e:
        return {"error": f"could not open the spreadsheet: {str(e)[:120]}"}
    plat.open_path(str(p))
    return {"ok": True}


DATE_PS = r"""
$ErrorActionPreference = 'Stop'
$p = $env:SEO_XL_PATH
$xl = [Runtime.InteropServices.Marshal]::GetActiveObject('Excel.Application')
$wb = $null
foreach ($w in $xl.Workbooks) { if ($w.FullName -ieq $p) { $wb = $w } }
if (-not $wb) { throw 'not open here' }
foreach ($cell in ($env:SEO_XL_CELLS -split "`n")) {
  if (-not $cell) { continue }
  $tab, $row, $col, $val = $cell -split "`t"
  $ws = $wb.Worksheets.Item($tab)
  $ws.Cells([int]$row, [int]$col).Value2 = $(if ($val) { $val } else { $null })
}
$wb.Save()
"ok"
"""


def set_date_excel(folder, st, n, value):
    """set_date for a spreadsheet that is open in Excel on Windows: write through Excel and save there."""
    if sys.platform != "win32":
        return False
    import subprocess
    cells = tick_cells(folder, st, n, value)
    one = lambda v: "" if v is None else v.strftime("%Y-%m-%d") if isinstance(v, datetime) else str(v).replace("\t", " ").replace("\n", " ")
    env = dict(os.environ, SEO_XL_PATH=str((folder / st["owners_file"]).resolve()),
               SEO_XL_CELLS="\n".join(f"{tab}\t{r}\t{c}\t{one(v)}" for tab, r, c, v in cells))
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", DATE_PS], env=env,
                           capture_output=True, text=True, timeout=60, creationflags=0x08000000)
        return r.stdout.strip().endswith("ok")
    except Exception:
        return False


def tick(folder, n, undo=False):
    folder = Path(folder)
    st = read_json(folder / STATE, {})
    if not any(t["n"] == n for t in st.get("tasks") or []):
        return {"error": f"no item {n}"}
    day = datetime.now().strftime("%Y-%m-%d")
    try:
        set_date(folder, st, n, "" if undo else day)
    except PermissionError:   # open in Excel (e.g. from a row link): write the date in the open workbook and save it there
        if not set_date_excel(folder, st, n, "" if undo else day):
            return {"error": f"'{st['owners_file']}' is open in Excel - close it and tick again"}
    key = next((task_key(t) for t in st["tasks"] if t["n"] == n), "")
    und = set(st.get("undone") or [])
    if undo:
        st["done"].pop(str(n), None)
        und.add(key)        # stays un-ticked on a rebuild even when the sheet says Done
    else:
        st["done"][str(n)] = day
        und.discard(key)
    st["undone"] = sorted(und)
    write_json(folder / STATE, st)
    return {"ok": True, "n": n, "done": not undo, "date": day}


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.h1, self.title, self.meta, self.links, self.text = [], "", "", set(), []
        self._in = None
        self._svg, self._got_title = 0, False   # only the document <title>, not <svg><title> icon labels (2026-12-28)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "svg":
            self._svg += 1
        elif tag == "title" and (self._svg or self._got_title):
            pass
        elif tag in ("h1", "title"):
            self._in = tag
            if tag == "h1":
                self.h1.append("")
        elif tag == "meta" and (a.get("name") or "").lower() == "description":
            self.meta = a.get("content") or ""
        elif tag == "a" and a.get("href"):
            self.links.add(a["href"].strip())

    def handle_endtag(self, tag):
        if tag == "svg" and self._svg:
            self._svg -= 1
        if tag == self._in:
            if tag == "title":
                self._got_title = True
            self._in = None

    def handle_data(self, d):
        if self._in == "h1":
            self.h1[-1] += d
        elif self._in == "title":
            self.title += d
        self.text.append(d)


def squash(s):
    return re.sub(r"\s+", " ", html.unescape(s or "")).strip().rstrip(".").strip().lower()


def fetch_url(url, follow=True):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
    try:
        r = opener.open(req, timeout=25)
        return r.status, r.headers, r.read(3_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers, ""


BLOCKED = (401, 403, 429, 503)


def verify_task(t, site):
    ex, res = t.get("expect") or {}, []
    if not ex:
        return {"status": "manual", "detail": ["Nothing in this item can be checked automatically - check it by eye"]}
    first = ex["redirects"][0][0] if "redirects" in ex and ex["redirects"] else t["page"]
    code0, _, body0 = fetch_url(first, follow="redirects" not in ex)
    if code0 in BLOCKED or "access denied" in body0[:3000].lower():
        return {"status": "blocked", "detail": [f"The site refused the automatic check ({code0}). Open the page and check it by hand."]}
    if "redirects" in ex:
        for a, b in ex["redirects"]:
            code, h, _ = fetch_url(a, follow=False)
            loc = (h.get("Location") if h else "") or ""
            # a homepage target has an empty path, and endswith("") is always true: compare the paths exactly then (2026-12-28)
            lp, bp = (re.sub(r"^https?://[^/]+", "", x).split("#")[0].rstrip("/").lower() for x in (loc, b))
            ok = code in (301, 308) and bool(loc) and (lp == bp if not bp else loc.rstrip("/").lower().endswith(bp))
            res.append((ok, f"{a} -> {code} {loc or ''}".strip()))
            time.sleep(0.5)
    else:
        # a fresh copy, not the site's cache: the user checks right after saving in the CMS (2026-12-24)
        code, _, body = fetch_url(t["page"] if ex.get("gone") else t["page"] + ("&" if "?" in t["page"] else "?") + f"seocheck={int(time.time())}")
        if ex.get("gone"):
            res.append((code in (404, 410), f"page answers {code} (want 404/410)"))
        else:
            p = Page()
            p.feed(body)
            if code != 200:
                res.append((False, f"page answers {code}"))
            if "h1" in ex:
                hs = [squash(h) for h in p.h1 if h.strip()]
                res.append((hs == [squash(ex["h1"])] or (squash(ex["h1"]) in hs and len(hs) == 1),
                            f"H1: {len(hs)} on the page ({'; '.join(hs[:3]) or 'none'})"))
            if "title" in ex:
                res.append((squash(p.title) == squash(ex["title"]), f"title: {p.title.strip()[:90]}"))
            if "meta" in ex:
                res.append((squash(p.meta) == squash(ex["meta"]), f"meta description: {p.meta.strip()[:90]}"))
            if "links" in ex:
                have = {re.sub(r"^https?://[^/]+", "", h).rstrip("/").lower() for h in p.links}
                miss = [u for u in ex["links"] if re.sub(r"^https?://[^/]+", "", u).rstrip("/").lower() not in have]
                res.append((not miss, f"links: {len(ex['links']) - len(miss)}/{len(ex['links'])} in the page source"
                            + (f" (missing e.g. {miss[0]})" if miss else "")))
            for s in ex.get("text") or []:
                res.append((squash(s) in squash(" ".join(p.text)), f"new copy ('{s[:50]}')"))
    ok = all(x for x, _ in res)
    return {"status": "pass" if ok else "fail", "detail": [("OK  " if x else "NO  ") + d for x, d in res]}


def verify(folder, only=None):
    folder = Path(folder)
    st = read_json(folder / STATE, {})
    when = datetime.now().strftime("%Y-%m-%d %H:%M")
    st.setdefault("verify", {})
    for t in st.get("tasks") or []:
        if only and t["n"] not in only:
            continue
        try:
            r = verify_task(t, site_url(st.get("site")))
        except Exception as e:   # a page that will not load is a fail, not a crash
            r = {"status": "fail", "detail": [f"NO  could not load the page ({type(e).__name__}: {str(e)[:100]})"]}
        if r["status"] == "blocked":   # the site refuses automatic checks: say it once, do not keep knocking
            for t2 in st.get("tasks") or []:
                if (not only or t2["n"] in only) and t2.get("expect"):
                    st["verify"][str(t2["n"])] = dict(r, at=when)
            break
        r["at"] = when
        st["verify"][str(t["n"])] = r
        time.sleep(1)
    write_json(folder / STATE, st)
    c = Counter(v["status"] for k, v in st["verify"].items() if not only or int(k) in only)
    return {"ok": True, "pass": c["pass"], "fail": c["fail"], "manual": c["manual"], "blocked": c["blocked"]}


FIELDS = {"h1": "Page heading (H1)", "title": "Page title", "meta": "Meta description", "text": "Page copy",
          "links": "Links on the page", "redirects": "Redirects", "gone": "Remove the page"}


def hand_check(folder, n, ok, note=""):
    """Sites that refuse the automatic check (user, 2026-12-10): the user looked at the live page and says it matches
    (or not yet). Saved like an automatic check, marked 'by you'."""
    folder = Path(folder)
    st = read_json(folder / STATE, {})
    if not any(t["n"] == n for t in st.get("tasks") or []):
        return {"error": f"no item {n}"}
    when = datetime.now().strftime("%Y-%m-%d %H:%M")
    st.setdefault("verify", {})[str(n)] = {
        "status": "pass" if ok else "fail", "by": "you", "at": when,
        "detail": ["Checked by you on the live page: " + ("it matches" if ok else "not live yet")] + ([note] if note else [])}
    write_json(folder / STATE, st)
    return {"ok": True, "n": n, "status": "pass" if ok else "fail"}


def platform_key(platform):
    """The platform's name in seo_rules.json (Apollo -> 'Team Velocity'), or the audit's own text."""
    pl = rules().get("platforms") or {}
    return _platform_match(pl, platform) or (platform or "").strip() or "Other"


def howto_for(platform):
    """'Where is it in the CMS' notes (user, 2026-12-10): {field: note} for this platform, shared by every dealer on it."""
    return dict((rules().get("howto") or {}).get(platform_key(platform)) or {})


def howto_set(platform, field, text):
    if field not in FIELDS:
        return {"error": f"unknown field {field}"}
    r = rules()
    key = platform_key(platform)
    h = r.setdefault("howto", {}).setdefault(key, {})
    text = re.sub(r"\s+", " ", str(text or "")).strip()[:300]
    if text:
        h[field] = text
    else:
        h.pop(field, None)
    write_json(RULES, r)
    return {"ok": True, "platform": key, "field": field, "text": text}


def remove(folder, root):
    """Remove an audit from the tracker (user, 2026-12-15): its folder moves to <root>\\_removed\\ - nothing is deleted,
    moving the folder back brings it back."""
    folder, root = Path(folder), Path(root)
    bin_ = root / "_removed"
    bin_.mkdir(parents=True, exist_ok=True)
    dst = bin_ / f"{folder.name} (removed {datetime.now():%Y-%m-%d %H%M})"
    try:
        shutil.move(str(folder), str(dst))
    except PermissionError:
        return {"error": f"A file in '{folder.name}' is open (Excel?) - close it and try again"}
    return {"ok": True, "name": folder.name, "moved_to": str(dst)}


def safe_name(s):
    return re.sub(r'[<>:"/\\|?*]+', "", s).strip().rstrip(".") or "SEO audit"


def sheet_id(link):
    m = re.search(r"/spreadsheets/d/([A-Za-z0-9_-]{20,})", link) or re.search(r"[?&]id=([A-Za-z0-9_-]{20,})", link)
    return m.group(1) if m else None


def place(data, link, name, root):
    """Save a downloaded audit as <root>\\<Client>\\<name> (original).xlsx and build it."""
    if not data.startswith(b"PK"):
        return {"error": "that download is not an Excel file"}
    root = Path(root)
    tmp = root / "_incoming"
    tmp.mkdir(parents=True, exist_ok=True)
    tf = tmp / "audit.xlsx"
    tf.write_bytes(data)
    meta, rows = load_audit(tf)
    if not rows:
        try:
            import openpyxl
            wb = openpyxl.load_workbook(tf, read_only=True)
            tabs = ", ".join(wb.sheetnames[:6])
            wb.close()
        except Exception:
            tabs = "?"
        return {"error": f"No SEO work found in this sheet (its tabs: {tabs}). Paste the link of ONE dealer's Technical SEO Audit "
                         "(a 'Suggested Action' column) or SEO handover workbook (tabs with URL / new values / Status columns)."}
    client = safe_name(meta_get(meta, *CLIENT_KEYS) or name or "SEO audit")
    sid = sheet_id(link) or ""
    folder = root / client
    st = read_json(folder / STATE, {})
    if folder.exists() and st and sid and sid not in st.get("link", ""):
        folder = root / f"{client} ({datetime.now():%Y-%m-%d})"   # a second, different audit for the same dealer
    folder.mkdir(parents=True, exist_ok=True)
    title = safe_name(name or f"Technical SEO Audit - {client}")
    dst = folder / f"{title} (original).xlsx"
    if dst.exists() and dst.read_bytes() != data:
        dst.rename(dst.with_name(f"{title} (original, replaced {datetime.now():%Y%m%d-%H%M}).xlsx"))
    shutil.move(str(tf), dst)
    st = read_json(folder / STATE, {})
    st.update({"link": link, "original": dst.name})
    write_json(folder / STATE, st)
    return build(folder)


def sheet_tabs(sid):
    """{tab title: gid} from a public sheet's htmlview page, or {} (2026-12-17)."""
    try:
        r = urllib.request.urlopen(urllib.request.Request(f"https://docs.google.com/spreadsheets/d/{sid}/htmlview",
                                                          headers={"User-Agent": UA}), timeout=30)
        t = r.read().decode("utf-8", "replace")
    except Exception:
        return {}
    out = {}
    for name, gid in re.findall(r'name:\s*"((?:[^"\\]|\\.)*)"[^{}]*?gid=(\d+)', t):
        try:
            name = json.loads('"' + name + '"')
        except ValueError:
            pass
        out.setdefault(html.unescape(name), int(gid))
    return out


def sync(folder):
    """Re-read the audit's Google Sheet (user, 2026-12-17: "Once I updated the google sheet make sure the tracker will also
    be updated"). The sheet is the source, read only: a changed sheet replaces the original copy and the audit is rebuilt -
    tracker ticks stay (build() carries them over) and rows marked Done in the sheet get ticked. Public sheets only."""
    folder = Path(folder)
    st = read_json(folder / STATE, {})
    sid = sheet_id(st.get("link") or "")
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    if not sid:
        return {"ok": False, "error": "this audit has no Google Sheets link"}
    if st.get("handmade"):
        return {"ok": False, "error": "this audit's files were made by hand - not synced"}

    def keep(**k):   # record the result of this sync in the state
        s = read_json(folder / STATE, {})
        s["sync"] = dict(s.get("sync") or {}, at=now, **k)
        write_json(folder / STATE, s)
        return s["sync"]
    try:
        r = urllib.request.urlopen(urllib.request.Request(f"https://docs.google.com/spreadsheets/d/{sid}/export?format=xlsx",
                                                          headers={"User-Agent": UA}), timeout=60)
        data = r.read()
    except Exception:
        data = b""
    if not data.startswith(b"PK"):
        keep(state="private")
        return {"ok": False, "private": True, "error": "the Google Sheet is private - set it to 'Anyone with the link can view'"}
    if not st.get("gids"):
        g = sheet_tabs(sid)
        if g:
            s = read_json(folder / STATE, {})
            s["gids"] = g
            write_json(folder / STATE, s)
    cur = folder / (st.get("original") or "")
    if st.get("original") and cur.is_file() and cur.read_bytes() == data:
        keep(state="same")
        return {"ok": True, "changed": False}
    # Google adds a fresh timestamp inside every export, so compare the cell values, not the bytes
    tmp = folder / "_sync.xlsx"
    tmp.write_bytes(data)
    try:
        same = cur.is_file() and load_audit(tmp) == load_audit(cur)
    except Exception:
        same = False
    if same:
        tmp.unlink(missing_ok=True)
        keep(state="same")
        return {"ok": True, "changed": False}
    name = st.get("original") or "SEO audit (original).xlsx"
    if cur.is_file():
        os.replace(cur, cur.with_name(cur.stem.replace(" (original)", "") + f" (original, replaced {datetime.now():%Y%m%d-%H%M%S}).xlsx"))
    os.replace(tmp, folder / name)
    for old in sorted(folder.glob("* (original, replaced *).xlsx"), key=lambda p: p.stat().st_mtime)[:-3]:
        old.unlink(missing_ok=True)   # keep the 3 newest replaced copies
    before = len((st.get("done") or {}))
    r = build(folder)
    if not r.get("ok"):
        keep(state="error", msg=str(r.get("error"))[:200])
        return r
    after = len(read_json(folder / STATE, {}).get("done") or {})
    keep(state="updated", changed_at=now)
    return {"ok": True, "changed": True, "tasks": r.get("tasks"), "newly_done": max(0, after - before)}


def fetch(link, root):
    sid = sheet_id(link)
    if not sid:
        return {"error": "that is not a Google Sheets link"}
    url = f"https://docs.google.com/spreadsheets/d/{sid}/export?format=xlsx"
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60)
        data, cd = r.read(), r.headers.get("Content-Disposition") or ""
    except Exception as e:
        return {"error": "not public", "private": True, "detail": str(e)[:150]}
    if not data.startswith(b"PK"):
        return {"error": "not public", "private": True}
    m = re.search(r"filename\*=UTF-8''([^;]+)", cd) or re.search(r'filename="([^"]+)"', cd)
    name = urllib.request.unquote(m.group(1)).rsplit(".", 1)[0] if m else ""
    return place(data, link, name, root)


def import_download(path, link, name, root):
    raw = Path(path).read_bytes()
    if raw.startswith(b"PK"):
        return place(raw, link, name, root)
    txt = raw.decode("utf-8", "replace")
    blobs = sorted(re.findall(r"[A-Za-z0-9+/=\\n]{2000,}", txt), key=len, reverse=True)
    for b in blobs:
        try:
            data = base64.b64decode(b.replace("\\n", ""), validate=False)
        except ValueError:
            continue
        if data.startswith(b"PK"):
            return place(data, link, name, root)
    return {"error": "no Excel file found in that download"}


def plain(h):
    """Worklist step HTML -> plain text, bold kept as \x01..\x02 (the tracker escapes everything else)."""
    import html as _h
    h = re.sub(r"<\s*(b|strong)\s*>", "\x01", str(h or ""), flags=re.I)
    h = re.sub(r"<\s*/\s*(b|strong)\s*>", "\x02", h, flags=re.I)
    return _h.unescape(re.sub(r"<[^>]+>", "", h)).strip()


def worklist_items(folder):
    """What to do for each checklist item (steps, paste-ready copy, check-first notes) from tasks.json (user, 2026-12-11)."""
    out = {}
    for t in read_json(Path(folder) / "tasks.json", []) or []:
        if isinstance(t, dict) and t.get("n") is not None:
            out[t["n"]] = {"steps": [plain(x) for x in t.get("steps") or []],
                           "snippets": [[str(l), str(c)] for l, c in (t.get("snippets") or [])],
                           "checks": [plain(x) for x in (t.get("checks") or []) + (t.get("notes") or [])],
                           "issues": sorted({str(r[0]) for r in t.get("rows") or [] if r})}
    return out


def list_audits(root):
    root = Path(root)
    res = []
    for st_p in sorted(root.glob(f"*/{STATE}")):
        st = read_json(st_p, {})
        if not st.get("tasks") and not st.get("counts"):
            continue
        folder = st_p.parent
        v = st.get("verify") or {}
        wl = worklist_items(folder)
        res.append({"folder": str(folder), "name": folder.name, "client": st.get("client"), "site": st.get("site"),
                    "platform": st.get("platform"), "vendor": st.get("vendor"), "crawl_date": st.get("crawl_date"),
                    "created": st.get("created"), "built": st.get("built"), "link": st.get("link"), "monday": st.get("monday"), "gids": st.get("gids") or {}, "sync": st.get("sync") or {},
                    "counts": st.get("counts"), "labels": st.get("labels"), "review": len(st.get("review") or []),
                    "done": st.get("done") or {}, "verify": v,
                    "tasks": [{"n": t["n"], "title": t["title"], "page": t["page"], "kind": t["kind"], "rows": len(t["rows"]), "rowlist": t["rows"],
                               "partial": t.get("partial"), "checkable": bool(t.get("expect")), "expect": t.get("expect") or {},
                               "todo": wl.get(t["n"]) or {}}
                              for t in st.get("tasks") or []],
                    "platform_key": platform_key(st.get("platform")), "howto": howto_for(st.get("platform")), "fields": FIELDS,
                    "files": {k: str(folder / f) for k, f in (("owners", st.get("owners_file")), ("original", st.get("original")),
                                                               ("worklist", "CMS Worklist.html"), ("checklist", "CMS Checklist.md"),
                                                               ("ticket", "Vendor Ticket.txt"), ("confirm", "Confirm First.md"))
                              if f and (folder / f).exists()}})
    res.sort(key=lambda a: a.get("created") or "", reverse=True)
    return {"ok": True, "root": str(root), "audits": res}


def set_meta(folder, gids=None, monday=None):
    """Save the Google Sheet tab ids ({tab title: sheetId}) and/or the monday link of an audit (2026-12-17)."""
    folder = Path(folder)
    st_p = folder / STATE
    if not st_p.is_file():
        return {"ok": False, "error": "no audit in that folder"}
    st = read_json(st_p, {})
    if gids:
        g = json.loads(gids) if isinstance(gids, str) else gids
        st["gids"] = {str(k): int(v) for k, v in g.items()}
    if monday:
        if not re.match(r"^https://[a-z0-9-]+\.monday\.com/", monday):
            return {"ok": False, "error": "not a monday.com link"}
        st["monday"] = monday
    write_json(st_p, st)
    return {"ok": True, "gids": len(st.get("gids") or {}), "monday": st.get("monday")}


def main(argv):
    if not argv:
        print(__doc__)
        return 1
    root = DEFAULT_ROOT
    if "--root" in argv:
        i = argv.index("--root")
        root = argv[i + 1]
        del argv[i:i + 2]
    try:
        sys.path.insert(0, str(HERE))
        import settings   # the tracker's settings: SEO folder
        root = root if "--root" in sys.argv else (settings.get("seo_root") or root)
    except Exception:
        pass
    cmd, args = argv[0], argv[1:]
    opt = lambda k: args[args.index(k) + 1] if k in args else ""
    if cmd == "fetch":
        r = fetch(args[0], root)
    elif cmd == "import":
        r = import_download(args[0], opt("--link"), opt("--name"), root)
    elif cmd == "build":
        r = build(args[0])
    elif cmd == "review":
        r = review(args[0])
    elif cmd == "tick":
        r = tick(args[0], int(args[1]), "--undo" in args)
    elif cmd == "verify":
        r = verify(args[0], [int(x) for x in args[1:] if x.isdigit()] or None)
    elif cmd == "list":
        r = list_audits(root)
    elif cmd == "sync":
        r = sync(args[0])
    elif cmd == "meta":
        r = set_meta(args[0], opt("--gids") or None, opt("--monday") or None)
    else:
        print(__doc__)
        return 1
    out(r)
    return 0 if r.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
