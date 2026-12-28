"""SEO audits tab - "Fix the code" (user, 2026-12-10): paste a page's CMS content block, get it back fixed for that audit item.

Content block only (the HTML in the CMS editor's code view) - never a whole page. The free script goes first; Claude is
called only for what the script cannot place (new content, link lists, a new H1 where there was none, copy edits).

    <audit folder>\\code\\<n>\\before.html   the code as pasted - never changed
    <audit folder>\\code\\<n>\\after.html    the fixed code (script, then Claude if needed)
    <audit folder>\\code\\<n>\\changes.md    one line per change, plain words
    <audit folder>\\code\\<n>\\fix.json      state for the tracker: who fixed it, CMS-field steps, check results
    <audit folder>\\code\\<n>\\compare.html  before/after: changes, checks, code diff, both versions rendered

    python -I seo_codefix.py prepare <folder> <n> <pasted code file>   free script; prints "claude": [what is left]
    python -I seo_codefix.py check <folder> <n>                        compare after.html with before.html + the audit
Each command prints one JSON line last.
"""
import difflib
import html
import json
import re
import sys
from collections import Counter
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import seo_audit  # noqa: E402

FIELD_STEP = re.compile(r"^(h1|meta title|meta description)\s*:", re.I)
H1_STEP = re.compile(r"^(add|change|rewrite|update|replace|fix) (an |the )?(h1|page heading)\b[^.]*\.?$"
                     r"|\b(remove|demote|change) (the |any )?(duplicate|second|extra|other|additional) h1", re.I)
H1_RE = re.compile(r"<h1\b([^>]*)>(.*?)</h1\s*>", re.I | re.S)
SKIP_RE = re.compile(r"<(script|style)\b.*?</\1\s*>|<!--.*?-->", re.I | re.S)
PAGE_RE = re.compile(r"<(html|head|body)\b", re.I)


def norm(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip().rstrip(".").casefold()


def plain_steps(steps):
    return [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip() for s in steps or []]


def item_dir(folder, n):
    return Path(folder) / "code" / str(int(n))


def task_detail(folder, n):
    """The audit item with its full steps and copy: tasks.json (written by build), else the state's short form."""
    folder = Path(folder)
    st = seo_audit.read_json(folder / seo_audit.STATE, {})
    short = next((t for t in st.get("tasks") or [] if t.get("n") == int(n)), None)
    if not short:
        return None
    full = next((t for t in seo_audit.read_json(folder / "tasks.json", []) if isinstance(t, dict) and t.get("n") == int(n)), {})
    t = dict(full, **{k: short[k] for k in ("n", "title", "page", "kind", "rows", "expect") if k in short})
    t["steps"] = plain_steps(full.get("steps") if isinstance(full.get("steps"), list) else [])
    t["snippets"] = [s for s in full.get("snippets") or [] if isinstance(s, list) and len(s) == 2]
    t["checks"] = full.get("checks") or []
    t["platform"], t["cms"], t["client"] = st.get("platform"), st.get("cms"), st.get("client")
    return t


def tabs_of(t):
    return " ".join(str(r[0]) for r in t.get("rows") or [] if r).lower()


def wants_one_h1(t):
    return bool((t.get("expect") or {}).get("h1")) or bool(re.search(r"multiple h1|duplicate h1|missing h1|h1 tag", tabs_of(t)))


def h1s(src):
    """H1 matches outside script/style/comments: list of (start, end, attrs, inner)."""
    skip = [(m.start(), m.end()) for m in SKIP_RE.finditer(src)]
    return [(m.start(), m.end(), m.group(1), m.group(2)) for m in H1_RE.finditer(src)
            if not any(a <= m.start() < b for a, b in skip)]


def set_h1_text(inner, text):
    """New inner HTML with the text swapped, or None when the markup is too mixed to do it safely (Claude does it)."""
    if not re.search(r"<", inner):
        lead, trail = re.match(r"^(\s*)", inner).group(1), re.search(r"(\s*)$", inner).group(1)
        return lead + html.escape(text, quote=False) + trail
    texts = [m for m in re.finditer(r">([^<]*)<", ">" + inner + "<") if m.group(1).strip()]
    if len(texts) == 1:   # one text node inside a span/strong: keep the wrapper
        m = texts[0]
        s, e = m.start(1) - 1, m.end(1) - 1
        return inner[:s] + html.escape(text, quote=False) + inner[e:]
    return None


# ------------------------------------------------------------------ free script
def script_fix(src, t):
    """(new code, changes, cms-field steps, what is left for Claude)."""
    ex = t.get("expect") or {}
    changes, manual, left = [], [], []
    out = src
    want = ex.get("h1")
    found = h1s(out)
    # an H1 that already reads right is the one to keep, wherever it is; only rewrite the first when none matches (2026-12-28)
    keep = next((i for i, h in enumerate(found) if want and norm(h[3]) == norm(want)), 0)
    if want:
        if not found:
            left.append(f'add the H1 "{want}" - there is no H1 in this block, so where it goes is a judgement call')
        elif norm(found[keep][3]) != norm(want):
            new_inner = set_h1_text(found[0][3], want)
            if new_inner is None:
                left.append(f'change the first H1 to "{want}" (its markup is mixed, so the script left it)')
            else:
                s, e, attrs, inner = found[0]
                out = out[:s] + f"<h1{attrs}>{new_inner}</h1>" + out[e:]
                old_text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", inner))).strip()
                changes.append(f'H1 changed from "{old_text}" to "{want}"')
    if wants_one_h1(t):
        found = h1s(out)
        for s, e, attrs, inner in reversed([h for i, h in enumerate(found) if i != keep]):
            out = out[:s] + f"<h2{attrs}>{inner}</h2>" + out[e:]
        if len(found) > 1:
            changes.append(f"{len(found) - 1} extra H1 changed to H2 (text and classes kept) - check its look in Compare")
    for key, label, pat, make in (
            ("title", "Meta title", r"<title\b[^>]*>.*?</title\s*>", lambda v: f"<title>{html.escape(v, quote=False)}</title>"),
            ("meta", "Meta description", r"<meta\b[^>]*\bname=[\"']description[\"'][^>]*>",
             lambda v: f'<meta name="description" content="{html.escape(v)}">')):
        v = ex.get(key)
        if not v:
            continue
        m = re.search(pat, out, re.I | re.S)
        if m:
            out = out[:m.start()] + make(v) + out[m.end():]
            changes.append(f"{label} set in the code")
        else:
            manual.append({"label": label, "value": v, "how": f"{label} is a page setting in {t.get('cms') or 'the CMS'}, not part of the content block - paste it there"})
    if ex.get("gone"):
        manual.append({"label": "Unpublish", "value": "", "how": "Unpublish this page in the CMS - no code change"})
    for lbl, code in t.get("snippets") or []:
        if lbl not in ("H1", "Meta title", "Meta description"):
            left.append(f"place the audit's '{lbl}' in the block")
    for s in t.get("steps") or []:
        if FIELD_STEP.match(s) or H1_STEP.search(s) or s.lower().startswith("unpublish"):
            continue
        if re.match(r"^(paste|add|use) .*\b(html below|content|links? below)\b", s, re.I) and t.get("snippets"):
            continue   # covered by the snippet line above
        left.append(s)
    if ex.get("links") and not any("link" in x.lower() for x in left):
        left.append("add the audit's links")
    if ex.get("text") and not any(lbl not in ("H1", "Meta title", "Meta description") for lbl, _ in t.get("snippets") or []):
        left += [f'the copy "{x}" must be on the page' for x in ex["text"] if norm(x) not in norm(out)]
    return out, changes, manual, list(dict.fromkeys(left))


def prepare(folder, n, code_file):
    folder = Path(folder)
    t = task_detail(folder, n)
    if not t:
        return {"error": f"item {n} is not in this audit"}
    src = Path(code_file).read_text(encoding="utf-8")
    if not src.strip():
        return {"error": "the pasted code is empty"}
    if PAGE_RE.search(src):
        return {"error": "this looks like a whole page (it has <html>, <head> or <body>) - paste only the content block from the CMS editor"}
    d = item_dir(folder, n)
    d.mkdir(parents=True, exist_ok=True)
    for old in ("after.html", "changes.md", "compare.html"):
        (d / old).unlink(missing_ok=True)
    (d / "before.html").write_text(src, encoding="utf-8", newline="")
    out, changes, manual, left = script_fix(src, t)
    (d / "after.html").write_text(out, encoding="utf-8", newline="")
    (d / "changes.md").write_text("".join(f"- {c}\n" for c in changes), encoding="utf-8")
    state = {"n": int(n), "title": t["title"], "page": t["page"], "at": datetime.now().strftime("%Y-%m-%d %H:%M"),
             "by": "claude" if left else "script", "status": "claude" if left else "ready",
             "script_changes": changes, "manual": manual, "claude": left, "checks": []}
    seo_audit.write_json(d / "fix.json", state)
    if not left:
        r = check(folder, n)
        state = r.get("state", state)
    return {"ok": True, "n": int(n), "by": state["by"], "claude": left, "changes": changes, "manual": manual,
            "checks": state.get("checks", []), "folder": str(d)}


# ------------------------------------------------------------------ check
class Tags(HTMLParser):
    KEEP = {"script": "src", "iframe": "src", "form": "action", "style": None, "img": "src", "a": "href", "input": "name",
            "select": "name", "textarea": "name", "video": "src", "source": "src", "link": "href", "button": None}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags, self.text, self._skip = Counter(), [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.KEEP:
            a = dict(attrs)
            key = self.KEEP[tag]
            self.tags[(tag, (a.get(key) or "").strip() if key else "")] += 1
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.text.append(data)


def parse(src):
    p = Tags()
    p.feed(src)
    p.close()
    return p.tags, re.sub(r"\s+", " ", " ".join(p.text)).strip()


def url_path(u):
    return re.sub(r"^https?://[^/]+", "", (u or "").strip()).split("#")[0].rstrip("/").lower() or "/"


def check(folder, n):
    folder = Path(folder)
    d = item_dir(folder, n)
    t = task_detail(folder, n)
    if not t or not (d / "before.html").is_file():
        return {"error": f"no pasted code for item {n}"}
    if not (d / "after.html").is_file():
        return {"error": "after.html is missing"}
    before = (d / "before.html").read_text(encoding="utf-8")
    after = (d / "after.html").read_text(encoding="utf-8")
    ex = t.get("expect") or {}
    res = []

    def add(lvl, msg):
        res.append({"lvl": lvl, "msg": msg})
    st0 = seo_audit.read_json(d / "fix.json", {})
    if after == before:
        if st0.get("manual") and not st0.get("claude"):
            add("ok", "No code change needed - this item is done in the CMS fields below")
        else:
            add("warn", "No change was made to the code")
    if PAGE_RE.search(after) and not PAGE_RE.search(before):
        add("fail", "The fixed code has <html>/<head>/<body> - it must stay a content block")
    tb, xb = parse(before)
    hb = h1s(before)
    if ex.get("h1") and hb:   # the old H1 text was meant to go: not "text taken out"
        xb = parse(before[:hb[0][0]] + "<h1>" + html.escape(ex["h1"]) + "</h1>" + before[hb[0][1]:])[1]
    ta, xa = parse(after)
    for (tag, key), c in sorted(tb.items()):
        lost = c - ta.get((tag, key), 0)
        if lost > 0:
            lvl = "warn" if tag in ("a", "img", "button") else "fail"
            add(lvl, f"Removed: {lost} <{tag}>{' ' + key[:90] if key else ''}")
    hs = h1s(after)
    if wants_one_h1(t):
        if len(hs) != 1:
            add("fail", f"The block has {len(hs)} H1 - it should have exactly one")
        else:
            add("ok", "Exactly one H1")
    if ex.get("h1"):
        if hs and norm(hs[0][3]) == norm(ex["h1"]):
            add("ok", f'H1 is "{ex["h1"]}"')
        else:
            add("fail", f'The H1 should be "{ex["h1"]}"')
    for x in ex.get("text") or []:
        add("ok" if norm(x) in norm(xa) else "fail", f'{"Has" if norm(x) in norm(xa) else "Missing"} the audit copy "{x}"')
    hrefs = {url_path(k) for (tag, k) in ta if tag == "a"}
    miss = [u for u in ex.get("links") or [] if url_path(u) not in hrefs]
    if ex.get("links"):
        add("fail" if miss else "ok", f"Missing {len(miss)} of the audit's links: " + ", ".join(miss[:6]) if miss
            else f"All {len(ex['links'])} audit links are in")
    if after.count("<!--") > before.count("<!--"):
        add("warn", "Comments were added - take them out before pasting (no comments in CMS code)")
    wb, wa = xb.split(), xa.split()
    gone = [" ".join(wb[i1:i2]) for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, wb, wa, autojunk=False).get_opcodes()
            if op in ("delete", "replace") and i2 - i1 >= 3]
    for g in gone[:5]:
        add("warn", f'Text taken out: "{g[:160]}{"..." if len(g) > 160 else ""}" - fine only if the audit asked for it')
    st = st0
    st.update({"checks": res, "status": "ready", "checked": datetime.now().strftime("%Y-%m-%d %H:%M"),
               "changes": [l[2:].strip() for l in (d / "changes.md").read_text(encoding="utf-8").splitlines() if l.startswith("- ")]
               if (d / "changes.md").is_file() else []})
    seo_audit.write_json(d / "fix.json", st)
    write_compare(d, t, before, after, st)
    return {"ok": True, "n": int(n), "fail": sum(r["lvl"] == "fail" for r in res), "warn": sum(r["lvl"] == "warn" for r in res),
            "checks": res, "state": st}


def lines(src):
    return re.sub(r">\s*<", ">\n<", src).splitlines()


def write_compare(d, t, before, after, st):
    col = {"ok": "#D1FADF", "warn": "#FEF0C7", "fail": "#FEE4E2"}
    diff = difflib.HtmlDiff(wrapcolumn=90).make_table(lines(before), lines(after), "Before (as pasted)", "After (fixed)",
                                                      context=True, numlines=2)
    frame = lambda s: f'<iframe sandbox="" srcdoc="{html.escape(s)}"></iframe>'
    o = [f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{html.escape(t['title'])} - code fix</title><style>"
         "body{font:14px/1.5 system-ui,Segoe UI,Arial,sans-serif;margin:0;background:#f4f5f7;color:#1d2430}main{padding:18px 24px}"
         "h1{font-size:20px;margin:0 0 4px}h2{font-size:16px;margin:22px 0 8px}.c{border-radius:6px;padding:4px 10px;margin:3px 0}"
         "table.diff{font:12px Consolas,monospace;background:#fff;border-collapse:collapse;width:100%}table.diff td{padding:1px 4px;vertical-align:top}"
         ".diff_add{background:#c9f7d4}.diff_chg{background:#fff1a8}.diff_sub{background:#ffd0d0}.diff_next{display:none}"
         ".two{display:grid;grid-template-columns:1fr 1fr;gap:12px}iframe{width:100%;height:600px;border:1px solid #ccd;background:#fff}"
         "</style></head><body><main>",
         f"<h1>{t['n']}. {html.escape(t['title'])}</h1><div><a href='{html.escape(t['page'])}' target='_blank'>{html.escape(t['page'])}</a>"
         f" · fixed by {'the free script' if st.get('by') == 'script' else 'the script + Claude'} · {html.escape(st.get('checked') or '')}</div>",
         "<h2>What changed</h2><ul>" + "".join(f"<li>{html.escape(c)}</li>" for c in st.get("changes") or []) + "</ul>"]
    if st.get("manual"):
        o.append("<h2>Do in the CMS fields</h2><ul>" + "".join(
            f"<li>{html.escape(m['how'])}{': <b>' + html.escape(m['value']) + '</b>' if m['value'] else ''}</li>" for m in st["manual"]) + "</ul>")
    o.append("<h2>Checks</h2>" + "".join(f"<div class='c' style='background:{col[r['lvl']]}'>{html.escape(r['msg'])}</div>" for r in st.get("checks") or []))
    o.append(f"<h2>Code changes</h2>{diff}<h2>How it looks (no site styles, scripts off)</h2><div class='two'><div><b>Before</b>{frame(before)}</div>"
             f"<div><b>After</b>{frame(after)}</div></div></main></body></html>")
    (d / "compare.html").write_text("\n".join(o), encoding="utf-8")


def get(folder, n):
    d = item_dir(folder, n)
    st = seo_audit.read_json(d / "fix.json", None)
    t = task_detail(folder, n)
    res = {"ok": True, "n": int(n), "task": t and {k: t.get(k) for k in ("n", "title", "page", "steps", "checks", "expect", "cms")}, "fix": st}
    if st and (d / "after.html").is_file():
        res["after"] = (d / "after.html").read_text(encoding="utf-8")
    return res


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 1
    cmd, folder, n = argv[0], argv[1], argv[2]
    if cmd == "prepare" and len(argv) > 3:
        r = prepare(folder, int(n), argv[3])
    elif cmd == "check":
        r = check(folder, int(n))
    else:
        print(__doc__)
        return 1
    print(json.dumps({k: v for k, v in r.items() if k != "state"}), flush=True)
    return 0 if r.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
