"""DDC image links - free matching (user, 2026-12-10: "free matching script ... yes build it").

Dealer.com (DDC) gives every uploaded image its own link (pictures.dealer.com/<site>/<n>/<hash>.webp) - no file name and
not in upload order. This matches the links to the page's own images by CONTENT, without Claude:
  1. exact: the downloaded bytes are the same as a file in assets/webp (what DDC normally sends back)
  2. by picture: if DDC re-encoded an image, a small grey thumbnail comparison; accepted only when clearly the best
  3. anything else is "unsure" and listed - never guessed
Saves project.json "cdn_urls" (file -> link) + "cdn_hashes" (file -> sha256 of the file when it was matched; a file that
changes later in a revision is flagged instead of keeping its old link), then rebuilds the upload pack.
production.py pack applies cdn_urls to the cms-fields paste files on every pack, so a re-export never loses the links.

    python -I ddc_links.py match "<project folder>" <file with the links, one per line or pasted text>
    python -I ddc_links.py apply "<project folder>"        put the saved links into cms-fields again
    python -I ddc_links.py check "<project folder>"        do the image links in cms-fields load?
Since 2026-12-10 for EVERY CMS ("Image links" in the tracker): by name first (Dealer Inspire / WordPress keep the name -
one pasted link is enough), then by content (DDC).
Prints one JSON line last.
"""
import hashlib
import json
import re
import shutil
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCAL = "assets/webp/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
# Apollo (user, 2026-12-11): images are served as GetLibraryImage?fileNameOrId=<Image ID or file name> - no extension needed
APOLLO = "https://service.secureoffersites.com/images/GetLibraryImage?fileNameOrId="
# Motive (user, 2026-12-29): https://images.app.ridemotive.com/<random id> - no file name, no extension, matched by content like DDC
URL_RE = re.compile(r"https?://images\.app\.ridemotive\.com/[a-z0-9]{16,}"
                    r"|https?://service\.secureoffersites\.com/images/GetLibraryImage\?fileNameOrId=[^\s\"'<>,)&]+"
                    r"|https?://[^\s\"'<>,)]+?\.(?:webp|jpe?g|png|gif|avif)(?:\?[^\s\"'<>,)]*)?", re.I)
PIC_OK, PIC_MARGIN = 0.035, 0.02   # thumbnail difference (0-1) to accept, and how much better than the runner-up


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read_json(p, default):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def lay(proj):
    """Where a page keeps its images and code. MLP: assets/webp + cms-fields/*. Blog (user, 2026-12-10: "put image link in
    the blogs also"): images/webp + cms.html."""
    proj = Path(proj)
    if (proj / "cms.html").is_file() and not (proj / "cms-fields").is_dir():
        jpg = proj / "images" / "jpg"   # Apollo takes JPG only (user, 2026-12-11) - its blogs upload images/jpg
        return {"blog": True, "local": "images/webp/", "img": proj / "images" / "webp", "code": [proj / "cms.html"],
                "jpg": jpg if jpg.is_dir() and any(jpg.glob("*.jpg")) else None}
    cms = proj / "cms-fields"
    jpg = proj / "assets" / "jpg"   # Apollo: the JPEG copies are what gets uploaded - compare with those
    return {"blog": False, "local": LOCAL, "img": proj / "assets" / "webp", "jpg": jpg if jpg.is_dir() and any(jpg.glob("*.jpg")) else None,
            "code": [f for f in sorted(cms.glob("*.*")) if f.suffix.lower() in (".html", ".css", ".js")] if cms.is_dir() else []}


def code_text(L):
    return "\n".join(f.read_text(encoding="utf-8", errors="ignore") for f in L["code"])


def store(proj):
    """Where the links are saved: project.json, or image-links.json in older projects that have no project.json (their own
    scripts never see it)."""
    proj = Path(proj)
    p = proj / "project.json"
    return p if p.is_file() else proj / "image-links.json"


def page_images(proj):
    """The images the page uses: assets/webp/<file> (blog: images/webp/) named in preview.html (all of them if no preview)."""
    L = lay(proj)
    webp = L["img"]
    prev = Path(proj) / "preview.html"
    if prev.is_file():
        names = dict.fromkeys(re.findall(re.escape(L["local"]) + r"([\w.-]+)", prev.read_text(encoding="utf-8", errors="ignore")))
        if L.get("jpg"):   # Apollo: assets/jpg/<name>.jpg when there is one
            return [(L["jpg"] / (n.rsplit(".", 1)[0] + ".jpg")) if (L["jpg"] / (n.rsplit(".", 1)[0] + ".jpg")).is_file()
                    else webp / n for n in names if (webp / n).is_file() or (L["jpg"] / (n.rsplit(".", 1)[0] + ".jpg")).is_file()]
        return [webp / n for n in names if (webp / n).is_file()]
    return sorted(webp.glob("*.webp")) if webp.is_dir() else []


def links_in(text):
    # Dealer.com's media list copies the small preview (thumb_<id>, about 110px wide): always use the full-size file (Audi A3, 2026-12-21)
    text = re.sub(r"(pictures\.dealer\.com/[^\s\"'<>,)]*/)thumb_(?=[0-9a-f]{32})", r"\1", text)
    return list(dict.fromkeys(m.group(0) for m in URL_RE.finditer(text or "")))


def fetch(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                data = r.read()
            dest.write_bytes(data)
            return data
        except Exception:
            if attempt:
                return None


def thumb(path):
    """16x16 grey thumbnail (list of 0-255) + aspect ratio, or None."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            w, h = im.size
            g = im.convert("L").resize((16, 16))
            return list(g.getdata()), w / max(h, 1)
    except Exception:
        return None


def fine(path):
    """64x64 colour thumbnail (flat list) - only for close calls between similar pictures (e.g. trims of one model)."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            return list(im.convert("RGB").resize((64, 64)).tobytes())
    except Exception:
        return None


def fdiff(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / (255 * len(a))


def diff(a, b):
    return sum(abs(x - y) for x, y in zip(a[0], b[0])) / (255 * len(a[0]))


SIZE_RE = re.compile(r"-\d{2,5}x\d{2,5}(?=\.(?:webp|jpe?g|png|gif|avif)(?:\?|$))", re.I)


def original(u):
    """WordPress media library shows thumbnails (name-300x169.webp): the full image is the same link without the size."""
    return SIZE_RE.sub("", u, count=1)


def fname(u):
    if "fileNameOrId=" in u:   # Apollo: the file name (or Image ID) is the query value
        return urllib.parse.unquote(u.split("fileNameOrId=", 1)[1].split("&")[0])
    return u.split("?")[0].rstrip("/").rsplit("/", 1)[-1]


def variants(name):
    """The names WordPress may give an upload: as is, -1/-2/-3 when the name was taken, -scaled when it was resized."""
    stem, dot, ext = name.rpartition(".")
    # + the other image types (Apollo uploads are JPEG copies of the page's WebP files)
    return [name] + [f"{stem}{x}.{ext}" for x in ("-1", "-2", "-3", "-scaled", "-1-scaled")] + [
        f"{stem}.{e}" for e in ("jpg", "jpeg", "png", "webp") if e != ext.lower()][:3]


def same_picture(path, local):
    """'exact' (same bytes), 'picture' (same image re-encoded) or None."""
    try:
        if sha(path.read_bytes()) == local["sha"]:
            return "exact"
    except OSError:
        return None
    t, tl = thumb(path), local.get("thumb") or thumb(local["path"])
    local["thumb"] = tl
    if t and tl and abs(t[1] - tl[1]) / tl[1] < 0.03 and diff(t, tl) <= PIC_OK:
        return "picture"
    return None


def match(proj, text):
    """Image links for ANY CMS (user, 2026-12-10: "do all of it"):
      1. by name: a pasted link whose file name is the image's name (or WordPress's -1 / -2 / -scaled / -300x169 version)
      2. one link is enough on Dealer Inspire / WordPress: its folder (.../uploads/2026/12/) is tried for every image
      3. DDC (or any CMS that renames images): by content - same bytes, then same picture
    Every link is downloaded and compared with the page's own image before it is used - a name taken by another picture
    is never used."""
    proj = Path(proj)
    pj_path = store(proj)
    raw = links_in(text)
    if not raw:
        return {"error": "No image links found - paste the image links the CMS gave you"}
    links = list(dict.fromkeys(original(u) for u in raw))
    imgs = page_images(proj)
    if not imgs:
        return {"error": "No images found in assets/webp for this page"}
    pj = read_json(pj_path, {})
    local = {f.name: {"path": f, "sha": sha(f.read_bytes())} for f in imgs}
    by_sha = {}
    for n, v in local.items():
        by_sha.setdefault(v["sha"], []).append(n)
    tmp = Path(tempfile.mkdtemp(prefix="imglinks-"))
    got = {}   # url -> downloaded file or None

    try:
        def download(urls):   # one file per url; got[url] = the file, or None when it did not load
            todo = [u for u in dict.fromkeys(urls) if u not in got]
            paths = {u: tmp / f"{abs(hash(u))}.img" for u in todo}
            with ThreadPoolExecutor(max_workers=8) as ex:
                for u, d in zip(todo, ex.map(lambda u: fetch(u, paths[u]), todo)):
                    got[u] = paths[u] if d is not None else None
        download(links)
        failed = [u for u in links if got.get(u) is None]
        res, used, wrong = {}, set(), []
        # 1. by name (a pasted link named like the image)
        names = {}
        for u in links:
            names.setdefault(fname(u).lower(), []).append(u)
        for n in local:
            for v in variants(n):
                for u in names.get(v.lower(), []):
                    if n in res or u in used or not got.get(u):
                        continue
                    how = same_picture(got[u], local[n])
                    if how:
                        res[n] = {"url": u, "how": "name"}
                        used.add(u)
                    elif u not in wrong:
                        wrong.append(u)
        # 2. the folder of a pasted (non-DDC) link, plus the page's own CDN folder, tried for every image still without a link
        bases = [u.rsplit("/", 1)[0] + "/" for u in links if "pictures.dealer.com" not in u and "/uploads/" in u]
        if any(u.startswith(APOLLO) and not fname(u).isdigit() for u in links):   # Apollo by name: same for every image
            bases.append(APOLLO)
        cdn = str(pj.get("cdn") or "")
        if cdn.startswith("http") and "dealer.com" not in cdn:
            bases.append(cdn if cdn.endswith("/") else cdn + "/")
        code = code_text(lay(proj))   # + the folders the code already uses (a -1 / -2 copy in the same month)
        bases += sorted({u.rsplit("/", 1)[0] + "/" for u in links_in(code) if "/uploads/" in u and "dealer.com" not in u},
                        reverse=True)
        bases = list(dict.fromkeys(bases))[:6]
        tried = 0
        if bases:
            for k in range(len(variants("x.webp"))):   # as is first for every image, then -1, -2 ... only for those still missing
                miss = [n for n in local if n not in res]
                if not miss:
                    break
                cand = {n: [b + variants(n)[k] for b in bases] for n in miss}
                download([u for us in cand.values() for u in us])
                tried += sum(len(us) for us in cand.values())
                for n, us in cand.items():
                    for u in us:
                        if n in res or u in used or not got.get(u):
                            continue
                        how = same_picture(got[u], local[n])
                        if how:
                            res[n] = {"url": u, "how": "name"}
                            used.add(u)
                        elif u not in wrong:
                            wrong.append(u)
        # 3. by content: the pasted links not used yet (DDC hash links, renamed files)
        pending = []
        for u in links:
            if u in used or not got.get(u):
                continue
            ns = [n for n in by_sha.get(sha(got[u].read_bytes()), []) if n not in res]
            if ns:
                res[ns[0]] = {"url": u, "how": "exact"}
                used.add(u)
            else:
                pending.append(u)
        unsure = []
        if pending:
            thumbs = {n: thumb(v["path"]) for n, v in local.items() if n not in res}
            for u in pending:
                t = thumb(got[u])
                if not t:
                    unsure.append({"url": u, "why": "could not read the image"})
                    continue
                scores = sorted((diff(t, tl), n) for n, tl in thumbs.items()
                                if tl and n not in res and abs(t[1] - tl[1]) / tl[1] < 0.03)
                best = scores[0] if scores else None
                second = scores[1][0] if len(scores) > 1 else 1.0
                close = [n for sc, n in scores[:4] if sc <= PIC_OK * 1.5]
                if best and best[0] <= PIC_OK and second - best[0] >= PIC_MARGIN:
                    res[best[1]] = {"url": u, "how": "picture", "score": round(best[0], 4)}
                    used.add(u)
                elif len(close) >= 2 and (fu := fine(got[u])):   # close call: compare sharper colour thumbnails
                    fl = {n: local[n].setdefault("fine", fine(local[n]["path"])) for n in close}
                    fs = sorted((fdiff(fu, f), n) for n, f in fl.items() if f)
                    if len(fs) >= 2 and fs[0][0] <= 0.06 and fs[0][0] <= fs[1][0] * 0.6:
                        res[fs[0][1]] = {"url": u, "how": "picture", "score": round(fs[0][0], 4)}
                        used.add(u)
                        continue
                    unsure.append({"url": u, "why": "no clear match", "closest": [n for _, n in scores[:2]]})
                elif fname(u).lower() not in {v.lower() for n in local for v in variants(n)}:
                    # only list links that could be this page's: same size as one of its images, or nothing close
                    if best and best[0] <= PIC_OK * 3:
                        unsure.append({"url": u, "why": "no clear match", "closest": [n for _, n in scores[:2]]})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not res:
        return {"error": "None of the links matched this page's images" + (
            " - the images with this name on the CMS show a different picture" if wrong else ""), "failed": failed, "unsure": unsure}
    old = dict(pj.get("cdn_urls") or {})
    L = lay(proj)
    bak = proj / (".image-links-backup" if L["blog"] else "qa")
    bak.mkdir(exist_ok=True)
    stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
    if pj_path.is_file():
        shutil.copy2(pj_path, bak / f"{pj_path.stem}.before-image-links-{stamp}.json")
    if L["blog"]:
        shutil.copy2(proj / "cms.html", bak / f"cms.before-image-links-{stamp}.html")
    urls = dict(old)
    hashes = dict(pj.get("cdn_hashes") or {})
    for n, r in res.items():
        urls[n] = r["url"]
        hashes[n] = local[n]["sha"]
    pj["cdn_urls"], pj["cdn_hashes"] = urls, hashes
    pj_path.write_text(json.dumps(pj, indent=1, ensure_ascii=False), encoding="utf-8")
    left = apply(proj, old)
    packed = None
    if L["blog"]:
        packed = "cms.html is updated (backup in .image-links-backup) - copy it with Copy HTML on the Blogs tab."
    else:
      try:   # rebuild the upload pack: images already on the CMS drop out of the upload steps
        sys.path.insert(0, str(HERE))
        import production
        production.pack(proj)
        packed = True
      except SystemExit as e:
        packed = f"pack stopped: {e}"
      except Exception as e:
        packed = f"pack failed: {type(e).__name__}: {e}"[:200]
    no_link = sorted(n for n in local if n not in urls)
    hits = {r["url"] for r in res.values()}
    return {"ok": True, "links": len(raw), "images": len(local), "exact": sum(r["how"] == "exact" for r in res.values()),
            "picture": sum(r["how"] == "picture" for r in res.values()), "byname": sum(r["how"] == "name" for r in res.values()),
            "matched": len(res), "unsure": unsure, "failed": [u for u in failed if fname(u).lower() in {v.lower() for n in local for v in variants(n)}],
            "wrong": [u for u in wrong if u not in hits][:20], "no_link": no_link, "left_in_code": left, "packed": packed,
            "extra": [u for u in links if u not in hits and u not in {x["url"] for x in unsure}], "check": check(proj)}


def check(proj):
    """Do the image links in the code show the RIGHT picture ONLINE? (user, 2026-12-11: "make sure that it checks online not
    locally"). Every link is downloaded from the CMS and compared with the page's own image - an answer is not enough:
    Apollo answers a wrong link with a "Photo Not Available" picture, a reused name can show an older image.
    {total, loading (right picture), broken: [{url, why}], local: [names still a local path]}"""
    proj = Path(proj)
    L = lay(proj)
    text = code_text(L)
    urls = links_in(text)
    imgs = page_images(proj)
    local = {f.name: {"path": f, "sha": sha(f.read_bytes())} for f in imgs}
    saved = {u: n for n, u in (read_json(store(proj), {}).get("cdn_urls") or {}).items()}
    names = {v.lower(): n for n in local for v in variants(n)}
    thumbs = {}
    tmp = Path(tempfile.mkdtemp(prefix="imgcheck-"))

    def one(k_u):
        k, u = k_u
        p = tmp / f"{k}.img"
        req = urllib.request.Request(u, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                ct = r.headers.get("Content-Type", "")
                p.write_bytes(r.read())
        except urllib.error.HTTPError as e:
            return f"{e.code} - not on the CMS" if e.code in (403, 404, 406, 410) else f"error {e.code}"
        except Exception as e:
            return f"could not load ({type(e).__name__})"
        if ct and not ct.startswith("image/"):
            return f"not an image ({ct.split(';')[0]})"
        if not thumb(p):
            return "not a readable image"
        n = saved.get(u) or names.get(fname(u).lower())
        if n in local:   # we know which picture it must be
            return None if same_picture(p, local[n]) else f"shows a different picture than {n} (wrong link, or a placeholder like 'Photo Not Available')"
        t = thumb(p)   # unknown name (e.g. an ID link added by hand): it must look like one of the page's images
        for m, v in local.items():
            tl = thumbs.setdefault(m, thumb(v["path"]))
            if tl and abs(t[1] - tl[1]) / tl[1] < 0.03 and diff(t, tl) <= PIC_OK:
                return None
        return "loads, but the picture is not one of this page's images (wrong link, or a placeholder like 'Photo Not Available')" if local else None
    try:
        with ThreadPoolExecutor(max_workers=8) as ex:
            res = list(ex.map(one, enumerate(urls)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    broken = [{"url": u, "why": w} for u, w in zip(urls, res) if w]
    left = sorted(set(re.findall(r"(?:" + re.escape(L["local"]) + r"|IMAGE-LINK/)([\w.-]+)", text)))
    return {"ok": True, "total": len(urls), "loading": len(urls) - len(broken), "broken": broken, "local": left, "online": True}


def apply(proj, old=None):
    """Put project.json cdn_urls into the cms-fields paste files. Local paths, IMAGE-LINK/ placeholders, the cdn prefix
    and an older link for the same file are all replaced. A file whose content changed since it was matched keeps its
    local path (it needs a new upload). Returns the image references still not on DDC."""
    proj = Path(proj)
    pj = read_json(store(proj), {})
    urls, hashes = pj.get("cdn_urls") or {}, pj.get("cdn_hashes") or {}
    L = lay(proj)
    if not urls or not L["code"]:
        return []
    LOC = L["local"]
    dirs = [d for d in (L["img"], L.get("jpg")) if d]
    stale = {n for n, h in hashes.items() for d in dirs if (d / n).is_file() and sha((d / n).read_bytes()) != h}
    # APOLLO: a file-name link shows "Photo Not Available" - the ID link replaces it.
    # 2026-12-28: the project's cdn prefix was stuck behind the comment above and never used - restored (with a "/" end,
    # http only, never a dealer.com folder, as in the link search)
    cdn = str(pj.get("cdn") or "")
    prefixes = [LOC, "IMAGE-LINK/", APOLLO, "images/jpg/", "assets/jpg/"] + (
        [cdn if cdn.endswith("/") else cdn + "/"] if cdn.startswith("http") and "dealer.com" not in cdn else [])
    left = set()
    for f in L["code"]:
        t = f.read_text(encoding="utf-8")
        new = t
        for n, u in urls.items():
            if n in stale:   # the file changed since it was matched: its old link shows the old picture - back to the local path
                new = new.replace(u, LOC + n)
                continue
            stem = n.rsplit(".", 1)[0]
            for pre in prefixes:
                for a in dict.fromkeys([n] + [f"{stem}.{e}" for e in ("webp", "jpg", "jpeg", "png")]):
                    new = re.sub(re.escape(pre + a) + r"(?![\w.-])", lambda m, u=u: u, new)
            # the same file under another CDN folder (e.g. last month's uploads/2026/11/) -> the checked link
            new = re.sub(r"https?://[^\s\"'()<>]+/" + re.escape(n) + r"(?![\w.-])", lambda m, u=u: u, new)
            o = (old or {}).get(n)
            if o and o != u:
                new = new.replace(o, u)
        if new != t:
            f.write_text(new, encoding="utf-8")
        left |= set(re.findall(r"(?:" + re.escape(LOC) + r"|IMAGE-LINK/)([\w.-]+)", new))
    return sorted(left | (stale & set(urls)))


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    cmd, proj = argv[0], argv[1]
    if cmd == "match" and len(argv) > 2:
        p = Path(argv[2])
        r = match(proj, p.read_text(encoding="utf-8") if p.is_file() else " ".join(argv[2:]))
    elif cmd == "check":
        r = check(proj)
    elif cmd == "apply":
        r = {"ok": True, "left_in_code": apply(proj)}
    else:
        print(__doc__)
        return 1
    print(json.dumps(r))
    return 0 if r.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
