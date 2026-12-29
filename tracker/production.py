"""Production helpers (user, 2026-11-13: "build the Production features").

  python production.py pack "<project folder>"          -> upload steps in qa/upload-pack.txt (no to-post folder since 2026-12-02:
                                                           images from assets, paste files from cms-fields, note = ready-for-review.txt)
  python production.py triage "<revision.txt>"           -> checklist.md next to it: QA's points numbered + matched to known fixes
  python production.py dealer "<dealer name>"            -> what the dealer's last page used (fonts, CTA links, CDN, colours)
  python production.py intake "<saved monday updates json>" "<dealer>" "<mlp>"
                                                         -> new project folder + brief.json from the monday brief (+ dealer base)
Before/after images: node "<toolkit>/tools/qa/beforeafter.js" (see that file).
"""
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import date, datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parent))   # -I drops the script folder from sys.path
import settings  # noqa: E402  (tracker_config.json, Settings tab)
MLP_ROOT = Path(settings.get("mlp_root"))

# ---------------------------------------------------------------- revision triage
RULES = [  # (keywords, label) - QA points that came back before (qa_feedback.md); first match wins
    (("gradient",), "KNOWN: mobile photo fade into the panel, no edge strip (Gladiator/Durango fix)"),
    (("hero title", "hero"), "KNOWN: hero per Figma - sizes, gaps, rule reaching the end of the title"),
    (("upscale", "blurry", "pixelated", "low quality", "low-quality"), "KNOWN: image revision - upscale it on this PC with tools/local_upscale.py from the original file (never the A3 upscaler), new file name"),
    (("space above the mlp", "top margin", "left margin"), "KNOWN: MLP top margin = left margin"),
    (("title in the mlp", "missing title", "title of the mlp"), "KNOWN: MLP content title (h2, same size, bold)"),
    (("font style", "same font", "font size"), "KNOWN: disclaimer font/size = MLP content"),
    (("asterisk",), "KNOWN: asterisks only where a disclaimer backs them (add or remove)"),
    (("zoom-in", "zoom in"), "KNOWN: mobile zoom crop (-m) around the subject"),
    (("zoom out", "cut off", "cropped"), "KNOWN: show the whole vehicle (zoom out)"),
    (("reduce the spacing", "less space", "too far"), "KNOWN: tighten spacing (20px rhythm)"),
    (("add some space", "add more space", "more space", "add space"), "KNOWN: add 20px space"),
    (("three lines", "two lines", "one line", "fit within"), "KNOWN: line wrapping per Figma"),
    (("incorrect mlp content", "wrong content", "correct one"), "KNOWN: check the content doc (right model/dealer)"),
    (("duplicate", "twice", "repeated"), "KNOWN: remove the duplicate"),
    (("disclaimer",), "KNOWN: disclaimer wording/format"),
    (("link", "cta", "button"), "check: links/buttons (dealer's own site, new tab)"),
]


def split_points(text):
    t = re.sub(r"\s+", " ", text).strip()
    t = re.sub(r"^.*?revision from .*? at \d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}\S*\s*", "", t)
    t = re.sub(r"^Hello\s+@[^-]+-\s*", "", t, flags=re.I)
    t = re.sub(r"\s*(Thank you!?|Thanks!?)\s*(cc\s.*)?$", "", t, flags=re.I)
    ps = ""
    m = re.search(r"\bPS:\s*(.*)$", t)
    if m:
        ps, t = m.group(1).strip(), t[:m.start()].strip()
    parts = re.split(r"\s(?=\d{1,2}\.\s)", " " + t)
    pts = [re.sub(r"^\d{1,2}\.\s*", "", p).strip(" .") for p in parts if p.strip()]
    return pts, ps


def label(point):
    low = point.lower()
    for keys, lab in RULES:
        if any(k in low for k in keys):
            return lab
    return "NEW: not in the QA list yet - add it to qa_feedback.md after fixing"


def triage_text(text):
    pts, ps = split_points(text)
    return [(n, p, label(p)) for n, p in enumerate(pts, 1)], ps


def triage(rev_txt):
    rev_txt = Path(rev_txt)
    text = rev_txt.read_text(encoding="utf-8")
    items, ps = triage_text(text)
    shots = sorted(x.name for x in rev_txt.parent.glob("*.png"))
    head = text.splitlines()[0] if text else ""
    out = [f"# QA checklist - {head}", ""]
    for n, p, lab in items:
        out.append(f"- [ ] {n}. {p}\n      -> {lab}")
    if ps:
        out += ["", f"PS from QA: {ps}"]
    out += ["", "Screenshots (in QA's order): " + (", ".join(shots) or "none"),
            "Tick each point, then write what changed with: build_mlp_tracker.py --note <id> \"Revision #N done: ...\""]
    (rev_txt.parent / "checklist.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    return items


# ---------------------------------------------------------------- upload pack
def apollo_style():
    import importlib.util
    sp = importlib.util.spec_from_file_location("apollo_style", str(Path(settings.get("toolkit_root")) / "tools" / "apollo_style.py"))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _cms_is(proj, *names):
    """project.json "cms", else the tracker's platform for this folder / dealer (monday CMS list), starts with a name."""
    try:
        pj = json.load(open(proj / "project.json", encoding="utf-8"))
        if any(str(pj.get("cms") or "").lower().startswith(n) for n in names):
            return True
        dealer = pj.get("dealer")
    except (OSError, ValueError):
        dealer = None
    try:
        st = json.load(open(HERE / "tracker_state.json", encoding="utf-8"))
        for i in st.get("items", []):
            if (i.get("folder") and Path(i["folder"]) == proj) or (dealer and i.get("dealer") == dealer):
                if any(str(i.get("platform") or "").lower().startswith(n) for n in names):
                    return True
    except (OSError, ValueError):
        pass
    return False


def is_apollo(proj):
    """Apollo CMS page?"""
    return _cms_is(proj, "apollo")


def is_ddc(proj):
    """Dealer.com (DDC) CMS page?"""
    return _cms_is(proj, "ddc", "dealer.com", "dealercom")


# DDC: only ONE H1 (user, 2026-12-22: "When we are using DDC as CMS please make sure that it will only have 1 H1 make sure
# to have a script that will hide the other h1" - North Knox CDJR Transmission Service had our H1 + the DDC template's
# page-title H1). Our H1 gets data-mlp-h1; every other H1 on the live page is hidden at once by CSS, then turned into a
# hidden <div> (same attributes and text) so crawlers see one H1 too. Nothing happens if our H1 is not on the page.
ONE_H1_ID = "mlp-one-h1"
ONE_H1 = ("<style id=\"mlp-one-h1-css\">h1:not([data-mlp-h1]){display:none!important}</style>\n"
          "<script id=\"" + ONE_H1_ID + "\">\n"
          "(function () {\n"
          "  function fix() {\n"
          "    if (!document.querySelector('h1[data-mlp-h1]')) { return; }\n"
          "    var hs = document.querySelectorAll('h1:not([data-mlp-h1])');\n"
          "    for (var i = 0; i < hs.length; i++) {\n"
          "      var h = hs[i], d = document.createElement('div');\n"
          "      for (var k = 0; k < h.attributes.length; k++) { d.setAttribute(h.attributes[k].name, h.attributes[k].value); }\n"
          "      d.setAttribute('data-hidden-h1', '');\n"
          "      d.style.display = 'none';\n"
          "      d.innerHTML = h.innerHTML;\n"
          "      if (h.parentNode) { h.parentNode.replaceChild(d, h); }\n"
          "    }\n"
          "  }\n"
          "  if (document.readyState == 'loading') { document.addEventListener('DOMContentLoaded', fix); } else { fix(); }\n"
          "  window.addEventListener('load', fix);\n"
          "  if (window.MutationObserver) {\n"
          "    var mo = new MutationObserver(fix);\n"
          "    mo.observe(document.documentElement, { childList: true, subtree: true });\n"
          "    setTimeout(function () { mo.disconnect(); }, 15000);\n"
          "  }\n"
          "})();\n"
          "</script>")


def ddc_one_h1(html):
    """Paste-file HTML -> (new html, problem or None). Exactly one H1 of ours is required; it gets data-mlp-h1 and the
    ONE_H1 block goes at the end (replaced, never doubled, on every pack)."""
    html = re.sub(r"\s*<style id=\"mlp-one-h1-css\">.*?</style>\s*<script id=\"" + ONE_H1_ID + r"\">.*?</script>", "", html, flags=re.S)
    tags = re.findall(r"<h1\b[^>]*>", html, flags=re.I)
    if len(tags) != 1:
        return html, f"the page code has {len(tags)} H1 tags - it must have exactly 1 (DDC adds no H1 hiding until it does)"
    if "data-mlp-h1" not in tags[0]:
        html = html.replace(tags[0], tags[0][:-1].rstrip() + " data-mlp-h1>", 1)
    return html.rstrip() + "\n" + ONE_H1 + "\n", None


CODE_LABEL = {".html": "HTML", ".css": "CSS", ".js": "JS"}


def qa_asked_at(proj):
    """Time (epoch) of QA's newest revision comment: the first line of revisions/<id>/revision.txt, monday's UTC time. 0 = unknown."""
    out = [0.0]
    for f in (Path(proj) / "revisions").glob("*/revision.txt"):
        m = re.search(r"\bat (\d{4}-\d\d-\d\d \d\d:\d\d)", f.read_text(encoding="utf-8", errors="replace")[:300])
        if m:
            out.append(datetime.strptime(m.group(1), "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp())
    return max(out)


def _sha(f):
    return hashlib.sha1(Path(f).read_bytes()).hexdigest()


def new_images(files, base):
    """The images of this pack that are not in the CMS yet: a new name, or the same name with a changed picture."""
    try:
        old = json.loads((base / "_images.json").read_text(encoding="utf-8"))   # every page image of the pack QA reviewed
        return [f for f in files if old.get(f.name) != _sha(f)]
    except (OSError, ValueError):
        pass
    t = base / "_images.txt"      # packs before 2026-12-29: names only
    if not t.exists():
        return list(files)
    known, at = set(t.read_text(encoding="utf-8").split("\n")), t.stat().st_mtime
    return [f for f in files if f.name not in known or f.stat().st_mtime > at]


def not_live_yet(files, urls):
    """Of these new images that already have a CMS link: the ones whose live file is OLDER than the file here = the new picture was
    never uploaded (2027 Honda Pilot, 2026-12-29: 9 upscaled trims kept their names, the pack said "no new images", QA: "you missed
    to upscale"). No answer from the site = counted as not live, so nothing is hidden."""
    import urllib.request
    from concurrent.futures import ThreadPoolExecutor
    from email.utils import parsedate_to_datetime

    def old(f):
        try:
            q = urllib.request.Request(urls[f.name], method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(q, timeout=8) as a:
                return parsedate_to_datetime(a.headers["Last-Modified"]).timestamp() < f.stat().st_mtime
        except Exception:   # noqa: BLE001
            return True
    with ThreadPoolExecutor(6) as x:
        return [f for f, o in zip(files, x.map(old, files)) if o]


REV_DIR = "images-for-revision-"


def revision_folder(proj, base, files):
    """Image revision = one NEW folder with only the images to upload (user, 2026-12-29: "for the image revision always create a new
    folder for the image that needs to post in the cms so that I dont need to look for it"). Each QA round gets its own folder; packing
    the same round again refreshes that folder. The page's own copies stay in assets/. Returns the copies."""
    mark = base / "_image_folder.txt"
    name = mark.read_text(encoding="utf-8").strip() if mark.exists() else ""
    if not name.startswith(REV_DIR):
        if not files:
            return []
        stamp = REV_DIR + datetime.now().strftime("%Y-%m-%d")
        name, n = stamp, 2
        while (proj / name).exists():
            name, n = f"{stamp}-{n}", n + 1
        mark.write_text(name, encoding="utf-8")
    d = proj / name
    if d.is_dir():
        for f in d.iterdir():         # images of an earlier pack of this same round
            if f.is_file() and f.name not in {x.name for x in files}:
                f.unlink()
        if not files:
            if not any(d.iterdir()):
                d.rmdir()
            return []
    d.mkdir(exist_ok=True)
    return [Path(shutil.copy2(f, d / f.name)) for f in files]


def _keep_baseline(proj, last):
    """What is in the CMS now = the paste files of the pack QA reviewed. When a new revision folder appears, the last
    pack's paste files (qa/last-pack, or an old to-post/2-paste-into-cms) are kept in qa/cms-baseline/ (tagged with that
    revision), so later packs for the same revision compare against what is live, not against an unposted rebuild."""
    revs = sorted(d.name for d in (proj / "revisions").iterdir() if d.is_dir()) if (proj / "revisions").exists() else []
    if not revs:
        return None
    base = proj / "qa" / "cms-baseline"
    tag = base / "_revision.txt"
    # a second round on the same day keeps the same folder name (2027 Honda Pilot, 2026-12-29): QA's comment is newer than the tag
    newer = tag.exists() and qa_asked_at(proj) > tag.stat().st_mtime
    if tag.exists() and tag.read_text(encoding="utf-8").strip() == revs[-1] and not newer:
        return base
    if not last or not last.is_dir():
        return base if base.is_dir() else None   # older baseline is the best guess left
    if base.exists():
        shutil.rmtree(base)
    shutil.copytree(last, base)
    tag.write_text(revs[-1], encoding="utf-8")
    return base


def cms_changes(paste, base, images, checked=False):
    """Per CMS field: changed (+ lines) / no change / new, for the revision note (user, 2026-11-25: "put a description in
    the revision what to put in the CMS ... if you change the HTML indicate it")."""
    import difflib
    rows = []
    known = set() if checked else set((base / "_images.txt").read_text(encoding="utf-8").split("\n")) if base and (base / "_images.txt").exists() else None
    n_images = len([n for n in images if n not in known]) if known is not None else len(images)
    for f in sorted(paste.glob("*.*"), key=lambda f: ({".html": 0, ".css": 1, ".js": 2}.get(f.suffix.lower(), 3), f.name)):
        lab = CODE_LABEL.get(f.suffix.lower()) or f.stem.replace("-", " ").capitalize().replace("url", "URL")
        o = base / f.name if base else None
        if not o or not o.exists():
            rows.append({"file": f.name, "label": lab, "state": "new" if base else "paste"})
            continue
        a, b = o.read_text(encoding="utf-8", errors="replace").splitlines(), f.read_text(encoding="utf-8", errors="replace").splitlines()
        if a == b:
            rows.append({"file": f.name, "label": lab, "state": "same"})
        else:
            n = sum(1 for l in difflib.unified_diff(a, b, lineterm="", n=0) if l[:1] in "+-" and not l.startswith(("+++", "---")))
            rows.append({"file": f.name, "label": lab, "state": "changed", "lines": n})
    parts = [f"{r['label']} changed ({r['lines']} line{'s' if r['lines'] != 1 else ''}) - paste it" if r["state"] == "changed"
             else f"{r['label']} new - paste it" if r["state"] == "new" else f"{r['label']} no change - skip"
             for r in rows if r["state"] != "paste"]
    parts.append(f"{n_images} new image{'s' if n_images != 1 else ''} to upload" if n_images else "no new images")
    line = ("CMS: " + " | ".join(parts)) if base else ""
    if base and not any(r["state"] in ("changed", "new") for r in rows):
        line += " (nothing to paste)"
    return {"revision": bool(base), "fields": rows, "images": n_images, "line": line}


def stale_paste(proj):
    """Paste files (cms-fields/*.html) older than preview.html = a change that is only in the preview (user, 2026-12-11:
    a Do chat fixed the GLA in preview.html only - "did you fix the part that it only fix the preview?")."""
    proj = Path(proj)
    pv, cf = proj / "preview.html", sorted((proj / "cms-fields").glob("*.html"))
    return bool(pv.exists() and cf and pv.stat().st_mtime > max(f.stat().st_mtime for f in cf) + 2)


def sync_paste(proj):
    """Rebuild the paste files from preview.html (the source) when they are older, with the project's own
    tools/split_fields.py. Returns a line for the pack output, or "" when nothing was needed."""
    proj = Path(proj)
    if not stale_paste(proj):
        return ""
    tool = proj / "tools" / "split_fields.py"
    if not tool.exists():
        return "WARNING: preview.html is newer than cms-fields/ and this project has no tools/split_fields.py - rebuild the paste file before posting"
    import subprocess
    r = subprocess.run([sys.executable, "-I", str(tool)], cwd=str(proj), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode or stale_paste(proj):
        return "WARNING: rebuilding the paste file from preview.html failed - do not post until it is fixed: " + (r.stderr or r.stdout).strip()[-300:]
    return "Paste file rebuilt from preview.html (it was older than the preview)"


def pack(project):
    """Upload steps for a built / fixed page - WITHOUT a to-post folder (user, 2026-12-02: "you dont need to create a folder
    to post since all the file needed is already on the assets. remove that"). Everything is posted from the project:
    images from assets/webp (Apollo: JPEG copies in assets/jpg), paste files from cms-fields/, the monday note from
    ready-for-review.txt, before/after images from before-after/. Writes qa/upload-pack.json (read by the tracker's post
    card) + qa/upload-pack.txt (the steps), and keeps a text-only snapshot of the paste files in qa/last-pack/ for the
    "what to change in the CMS" line of the next revision."""
    proj = Path(project)
    qa = proj / "qa"
    qa.mkdir(exist_ok=True)
    synced = sync_paste(proj)   # the pack must never describe an old paste file (2026-12-11)
    if synced:
        print(synced)
    last = qa / "last-pack"
    old_topost = proj / "to-post"
    if not last.is_dir() and (old_topost / "2-paste-into-cms").is_dir():   # first pack since 2026-12-02: carry the old pack over
        shutil.copytree(old_topost / "2-paste-into-cms", last)
        imgs = sorted(f.name for f in (old_topost / "1-upload-images").rglob("*") if f.is_file()) if (old_topost / "1-upload-images").is_dir() else []
        (last / "_images.txt").write_text("\n".join(imgs), encoding="utf-8")
    base = _keep_baseline(proj, last)
    listed = None
    tu = proj / "to-upload.txt"
    if tu.exists():
        listed = [l.strip() for l in tu.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    webp = proj / "assets" / "webp"
    files = [webp / n for n in listed] if listed is not None else sorted(webp.glob("*.webp"))
    files = [f for f in files if f.exists()]
    apollo = is_apollo(proj)
    ap = apollo_style() if apollo else None
    jpeg_warn, upload = [], []
    if apollo:   # Apollo rule (user, 2026-11-20): images must be JPEG - made next to the webp files, in assets/jpg
        bgs = ap.jpeg_bg(proj)
        jd = proj / "assets" / "jpg"
        jd.mkdir(parents=True, exist_ok=True)
        for f in files:
            dst = jd / ap.jpeg_name(f.name)
            w = ap.to_jpeg(f, dst, bgs.get(f.name, bgs.get("*")))
            if w:
                jpeg_warn.append(w)
            upload.append(dst)
    else:
        upload = files
    cms = proj / "cms-fields"
    fields = sorted(cms.glob("*.*")) if cms.exists() else []
    if apollo:   # Apollo rules (user, 2026-11-20): image names -> .jpg, and the style inside a <script> (no bare <style>)
        for f in cms.glob("*.html"):
            t = f.read_text(encoding="utf-8")
            w = ap.wrap(ap.jpeg_html(t))
            if ap.has_bare_style(w) or ap.non_jpeg_refs(w):
                raise SystemExit(f"Apollo check failed in {f.name}: bare <style> or not-JPEG image {ap.non_jpeg_refs(w)[:5]}")
            if w != t:
                f.write_text(w, encoding="utf-8")
    ddc = is_ddc(proj)
    h1_warn = []
    if ddc:   # only ONE H1 on the live DDC page (2026-12-22): tag ours, hide the template's
        for f in cms.glob("*.html"):
            t = f.read_text(encoding="utf-8")
            w, problem = ddc_one_h1(t)
            if problem:
                h1_warn.append(f"{f.name}: {problem}")
                print("WARNING DDC H1:", f.name, problem)
            if w != t:
                f.write_text(w, encoding="utf-8")
    # DDC image links (2026-12-10, ddc_links.py): project.json cdn_urls = file -> the link DDC gave it. Put them into the
    # paste files on every pack (a re-export never loses them); images already on DDC drop out of the upload steps.
    ddc_left, ddc_on, same_name = [], False, []
    import ddc_links
    try:   # project.json, or image-links.json in an older project without one
        pjd = json.load(open(ddc_links.store(proj), encoding="utf-8"))
    except (OSError, ValueError):
        pjd = {}
    if pjd.get("cdn_urls"):
        ddc_on = True
        ddc_left = ddc_links.apply(proj)
        linked = [f for f in upload if f.name in pjd["cdn_urls"] and f.name not in ddc_left]
        same_name = not_live_yet(linked, pjd["cdn_urls"]) if base and listed else []   # revision: the names Claude listed as new
        upload = [f for f in upload if f not in linked or f in same_name]
    page_images = sorted((proj / "assets" / ("jpg" if apollo else "webp")).glob("*.*"))
    if base:   # QA revision: only the new images, in their own folder
        keep = {f.name for f in new_images(upload, base)} | {f.name for f in same_name}
        upload = revision_folder(proj, base, [f for f in upload if f.name in keep])
    note = proj / "ready-for-review.txt"
    ba = proj / "before-after"
    code = [f for f in fields if f.suffix in (".html", ".css", ".js")]   # page-url.txt etc. are not CMS fields
    one_file = len(code) == 1
    rel = lambda p: p.relative_to(proj).as_posix()
    batches = [[rel(f) for f in upload[k:k + 8]] for k in range(0, len(upload), 8)]
    img_dir = ("assets/jpg" if apollo else "assets/webp") if not (base and upload) else upload[0].parent.name
    steps = [f"UPLOAD STEPS - {proj.name}  ({datetime.now():%Y-%m-%d %H:%M})",
             f"The images to upload are in the folder {img_dir} - everything in it, nothing else. The rest is in this project folder." if base and upload
             else "Everything is in this project folder - there is no separate upload folder.", ""]
    if upload:
        steps.append(f"1. Upload {len(upload)} image{'s' if len(upload) != 1 else ''} from {img_dir}"
                     + (f", up to 8 at a time ({len(batches)} batches):" if len(batches) > 1 else ":"))
        for n, b in enumerate(batches, 1):
            steps.append(f"   batch {n}: " + ", ".join(Path(x).name for x in b))
        steps.append("   If one fails: delete the half-made entry in the media library first, upload it alone, then tell Claude.")
    else:
        steps.append("1. No new images to upload." + (" The images are already on the CMS - their links are in the code." if ddc_on else ""))
    if same_name:
        w = (f"{len(same_name)} new image(s) have the same name as an older picture that is still live: " + ", ".join(f.name for f in same_name[:12])
             + ". The page would keep showing the old ones - save them under NEW file names, use those in the page and in to-upload.txt, then pack again.")
        steps.append("   CHECK: " + w)
        print("WARNING", w)
    if ddc_on and ddc_left:
        steps.append(f"   {len(ddc_left)} image(s) still have no CMS link: {', '.join(ddc_left[:12])} - upload them, then use"
                     " Image links in the tracker so they go into the code.")
    if one_file:
        steps.append(f"2. Paste cms-fields/{code[0].name} into the page (Text/HTML view).")
        if base and any((base / n).exists() for n in (code[0].stem + ".js", code[0].stem + ".css")):
            # page first posted as 3 fields, now ONE file (user, 2026-12-07: "always do a 1 file not 3 file separately in all the CMS")
            steps.append("   This page was posted as 3 fields before: the JS now runs from this file, so replace the JS field with"
                         " (function () { return; })(); - leave the CSS field as it is (Dealer Inspire does not output it).")
    elif code:
        steps.append("2. Paste the 3 fields from cms-fields: " + ", ".join(f.name for f in code) + " (HTML into HTML, CSS into CSS, JS into JS).")
    if (cms / "page-url.txt").exists():
        steps.append("   Page URL (page settings): " + (cms / "page-url.txt").read_text(encoding="utf-8").strip())
    revs = sorted((d.name for d in (proj / "revisions").iterdir() if d.is_dir()), reverse=True) if (proj / "revisions").exists() else []
    newest_day = revs[0][:10] if revs else ""
    mobile_rev = any(r.startswith(newest_day) and r.endswith("Final-Mobile-Check") for r in revs)   # Final mobile check (2026-11-16)
    if note.exists():
        where = "Final MLP and Final Mobile Check subitems" if mobile_rev else "Final MLP subitem"
        try:   # Final MLP already approved, only the Final Mobile Check is open (2026-11-16)
            st = json.load(open(HERE / "tracker_state.json", encoding="utf-8"))
            if any(i.get("mobile_only") and Path(i.get("folder") or "-") == proj for i in st.get("items", [])):
                where = "Final Mobile Check subitem (the Final MLP is already approved)"
        except (OSError, ValueError):
            pass
        steps.append(f"3. Post ready-for-review.txt as the update on the {where}" + (" and attach the images in before-after." if ba.exists() else "."))
    steps.append("4. Set monday to Waiting for Review.")
    if apollo:
        steps.insert(1, "Apollo: upload the JPEG (.jpg) images from assets/jpg; the style is inside a <script> - paste the fields as they are.")
        steps += [""] + ["CHECK: " + w for w in jpeg_warn]
        for w in jpeg_warn:
            print("WARNING", w)
    if ddc:
        steps.insert(1, "DDC: the code hides the template's own page-title H1, so the live page has only our H1"
                        + (" - NOT added: " + "; ".join(h1_warn) + ". Fix the H1s and pack again before posting." if h1_warn else "."))
    ch = cms_changes(cms, base, [Path(x).name for b in batches for x in b], checked=bool(base))
    if ch["line"]:
        steps[1:1] = ["", "WHAT TO CHANGE IN THE CMS (this revision vs the version QA reviewed):", "  " + ch["line"], ""]
        print(ch["line"])
    text = "\n".join(steps) + "\n"
    (qa / "upload-pack.txt").write_text(text, encoding="utf-8")
    info = {"made": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "images": [x for b in batches for x in b], "batches": batches,
            "paste_dir": "cms-fields", "note": "ready-for-review.txt" if note.exists() else None,
            "before_after": "before-after" if ba.exists() else None, "cms_changes": ch, "steps": text, "apollo": apollo}
    (qa / "upload-pack.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    # snapshot of what was just packed (text files only) = "what QA will review" for the next revision's CMS line
    if last.exists():
        shutil.rmtree(last)
    last.mkdir(parents=True)
    for f in fields:
        shutil.copy2(f, last / f.name)
    was = (base / "_images.txt").read_text(encoding="utf-8").split("\n") if base and (base / "_images.txt").exists() else []
    (last / "_images.txt").write_text("\n".join(dict.fromkeys([n for n in was if n] + [Path(x).name for b in batches for x in b])), encoding="utf-8")
    (last / "_images.json").write_text(json.dumps({f.name: _sha(f) for f in page_images}, indent=0), encoding="utf-8")
    if old_topost.is_dir():   # the old separate upload folder is not used any more
        shutil.rmtree(old_topost, ignore_errors=True)
    return proj, len(upload), one_file


# ---------------------------------------------------------------- dealer base
CTA = ("View Inventory", "Get A Quote", "Get a Quote", "Value Your Trade", "Get Pre-Approved", "Get Pre-Qualified", "Schedule Service", "Order Parts")


def _read_folders():
    """project_folders.json, or None with a clear message when it is broken (2026-12-28: never a crash, never overwritten)."""
    try:
        cfg = json.load(open(HERE / "project_folders.json", encoding="utf-8"))
        if not isinstance(cfg.get("projects"), list):
            raise ValueError("no projects list")
        return cfg
    except (OSError, ValueError, AttributeError) as e:
        print(f"! project_folders.json could not be read ({type(e).__name__}: {str(e)[:120]}) - left unchanged", file=sys.stderr)
        return None


def _write_folders(cfg):
    """project_folders.json in one step: own temp file (pid) + os.replace, retried while Windows has it open (2026-12-28)."""
    import time
    pf = HERE / "project_folders.json"
    tmp = Path(f"{pf}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=1)
    for n in range(10):
        try:
            os.replace(tmp, pf)
            return
        except PermissionError:
            if n == 9:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.3)


def dealer_base(dealer):
    cfg = _read_folders()
    if cfg is None:
        return None
    cands = [Path(e["folder"]) for e in cfg["projects"] if e["dealer"].lower() == dealer.lower() and Path(e["folder"]).exists()]
    # an empty cms-fields folder (made before its first file) has no newest file: skip it (2026-12-28, max() raised ValueError)
    cands = [c for c in cands if (c / "cms-fields").exists() and any((c / "cms-fields").glob("*.*"))]
    if not cands:
        return None
    best = max(cands, key=lambda c: max((f.stat().st_mtime for f in (c / "cms-fields").glob("*.*")), default=0))
    html = "\n".join(f.read_text(encoding="utf-8", errors="ignore") for f in (best / "cms-fields").glob("*.html"))
    css = "\n".join(f.read_text(encoding="utf-8", errors="ignore") for f in (best / "cms-fields").glob("*.css")) or html
    fonts = re.findall(r"family=([A-Za-z+]+)", html)
    if not fonts:   # one-file pages: take the font-family names used in the CSS
        fonts = [f for f in re.findall(r"""font-family:\s*["']?([A-Za-z][A-Za-z0-9 ]+)""", css) if f.lower() not in ("inherit", "arial", "helvetica", "sans-serif") and not f.startswith("var")]
    links = {}
    for href, txt in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, re.S):
        t = re.sub(r"<[^>]+>|&[a-z]+;|\s+", " ", txt).strip()
        for c in CTA:
            if t.lower().startswith(c.lower()) and c.title() not in links:
                links[c.title()] = href.replace("&amp;", "&")
    cdn = re.findall(r"(https://[^\"')\s]+/uploads/\d{4}/\d{2}/)", html)
    colours = re.findall(r"--[\w-]+:\s*(#[0-9a-fA-F]{3,6})", css)
    base = {"dealer": dealer, "from_project": str(best), "fonts": sorted(set(f.replace("+", " ") for f in fonts)),
            "cta_links": links, "cdn": cdn[0] if cdn else None, "colours": list(dict.fromkeys(colours))[:8],
            "platform_files": len(list((best / "cms-fields").glob("*.*")))}
    return base


# ---------------------------------------------------------------- intake
def parse_brief(updates):
    """updates: monday updates (with HTML body), any order. Reads the build brief (the post with a Figma link):
    only VISIBLE links count - briefs carry hidden, empty <a> leftovers from editing (Durango's pointed to the Cherokee Figma)."""
    brief = {"figma": None, "content_doc": None, "landing_url": None, "links": {}, "meta_title": None, "meta_description": None,
             "warnings": [], "source_update": None}
    vis = lambda h: [(a, re.sub(r"<[^>]+>|\ufeff|\s+", " ", t).strip()) for a, t in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', h, re.S)
                     if re.sub(r"<[^>]+>|\ufeff|\s", "", t)]
    for u in sorted(updates, key=lambda x: x.get("created_at") or ""):
        body = (u.get("body") or "").replace("&amp;", "&")
        if "figma.com" not in body or brief["figma"]:
            continue
        brief["source_update"] = u.get("id")
        blocks = re.split(r"</p>|<br\s*/?>", body)
        for k, b in enumerate(blocks):
            text = re.sub(r"<[^>]+>|\ufeff", " ", b)
            text = re.sub(r"\s+", " ", text).strip()
            links = [a for a, t in vis(b) if "monday.com/users" not in a]
            lab = re.match(r"([A-Za-z0-9 &'/().-]{2,60}?)\s*:", text)
            lab = lab.group(1).strip() if lab else ""
            if re.match(r"(?i)^(https?|button links?|links?)$", lab):
                lab = ""
            nxt_lab = re.match(r"\s*([A-Za-z0-9 &'/().-]{2,60}?)\s*:", re.sub(r"<[^>]+>|﻿", " ", blocks[k + 1]) if k + 1 < len(blocks) else "")
            if not links and lab and k + 1 < len(blocks) and not (nxt_lab and not nxt_lab.group(1).lower().startswith("http")):          # label line, link on the next block
                links = [a for a, t in vis(blocks[k + 1]) if "monday.com/users" not in a]
            for a in links:
                if "figma.com" in a and not brief["figma"]:
                    brief["figma"] = a
                elif re.search(r"docs\.google\.com/document|drive\.google\.com/file", a) and not brief["content_doc"]:
                    brief["content_doc"] = a
            if not links:
                if lab.lower().startswith("meta title"):
                    brief["meta_title"] = text.split(":", 1)[1].strip()
                elif lab.lower().startswith("meta description"):
                    brief["meta_description"] = text.split(":", 1)[1].strip()
                continue
            if lab and not re.search(r"figma|content|structure|url", lab, re.I):
                brief["links"].setdefault(lab.title() if lab.isupper() else lab, links[0])
            elif re.search(r"structure|url of the landing", lab + " " + text, re.I) and not brief["landing_url"]:
                brief["landing_url"] = links[0]
        if not brief["landing_url"]:
            m = re.search(r"Structure of the URL[^<]*</p>\s*<a[^>]+href=\"([^\"]+)\"", body)
            brief["landing_url"] = m.group(1) if m else None
    host = re.sub(r"^https?://(www\.)?", "", brief["landing_url"] or "").split("/")[0]
    for k, v in brief["links"].items():
        h = re.sub(r"^https?://(www\.)?", "", v).split("/")[0]
        if host and h != host:
            brief["warnings"].append(f"{k} points to {h}, not {host} - use the dealer's own page (rule 2026-11-10)")
    return brief


def intake(updates_file, dealer, mlp):
    data = json.load(open(updates_file, encoding="utf-8"))
    data = data.get("data", data)
    ups = []
    for it in data.get("items", []):
        ups += it.get("updates") or []
    brief = parse_brief(ups)
    design = data.get("design") or {}          # design-ready pages (2026-12-16): Figma / content doc from the subitem links
    for k in ("figma", "content_doc"):
        if design.get(k) and not brief.get(k):
            brief[k] = design[k]
    folder = MLP_ROOT / dealer / f"{mlp}, {dealer}"
    folder.mkdir(parents=True, exist_ok=True)
    base = dealer_base(dealer)
    if base:
        brief["dealer_base"] = base
        for k, v in base["cta_links"].items():      # fill missing CTA links from the dealer's last page, marked as such
            brief["links"].setdefault(k, v)
            brief.setdefault("links_from_last_page", []).append(k) if k not in brief["links"] or brief["links"][k] == v else None
    brief["intake_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    (folder / "brief.json").write_text(json.dumps(brief, indent=1, ensure_ascii=False), encoding="utf-8")
    cfg = _read_folders()   # broken file: brief.json is saved, the folder list is left alone (2026-12-28)
    if cfg is not None and not any(e["dealer"] == dealer and e["mlp"] == mlp for e in cfg["projects"]):
        cfg["projects"].append({"dealer": dealer, "mlp": mlp, "folder": str(folder), "status": "Assigned"})
        _write_folders(cfg)
    return folder, brief


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "pack":
        out, n, one = pack(sys.argv[2])
        print(f"Upload steps: {out / 'qa' / 'upload-pack.txt'}  ({n} images, {'1 page file' if one else 'CMS fields'}) - post from the project folder")
    elif cmd == "triage":
        for n, p, lab in triage(sys.argv[2]):
            print(f"{n}. {p[:90]}\n   -> {lab}")
    elif cmd == "dealer":
        print(json.dumps(dealer_base(sys.argv[2]), indent=1, ensure_ascii=False))
    elif cmd == "intake":
        f, b = intake(sys.argv[2], sys.argv[3], sys.argv[4])
        print(f, json.dumps({k: b[k] for k in ("figma", "content_doc", "links")}, indent=1))
    else:
        print(__doc__)
