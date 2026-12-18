"""Thumbnail sheets for writing alt text (user, 2026-12-17: "thumbnail alt text" - the alt-text sub-agent opened 66-103
full-size photos per build; it now looks at a few numbered sheets instead).

usage: python -I alt_sheet.py "<project folder>" [--per 12]

Takes every photo the page uses (<img> and <source> in preview.html, matched to assets/webp by file name; files in
assets/webp that the page does not use are skipped), drops the phone crops (-m / -mobile) whose desktop photo is on the
sheet already, and lays them out as numbered thumbnails, 12 per sheet (4 x 3, 300 x 200 each, label under each):
    <project>/qa/alt-sheets/alt-1.jpg, alt-2.jpg ...
    <project>/qa/alt-sheets/index.txt   number | file | the alt text the page has now
One image at a time, small memory (the user's PC: i3, 16 GB).
"""
import gc
import html
import re
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

Image.MAX_IMAGE_PIXELS = None
TW, TH, LAB, COLS = 300, 200, 34, 4


def font(size):
    for f in ("arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def used_images(project):
    """[(file name, alt)] in page order, from preview.html."""
    src = (project / "preview.html").read_text(encoding="utf-8", errors="replace")
    order, alts = [], {}   # a photo can appear more than once (carousel clones carry alt=""): keep its real alt
    for tag in re.finditer(r"<(img|source)\b[^>]*>", src, re.I):
        t = tag.group(0)
        alt = re.search(r'\balt\s*=\s*"([^"]*)"', t, re.I)
        urls = re.findall(r'\b(?:src|srcset|data-src)\s*=\s*"([^"]+)"', t, re.I)
        for u in urls:
            for part in u.split(","):
                name = part.strip().split(" ")[0].split("?")[0].rsplit("/", 1)[-1]
                if not re.search(r"\.(webp|jpe?g|png|avif)$", name, re.I):
                    continue
                k = name.lower()
                if k not in alts:
                    order.append(name)
                    alts[k] = None
                if tag.group(1).lower() == "img":
                    a = html.unescape(alt.group(1)).strip() if alt else None
                    if a:
                        alts[k] = a
                    elif alts[k] is None:
                        alts[k] = "(empty - decorative)" if alt else "(missing)"
    return [(n, alts[n.lower()] or "(set on its <img>)") for n in order]


def main(argv):
    if not argv:
        print(__doc__)
        return 1
    project = Path(argv[0])
    per = int(argv[argv.index("--per") + 1]) if "--per" in argv else 12
    folder = project / "assets" / "webp"
    files = {p.name.lower(): p for p in folder.glob("*") if p.is_file()} if folder.is_dir() else {}
    items = [(files[n.lower()], alt) for n, alt in used_images(project) if n.lower() in files]
    if not items:   # no preview.html match (other CMS paths): every photo in assets/webp
        items = [(p, "") for p in sorted(files.values()) if p.suffix.lower() in (".webp", ".jpg", ".jpeg", ".png")]
    names = {p.stem.lower() for p, _ in items}
    items = [(p, a) for p, a in items
             if not (re.search(r"-(m|mobile)$", p.stem, re.I) and re.sub(r"-(m|mobile)$", "", p.stem, flags=re.I).lower() in names)]
    out = project / "qa" / "alt-sheets"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("alt-*.jpg"):
        old.unlink()
    f_num, f_lab = font(20), font(13)
    lines, sheets = [], []
    for s in range(0, len(items), per):
        group = items[s:s + per]
        rows = (len(group) + COLS - 1) // COLS
        sheet = Image.new("RGB", (COLS * (TW + 10) + 10, rows * (TH + LAB + 10) + 10), (40, 40, 40))
        d = ImageDraw.Draw(sheet)
        for i, (p, alt) in enumerate(group):
            n = s + i + 1
            x, y = 10 + (i % COLS) * (TW + 10), 10 + (i // COLS) * (TH + LAB + 10)
            try:
                im = Image.open(p)
                im.draft("RGB", (TW * 2, TH * 2))
                im = im.convert("RGBA")
                bg = Image.new("RGBA", im.size, (235, 235, 235, 255))   # transparent PNG cars on light grey
                im = Image.alpha_composite(bg, im).convert("RGB")
                im.thumbnail((TW, TH), Image.LANCZOS)
                sheet.paste(im, (x + (TW - im.width) // 2, y + (TH - im.height) // 2))
                w, h = Image.open(p).size
                del im
            except Exception as e:
                d.text((x + 8, y + 8), f"cannot open: {e}"[:40], fill=(255, 120, 120), font=f_lab)
                w = h = 0
            d.rectangle((x, y, x + 34, y + 28), fill=(255, 210, 0))
            d.text((x + 6, y + 3), str(n), fill=(0, 0, 0), font=f_num)
            d.text((x, y + TH + 4), p.name[:44], fill=(255, 255, 255), font=f_lab)
            d.text((x, y + TH + 19), f"{w}x{h}", fill=(170, 170, 170), font=f_lab)
            lines.append(f"{n} | {p.name} | {w}x{h} | alt now: {alt}")
        name = out / f"alt-{s // per + 1}.jpg"
        sheet.save(name, quality=80)
        sheets.append(str(name))
        del sheet, d
        gc.collect()
    (out / "index.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(items)} photos on {len(sheets)} sheet(s): {out}")
    for s in sheets:
        print(s)
    print(str(out / "index.txt"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
