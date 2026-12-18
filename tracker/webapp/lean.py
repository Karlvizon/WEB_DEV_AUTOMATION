"""Leaner Claude runs, same quality (user, 2026-12-02: "we are consuming a lot of tokens" -> "do 1-3 just make sure that
the quality will not change").

Dec 1: five Start-queue builds re-read ~113M tokens. Each build ran up to 300-435k tokens of context per step because
(1) 25-55 screenshots were Read into the build conversation and stayed there for every later step, (2) REFRESH.md
(57 KB, mostly tracker change notes) was read in full - often twice, (3) qa_feedback.md (71 KB) was read in full,
including every other brand's and dealer's notes.

Before every fix / build / batch run the tracker now writes, next to dealer_lessons.md:
- webapp/BUILD.md        - the build rules of REFRESH.md, copied WORD FOR WORD from the blocks marked
                           <!-- build --> ... <!-- /build --> (one source: edit REFRESH.md, BUILD.md follows).
- webapp/qa_for_page.md  - qa_feedback.md for the pages of this run: General, Mobile and Recurring QA points in
                           full; City pages section when a city page is in the run; Brand / Dealer notes minus only
                           the entries that are clearly about ANOTHER brand or dealer (anything unsure is kept).
and lean_prompt() points the run at them and adds the image rule: visual checks go to a sub-agent that returns
text, so the images never sit in the build conversation.
"""
import re
from datetime import datetime
from pathlib import Path

APP = Path(__file__).resolve().parent
HERE = APP.parent
BUILD_MD = APP / "BUILD.md"
QA_MD = APP / "qa_for_page.md"

# brand words -> brand group (a page of one group keeps every note of that group)
BRANDS = {
    "toyota": "toyota", "lexus": "lexus", "hyundai": "hyundai", "genesis": "genesis", "kia": "kia",
    "buick": "gm", "gmc": "gm", "chevrolet": "chevy", "chevy": "chevy", "cadillac": "cadillac",
    "jeep": "cdjr", "ram": "cdjr", "chrysler": "cdjr", "dodge": "cdjr", "cdjr": "cdjr", "fiat": "cdjr",
    "ford": "ford", "lincoln": "lincoln", "honda": "honda", "acura": "acura", "nissan": "nissan", "infiniti": "infiniti",
    "subaru": "subaru", "mazda": "mazda", "audi": "audi", "bmw": "bmw", "mini": "bmw", "mercedes": "mercedes",
    "mercedes-benz": "mercedes", "volkswagen": "vw", "vw": "vw", "volvo": "volvo", "porsche": "porsche",
    "bentley": "bentley", "mitsubishi": "mitsubishi", "land rover": "jlr", "jaguar": "jlr",
}

TOKEN_RULES = (
    " TOKEN RULES (user 2026-12-02: same quality, fewer tokens). Every image you Read stays in this conversation and is "
    "re-sent on every later step, so: (1) NEVER Read a .png/.jpg/.webp yourself and never call the Figma get_screenshot "
    "tool yourself. Every visual check - the page vs the Figma (desktop 1920 and phone 390, section by section), the "
    "qa/final-mobile/390-*.png screenshots against the 'Mobile (Final Mobile Check)' rules, QA's revision screenshots in "
    "revisions/<id>/, before/after images, and what each photo shows (for alt text) - goes to a sub-agent (Agent tool, "
    "subagent_type general-purpose; do not pick a smaller model). Give it the exact image paths (page screenshots + the "
    "matching Figma images / Figma node ids), the rule files to apply (webapp/qa_for_page.md, plus the revision's "
    "checklist.md on a fix), and ask it to look at EVERY image as strictly as QA does and answer in text only: a numbered "
    "list of differences - section, viewport, what is wrong with numbers (px, colour, font, size, text) and the fix - or "
    "'none'. ALT TEXT (user 2026-12-17: thumbnails, not full photos): run "
    "`python -I \"D:/WORK FOLDER/_mlp-toolkit/tools/qa/alt_sheet.py\" \"<project folder>\"` - it puts every photo the page uses "
    "on numbered thumbnail sheets (qa/alt-sheets/alt-*.jpg, 12 per sheet) with qa/alt-sheets/index.txt (number, file, the "
    "alt text it has now). Start from the Figma layer names and the section copy; the alt sub-agent looks ONLY at those "
    "sheets (never the full-size photos) and answers one line per number. Re-run it after photos change. "
    "(2) AT MOST 2 VISUAL QA ROUNDS PER PAGE PER RUN (user 2026-12-17 - the costly builds did 3-5 rounds). Round 1 = the "
    "full check above (one desktop and one phone sub-agent). Fix from that list, re-shoot, and send ONE new sub-agent "
    "(round 2) that re-checks ONLY the sections that had differences and anything you changed. Round 2 is the last "
    "screenshot round: fix what it lists and check those fixes by measuring (qa_sweep.js, computed styles / sizes / "
    "positions in Edge, numbers in the note) - never a round 3, never a 'verify the last fixes' sub-agent. Anything that "
    "is still open goes into the tracker note as 'Open after 2 QA rounds: ...' (QA takes it from there). Never mark a "
    "page done on a fix that was neither re-checked in round 2 nor measured. (3) Read webapp/BUILD.md for the tracker build rules - do not read REFRESH.md. Read "
    "webapp/qa_for_page.md for the QA rules - do not read the whole {QA}; to ADD a lesson there, "
    "Grep for the right line or heading and Edit only that part (Read it with offset/limit if Edit needs it). (4) Read big "
    "files (figma/outline.txt, generated HTML, scripts over ~30 KB) in parts or Grep them for what you need.")


def _words(s):
    return set(re.findall(r"[a-z0-9][a-z0-9-]*", str(s).lower()))


def page_keys(items):
    """Brand groups + dealer names of the pages in this run."""
    groups, dealers = set(), set()
    for i in items:
        dealers.add(str(i.get("dealer") or "").lower())
        txt = f"{i.get('dealer', '')} {i.get('mlp', '')}".lower()
        for b, g in BRANDS.items():
            if re.search(r"(?<![a-z])" + re.escape(b) + r"(?![a-z])", txt):
                groups.add(g)
    return groups, dealers


def _about(lead, all_dealers):
    """(brand groups, dealer names) a note's bold lead names."""
    low = lead.lower()
    g = {grp for b, grp in BRANDS.items() if re.search(r"(?<![a-z])" + re.escape(b) + r"(?![a-z])", low)}
    d = {x for x in all_dealers if x and x in low}
    return g, d


def keep_note(bullet, groups, dealers, all_dealers):
    m = re.match(r"\s*-\s*\*\*(.+?)\*\*", bullet)
    if not m:
        return True                              # no bold lead = general note -> keep
    g, d = _about(m.group(1), all_dealers)
    if not g and not d:
        return True                              # names nobody -> general lesson filed here -> keep
    if g & groups or d & dealers:
        return True                              # about this page's brand or dealer
    return False                                 # clearly about another brand / dealer


def qa_for_page(qa_text, items, all_dealers, qa_path="qa_feedback.md"):
    groups, dealers = page_keys(items)
    city = any(i.get("type") == "City Page" for i in items)
    parts = re.split(r"(?m)^(?=## )", qa_text)
    out, dropped, index = [], 0, []
    line_of = lambda frag: qa_text[:qa_text.find(frag)].count("\n") + 1
    for p in parts:
        head = p.split("\n", 1)[0].lower()
        if head.startswith("## city pages") and not city:
            dropped += 1
            index.append(f"- line {line_of(p)}: {p.split(chr(10), 1)[0][3:]} (whole section)")
            continue
        if head.startswith("## brand notes") or head.startswith("## dealer notes"):
            # bullets can run over several lines: split on lines that start a new bullet
            lines, cur, kept = p.split("\n"), [], []
            title, body = lines[0], lines[1:]
            for ln in body:
                if re.match(r"- ", ln) and cur:
                    kept.append(cur)
                    cur = []
                cur.append(ln)
            if cur:
                kept.append(cur)
            keep = [b for b in kept if keep_note("\n".join(b), groups, dealers, all_dealers)]
            dropped += len(kept) - len(keep)
            for b in kept:
                if b not in keep:
                    m = re.match(r"\s*-\s*\*\*(.+?)\*\*", b[0])
                    index.append(f"- line {line_of(b[0])}: {(m.group(1) if m else b[0][:80]).strip()[:110]}")
            p = "\n".join([title] + [ln for b in keep for ln in b]) + "\n"
        out.append(p)
    pages = "; ".join(f"{i.get('dealer')} - {i.get('mlp')}" for i in items)
    head = (f"<!-- Made by the tracker {datetime.now():%Y-%m-%d %H:%M} for: {pages}. This is qa_feedback.md with General, "
            f"Mobile and Recurring points in full{', City pages' if city else ''}; Brand / Dealer notes about other "
            f"brands or dealers left out ({dropped} left out). New lessons go into the full qa_feedback.md. -->\n\n")
    tail = ("\n## Left out of this file (other brands / dealers) - in the full qa_feedback.md\n"
            "If one of these could apply to this page (same CMS, same kind of page), read that line of "
            f"{Path(qa_path).as_posix()} with offset/limit.\n"
            + "\n".join(index) + "\n") if index else ""
    return head + "".join(out).rstrip() + "\n" + tail


def build_md(refresh_text):
    blocks = re.findall(r"<!-- build -->\s*\n(.*?)<!-- /build -->", refresh_text, re.S)
    if not blocks:
        return None
    return ("# Build rules for Claude runs (from REFRESH.md)\n\n"
            "Copied word for word by the tracker from the parts of REFRESH.md marked for builds and revisions. The rest of "
            "REFRESH.md is the monday refresh routine and tracker change notes - not needed for a build.\n\n"
            + "\n".join(b.rstrip() + "\n" for b in blocks))


def write_run_files(items, qa_path, all_dealers):
    """Write BUILD.md and qa_for_page.md for the pages of this run. Returns True when both are ready."""
    ok = True
    try:
        b = build_md((HERE / "REFRESH.md").read_text(encoding="utf-8"))
        if b:
            BUILD_MD.write_text(b, encoding="utf-8")
        else:
            ok = False
    except OSError:
        ok = False
    try:
        QA_MD.write_text(qa_for_page(Path(qa_path).read_text(encoding="utf-8"), items, all_dealers, qa_path), encoding="utf-8")
    except OSError:
        ok = False
    return ok


def lean_prompt(prompt, qa_path=None):
    """Point a fix / build / batch prompt at the short files and add the image rule. qa_path = this PC's full QA
    rules file (the team copy keeps it in its own toolkit folder)."""
    p = prompt.replace("exactly as REFRESH.md", "exactly as webapp/BUILD.md").replace(
        "pages part of REFRESH.md", "pages part of webapp/BUILD.md")
    p = re.sub(r"rules in\s+(?:_mlp-toolkit|<toolkit>|toolkit)/qa_feedback\.md", "rules in webapp/qa_for_page.md", p)
    p = p.replace("decide by the QA rules", "decide by the QA rules (webapp/qa_for_page.md)")
    qa = Path(qa_path).as_posix() if qa_path else "qa_feedback.md (Settings > QA rules)"
    return p.rstrip() + TOKEN_RULES.replace("{QA}", qa)
