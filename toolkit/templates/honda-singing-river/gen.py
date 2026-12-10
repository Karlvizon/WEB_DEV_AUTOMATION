"""Build preview.html (2027 Honda Civic Hatchback, Singing River Honda) from page.src.css + page.js + the Figma (4:25).
All copy is read from figma/nodes.json word for word (bold runs from the text overrides); MLP content = the content doc
(tools/_work/content.md). Run: python tools/gen.py, then python tools/split_fields.py."""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ID = "{{ID}}"
IMG = "assets/webp/"
S = "https://www.singingriverhonda.com"
BRIEF = json.loads((ROOT / "brief.json").read_text(encoding="utf8"))["links"]
# brief link for Electrics is http://singingriverhonda.com (no www) - same page on the dealer's canonical https://www host (RULES 1)
BRIEF = {k: v.replace("http://singingriverhonda.com", "https://www.singingriverhonda.com") for k, v in BRIEF.items()}
L = {"inv": BRIEF["View Inventory"], "quote": BRIEF["Get A Quote"], "trade": BRIEF["Value Your Trade"], "fin": BRIEF["Get Pre-Approved"]}
BODY = {"Honda Sedans": "Honda Sedans", "Honda Hatchbacks": "Honda Hatchbacks", "Honda SUVs": "Honda SUVs",
        "Honda Crossovers": "Honda Crossovers", "Honda Minivans": "Honda Minivan", "Honda Trucks": "Honda Trucks",
        "Honda Electric Cars": "Honda Electrics", "Honda Hybrid Cars": "Honda Hybrids"}
LABEL = {"inv": "View Inventory", "quote": "Get A Quote", "trade": "Value Your Trade", "fin": "Get Pre-Approved"}
ENT = {"®": "&reg;", "™": "&trade;", "’": "&rsquo;", "‘": "&lsquo;", "—": "&mdash;", "–": "&ndash;", "“": "&ldquo;",
       "”": "&rdquo;", "\xa0": " ", "°": "&deg;"}
ARROW = ('<svg class="{{P}}-arr" viewBox="0 0 24 15" aria-hidden="true" focusable="false">'
         '<path d="M0 7.5H22.4M15.6 1L22.4 7.5L15.6 14" fill="none" stroke="currentColor" stroke-width="2.6"/></svg>')
ALTS = json.loads((ROOT / "tools/_work/alts.json").read_text(encoding="utf8"))
SLOTS = json.loads((ROOT / "tools/_work/slots.json").read_text())
BYNODE = {s["node"]: s["name"] for s in SLOTS}
SIZE = {s["name"]: ((248, 248) if s["icon"] else (min(s["w"], 1920), s["h"])) for s in SLOTS}
SIZE["{{P}}-hero-m"] = (1400, 700)
FIG = json.load(open(ROOT / "figma/nodes.json", encoding="utf8"))
DOC = FIG["nodes"]["4:25"]["document"]
COMP = {k: v["name"] for k, v in FIG["nodes"]["4:25"].get("components", {}).items()}
CSET = {k: FIG["nodes"]["4:25"].get("componentSets", {}).get(v.get("componentSetId"), {}).get("name", "") for k, v in FIG["nodes"]["4:25"].get("components", {}).items()}


def t(s):
    s = s.strip().replace("&", "&amp;").replace(" ", " ")
    s = re.sub(r"\s+", " ", s)
    for k, v in ENT.items():
        s = s.replace(k, v)
    assert all(ord(c) < 128 for c in s), s
    return s


def find(n, i):
    if n["id"] == i:
        return n
    for c in n.get("children", []):
        r = find(c, i)
        if r:
            return r


def vis(n):
    return n.get("visible", True) is not False


def texts(n):
    out = []
    def w(m):
        if not vis(m):
            return
        if m["type"] == "TEXT" and m["characters"].strip():
            out.append(m)
        for c in m.get("children", []):
            w(c)
    w(n)
    return out


def te(s):
    s = s.replace("&", "&amp;").replace(" ", " ")
    s = re.sub(r"\s+", " ", s)
    for k, v in ENT.items():
        s = s.replace(k, v)
    return s


def rich(m):
    """Text node -> HTML; override weight 700 over a lighter base -> <b>, override italic -> <i> (Figma styleOverrideTable)."""
    s, ov, tab = m["characters"].strip(), m.get("characterStyleOverrides") or [], m.get("styleOverrideTable") or {}
    lead = len(m["characters"]) - len(m["characters"].lstrip())
    base = m["style"].get("fontWeight", 400)
    def sty(i):
        i += lead
        k = str(ov[i]) if i < len(ov) else "0"
        o = tab.get(k, {})
        return (o.get("fontWeight", base) >= 700 and base < 700, bool(o.get("italic")) and not m["style"].get("italic"))
    def wrap(run, st):
        h = te(run)
        if st[1]:
            h = f"<i>{h}</i>"
        if st[0]:
            h = f"<b>{h}</b>"
        return h
    out, run, cur = "", "", None
    for i, ch in enumerate(s):
        st = sty(i)
        if st != cur and run:
            out += wrap(run, cur); run = ""
        cur = st; run += ch
    if run:
        out += wrap(run, cur)
    for tg in ("b", "i"):
        out = out.replace(f"<{tg}> ", f" <{tg}>").replace(f" </{tg}>", f"</{tg}> ")
    assert all(ord(c) < 128 for c in out), out
    return out.strip()


def nb(h):
    """Phones: no heading line may start or end with "and" (RULES 5) - glue "and" to both neighbours."""
    return re.sub(r"([A-Za-z-]+) and ([A-Za-z-]+)", r"\1&nbsp;and&nbsp;\2", h)


def orphan(h):
    """Phones: no lone last word in a section heading - glue the last two words (QA: one-word heading lines)."""
    w = h.rsplit(" ", 2)
    return h if len(w) < 3 else w[0] + " " + w[1] + "&nbsp;" + w[2]


def imgs(n):
    out = []
    def w(m):
        if not vis(m):
            return
        if m["id"] in BYNODE:
            out.append(BYNODE[m["id"]])
        for c in m.get("children", []):
            w(c)
    w(n)
    return out


def img(name, lazy=True, alt=None):
    a = t(ALTS.get(name, "")) if alt is None else alt
    return (f'<img src="{IMG}{name}.webp" alt="{a}"{" loading=\"lazy\"" if lazy else ""} '
            f'width="{SIZE[name][0]}" height="{SIZE[name][1]}">')


MOB = json.loads((ROOT / "tools/_work/mobile_sizes.json").read_text()) if (ROOT / "tools/_work/mobile_sizes.json").exists() else {}


def pic(cls, name, whole=True, r10=True, extra=""):
    inner = img(name)
    if name in MOB:   # phone file for photos wider than 2.5:1 (QA mobile zoom rule)
        inner = (f'<picture><source media="(max-width:768px)" srcset="{IMG}{name}-m.webp" width="{MOB[name][0]}" '
                 f'height="{MOB[name][1]}">{inner}</picture>')
    return (f'<div class="{{P}}-pic {cls}{" {{P}}-r10" if r10 else ""}"{" data-whole=\"1\"" if whole else ""}{extra}>'
            f'{inner}</div>')


def href(k):
    return (L[k] if k in L else BRIEF[k]).replace("&", "&amp;")


def btn(k):
    # one rest style for every button (the Figma's dark outlined button is the HOVER state - user rule)
    return f'<a class="{{P}}-btn" href="{href(k)}" target="_blank" rel="noopener">{LABEL[k]}</a>'


def cta(keys, top=False):
    return (f'<div class="{{P}}-cta{" {{P}}-cta--top" if top else ""}"><div class="{{P}}-cta__row">'
            + "".join(btn(k) for k in keys) + "</div></div>")


def vi(k):
    return f'<a class="{{P}}-vi" href="{href(k)}" target="_blank" rel="noopener">View Inventory{ARROW}</a>'


def comp(n):
    return COMP.get(n.get("componentId"), "")


def tx(n, cls="", h="h3", rule=False):
    tt = texts(n)
    r = '<span class="{{P}}-rule" aria-hidden="true"></span>' if rule else ""
    return (f'<div class="{{P}}-tx{(" " + cls) if cls else ""}"><{h} class="{{P}}-t">{rich(tt[0])}</{h}>{r}'
            + "".join(f'<p class="{{P}}-p">{rich(x)}</p>' for x in tt[1:]) + "</div>")


GAPS = {10, 14, 15, 18, 19, 22, 30}


def g(n):
    v = round(n.get("itemSpacing") or 0)
    return f" {{P}}-g{v}" if v in GAPS else ""


def card(n):
    c = comp(n)
    im = imgs(n)
    sh = " {{P}}-sh" if any(e.get("visible", True) for e in n.get("effects", [])) else ""
    if c == "Card / Highlight":
        return f'<div class="{{P}}-hl">{tx(n)}</div>'.replace('class="{{P}}-tx"', 'class="{{P}}-tx {{P}}-g10"')
    if c == "Card / Navy Horizontal":
        return f'<div class="{{P}}-nh {{P}}-wh">{pic("{{P}}-nh__img", im[0])}{tx(n, rule=True)}</div>'
    if c == "Card / Navy Horizontal Media":
        return f'<div class="{{P}}-nhm {{P}}-wh">{pic("{{P}}-nhm__img", im[0])}{tx(n)}</div>'
    if c == "Card / Image Top":
        return f'<div class="{{P}}-it">{pic("{{P}}-it__img", im[0])}{tx(n)}</div>'
    if c == "Card / Navy Vertical" or n["name"] in ("Frame 78", "Frame 79"):
        return f'<div class="{{P}}-nv {{P}}-wh{sh}">{pic("{{P}}-nv__img", im[0], r10=False)}<div class="{{P}}-nv__pn">{tx(n)}</div></div>'
    if c == "Card / Honda Sensing":
        return f'<div class="{{P}}-hs {{P}}-wh">{pic("{{P}}-hs__img", im[0], r10=False)}<div class="{{P}}-hs__pn">{tx(n)}</div></div>'
    if c == "Card / Outlined Row":
        return f'<div class="{{P}}-or">{pic("{{P}}-or__img", im[0])}<div class="{{P}}-or__pn">{tx(n)}</div></div>'
    if c == "Card / Gray Vertical":
        return f'<div class="{{P}}-gv">{pic("{{P}}-gv__img", im[0])}<div class="{{P}}-gv__pn">{tx(n)}</div></div>'
    if c == "Card / Cargo Row":
        return f'<div class="{{P}}-cr">{pic("{{P}}-cr__img", im[0])}<div class="{{P}}-cr__pn">{tx(n)}</div></div>'
    if c.startswith("Side=Image") and CSET.get(n.get("componentId")) == "Split Row 50/50":
        right = c.endswith("Right")
        p = pic("{{P}}-sr__img", im[0], r10=False); pn = f'<div class="{{P}}-sr__pn">{tx(n)}</div>'
        return f'<div class="{{P}}-sr{" {{P}}-sr--r" if right else ""}">' + (pn + p if right else p + pn) + "</div>"
    if c.startswith("Side=Image"):
        right = c.endswith("Right")
        p = pic("{{P}}-fr__img", im[0]); pn = f'<div class="{{P}}-fr__pn">{tx(n)}</div>'
        return f'<div class="{{P}}-fr{" {{P}}-fr--r" if right else ""}">' + (pn + p if right else p + pn) + "</div>"
    raise ValueError(f"unknown card {c} {n['id']}")


def header(n):
    tt = texts(n)
    return (f'<div class="{{P}}-head"><h2 class="{{P}}-h2">{orphan(nb(rich(tt[0])))}</h2><p class="{{P}}-intro">{rich(tt[1])}</p></div>'
            + pic("{{P}}-hdr__img", imgs(n)[0]))


def block(n):
    """A Figma frame inside a numbered section -> HTML (recursive)."""
    c = comp(n)
    if c == "Category Title":
        return f'<p class="{{P}}-k">{t(texts(n)[0]["characters"])}</p>'
    if c == "Subcategory Title":
        return f'<p class="{{P}}-pill">{t(texts(n)[0]["characters"])}</p>'
    if c == "Section Header":
        return f'<div class="{{P}}-col {{P}}-g15">{header(n)}</div>'
    if n["type"] == "INSTANCE":
        return card(n)
    kids = [k for k in n.get("children", []) if vis(k)]
    if n["name"] == "Row" or n.get("layoutMode") == "HORIZONTAL":
        two = " {{P}}-two" if len(kids) == 2 and comp(kids[0]) in ("Card / Image Top", "Card / Navy Horizontal", "Card / Navy Horizontal Media", "Card / Honda Sensing", "Card / Gray Vertical") else ""
        one = " {{P}}-one" if len(kids) == 1 else ""   # lone last card: same width as the others, centred (Figma)
        return f'<div class="{{P}}-row{g(n)}{two}{one}">' + "".join(block(k) for k in kids) + "</div>"
    if n["name"].startswith("Frame 7"):
        return card(n)
    return f'<div class="{{P}}-col{g(n)}">' + "".join(block(k) for k in kids) + "</div>"


def section(fid, cls=""):
    n = find(DOC, fid)
    kids = [k for k in n.get("children", []) if vis(k)]
    return f'<section class="{{P}}-b {{P}}-sec {{P}}-col{g(n)}{(" " + cls) if cls else ""}">' + "".join(block(k) for k in kids) + "</section>"


def legal():
    raw = find(DOC, "7:549")["characters"].replace("\r", "\n")
    res = []
    for p in raw.split("\n"):
        p = re.sub(r"\s+", " ", p).strip()
        if p and p not in res:          # word-for-word repeats (ACC, LKAS) listed once - QA rule, qa_sweep FIX
            res.append(p)
    # a paragraph whose every sentence is already inside another, longer paragraph is a repeat too (QA rule, Sentra 2026-12-08)
    def sents(p):
        return [x.strip() for x in re.split(r"(?<=[.+])\s+(?=[A-Z*])", p.lstrip("*")) if x.strip()]
    keep = []
    for p in res:
        if any(o != p and len(o) > len(p) and all(x in o for x in sents(p)) for o in res):
            print("legal: dropped repeat:", p[:70])
            continue
        keep.append(p)
    return keep


def seo():
    lines = [l.strip() for l in (ROOT / "tools/_work/content.md").read_text(encoding="utf8").split("\n") if l.strip()]
    title, rest = lines[0], lines[1:]
    html = f'<h2 class="{{P}}-seo__t">{t(title)}</h2>'
    item = None
    for l in rest:
        if l.endswith("?") or l.startswith("Introducing"):
            if item:
                html += item + "</div>"
            item = f'<div class="{{P}}-seo__item"><h3 class="{{P}}-seo__q">{t(l)}</h3>'
            first = True
            continue
        cls = "{{P}}-seo__a" if first and l.startswith("You can") and len(l) < 120 else "{{P}}-seo__p"
        item += f'<p class="{cls}">{t(l)}</p>'; first = False
    html += item + "</div>"
    return html.replace("Florence, AL", "Florence,&nbsp;AL")


def build():
    P = []; a = P.append
    tt = texts(find(DOC, "4:30"))
    a('<section class="{{P}}-hero"><div class="{{P}}-hero__media"><picture><source media="(max-width:1024px)" srcset="'
      f'{IMG}{{P}}-hero-m.webp" width="1400" height="700">{img("{{P}}-hero", lazy=False)}</picture></div>'
      '<div class="{{P}}-hero__box"><h1 class="{{P}}-hero__h1"><span class="{{P}}-hero__top"><span class="{{P}}-hero__yr">'
      f'{t(tt[0]["characters"])}</span> <span class="{{P}}-hero__nm">{t(tt[1]["characters"])}</span></span> '
      f'<span class="{{P}}-hero__lc">{t(tt[2]["characters"])}</span></h1>'
      f'<p class="{{P}}-hero__pr">{rich(tt[3])}</p></div></section>')
    a(cta(["inv", "quote", "trade", "fin"], top=True))
    # Discover carousel
    d = find(DOC, "12:589"); dt = texts(d)
    cards = []
    for i, cn in enumerate([k for k in find(DOC, "18:750")["children"] if vis(k)], 1):
        name = texts(cn)[0]["characters"]
        cards.append(f'<div class="{{P}}-dc"><div class="{{P}}-dc__img">{img(f"{{P}}-dsc-{i}")}</div>'
                     f'<div class="{{P}}-dc__tx"><div class="{{P}}-dc__hd"><div class="{{P}}-ic">{img(f"{{P}}-dsc-ic-{i}", alt="")}</div>'
                     f'<h3 class="{{P}}-dc__t">{t(name)}</h3></div>{vi(BODY[name])}</div></div>')
    nav = ('<div class="{{P}}-nav"><button type="button" class="{{P}}-arw {{P}}-arw-prev" aria-label="Previous">'
           '<svg viewBox="0 0 24 14" aria-hidden="true" focusable="false"><path d="M23 7H1.8M7.6 1L1.6 7L7.6 13" fill="none" stroke="currentColor" stroke-width="2"/></svg><span>Previous</span></button>'
           '<div class="{{P}}-dots" aria-hidden="true">' + "<span></span>" * len(cards) + '</div>'
           '<button type="button" class="{{P}}-arw {{P}}-arw-next" aria-label="Next"><span>Next</span>'
           '<svg viewBox="0 0 24 14" aria-hidden="true" focusable="false"><path d="M1 7H22.2M16.4 1L22.4 7L16.4 13" fill="none" stroke="currentColor" stroke-width="2"/></svg></button></div>')
    a('<section class="{{P}}-dsc"><div class="{{P}}-pic {{P}}-dsc__bg" data-texture="1">' + img("{{P}}-dsc-bg", alt="").replace("<img ", "<img data-texture=\"1\" ")
      + '</div><div class="{{P}}-dsc__in">'
      f'<h2 class="{{P}}-dsc__h">{t(dt[0]["characters"])}</h2><p class="{{P}}-dsc__sub">{t(dt[1]["characters"])}</p>'
      f'<div class="{{P}}-car" tabindex="0" aria-label="Honda body styles">{"".join(cards)}</div>{nav}</div></section>')
    # Tag
    tg = texts(find(DOC, "4:144"))
    a(f'<section class="{{P}}-tag {{P}}-sec"><h2 class="{{P}}-tag__h">{nb(rich(tg[0]))}</h2>'
      + pic("{{P}}-tag__img", "{{P}}-tag", r10=False)
      + f'<div class="{{P}}-tag__tx"><h3 class="{{P}}-t">{rich(tg[1])}</h3><p class="{{P}}-p">{rich(tg[2])}</p></div></section>')
    a(section("4:151"))
    a(section("4:167"))
    a(cta(["inv"]))
    a(section("5:155"))
    a(cta(["quote"]))
    a(section("6:299"))
    a(cta(["trade"]))
    a(section("6:390"))
    a(cta(["fin"]))
    # Gallery
    gal = find(DOC, "7:404"); rows = [k for k in gal["children"] if vis(k)]
    ZA = ' tabindex="0" role="button" aria-label="Zoom photo"'
    gh = pic("{{P}}-gal__big", BYNODE[rows[0]["id"]], whole=True, extra=ZA)
    for r in rows[1:]:
        gh += '<div class="{{P}}-row {{P}}-g10">' + "".join(pic("{{P}}-gal__cell", BYNODE[c["id"]], whole=False, extra=ZA) for c in r["children"]) + "</div>"
    a('<section class="{{P}}-b {{P}}-sec {{P}}-col {{P}}-g30 {{P}}-gal"><p class="{{P}}-k">' + t(texts(find(DOC, "7:402"))[0]["characters"]) + '</p>'
      f'<div class="{{P}}-col {{P}}-g10">{gh}</div>'
      '</section>')
    # Trims
    tr = find(DOC, "11:475")
    trims = []
    for i, tn in enumerate([n for n in [find(DOC, x) for x in ("7:427", "7:434", "7:442", "7:449")]], 1):
        nm, pr = texts(tn)
        trims.append(f'<div class="{{P}}-trim">{pic("{{P}}-trim__img", f"{{P}}-trim-{i}", r10=False)}<div class="{{P}}-trim__pn" data-joined="1">'
                     f'<h3 class="{{P}}-trim__n">{t(nm["characters"])}</h3><p class="{{P}}-trim__p">{rich(pr)}</p></div></div>')
    th = texts(find(DOC, "16:744"))[0]["characters"]
    a('<section class="{{P}}-b {{P}}-sec {{P}}-col {{P}}-g30"><p class="{{P}}-k">' + t(texts(find(DOC, "7:422"))[0]["characters"]) + "</p>"
      f'<h2 class="{{P}}-trims__h"><span>{t(th.replace(" Build & Price", ""))}</span> <span>Build &amp; Price</span></h2>'
      f'<div class="{{P}}-trims">{"".join(trims)}</div></section>')
    # Explore
    rows = []
    for i, fr in enumerate([find(DOC, x) for x in ("19:983", "19:993", "19:1003", "19:1013", "19:1023", "19:1033", "19:1043", "19:1053")], 1):
        tt2 = texts(fr); name = tt2[0]["characters"]
        rows.append(f'<div class="{{P}}-exp__r">{pic("{{P}}-exp__img", f"{{P}}-exp-{i}", r10=False)}'
                    f'<div class="{{P}}-ic {{P}}-exp__ic">{img(f"{{P}}-dsc-ic-{i}", alt="")}</div>'
                    f'<div class="{{P}}-exp__tx"><h3 class="{{P}}-exp__t">{t(name)}</h3><p class="{{P}}-exp__p">{rich(tt2[1])}</p></div>'
                    f'{vi(BODY[name])}</div>')
    a('<section class="{{P}}-exp {{P}}-sec"><h2 class="{{P}}-exp__h">Explore the New Honda Lineup</h2>'
      f'<div class="{{P}}-exp__list">{"".join(rows)}</div></section>')
    a(cta(["inv", "quote", "trade", "fin"]))
    a(f'<section class="{{P}}-b {{P}}-seo">{seo()}</section>')
    a('<section class="{{P}}-b {{P}}-legal">' + "".join(f"<p>{t(p)}</p>" for p in legal()) + "</section>")
    return "\n".join(P)


def css():
    src = (ROOT / "tools/page.src.css").read_text(encoding="utf8")
    src = re.sub(r"§(-?[0-9.]+)", r"calc(var(--px) * \1)", src).replace("#I", "#" + ID)
    out = []
    for line in src.split("\n"):
        if "{" in line and ":" in line.split("{", 1)[1]:
            sel, body = line.split("{", 1)
            body = re.sub(r"(?<!important);", " !important;", body)
            line = sel + "{" + body
        elif line and not line.startswith("@") and "{" not in line and line != "}" and ";" in line:
            line = re.sub(r"(?<!important);", " !important;", line)
        out.append(line)
    return "\n".join(out).rstrip("\n")


FONT = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Nunito+Sans:wght@400;600;700&amp;display=swap">'


def main():
    js = (ROOT / "tools/page.js").read_text(encoding="utf8").strip("\n")
    doc = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
           "<title>2027 Honda Civic Hatchback, Singing River Honda - preview</title>\n<style>html,body{margin:0;padding:0;}</style>\n</head>\n<body>\n"
           f'<div class="{ID}-page" id="{ID}">\n{FONT}\n<style>\n{css()}\n</style>\n<div class="{{P}}-wrap">\n{build()}\n</div>\n<script>\n{js}\n</script>\n</div>\n</body>\n</html>\n')
    assert all(ord(c) < 128 for c in doc)
    (ROOT / "preview.html").write_text(doc, encoding="utf8", newline="\n")
    print("preview.html", len(doc) // 1024, "KB")


if __name__ == "__main__":
    main()
