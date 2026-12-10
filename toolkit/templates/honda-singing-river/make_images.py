"""Frame-exact WebPs from the Figma fills (tools/_work/source, list in tools/_work/slots.json) -> assets/webp.
Slots shown at more than 0.9x their file pixels (and narrower than 1920) go through the A3 Brands upscaler (x2) first,
one at a time. Icons: the sprite area Figma shows, saved at 248px (2x the 124px Explore badge) and reused by the
Discover cards (same crops). Usage: python tools/make_images.py [name ...]"""
import json, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, r"<toolkit>\from-projects\Huston CDJR - 2027 Jeep Cherokee")
from region_upscale_pil import remote_x2  # noqa: E402
ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "tools/_work/source", ROOT / "assets/webp"
SLOTS = {s["name"]: s for s in json.loads((ROOT / "tools/_work/slots.json").read_text())}
SKIP = {n for n in SLOTS if n.startswith("{{P}}-exp-ic-")}      # same crops as {{P}}-dsc-ic-N
NO_UP = {"{{P}}-dsc-bg", "{{P}}-hero"}                             # full-width (cap 1920) / texture under a 50% black veil


def box(im, s):
    W, H = im.size
    if s["crop"] == "cover":
        k = max(s["w"] / W, s["h"] / H); vw, vh = s["w"] / k, s["h"] / k
        return ((W - vw) / 2, (H - vh) / 2, (W + vw) / 2, (H + vh) / 2)
    x0, y0, x1, y1 = s["crop"]
    return (x0 * W, y0 * H, x1 * W, y1 * H)


def region_of(im, s):
    b0 = box(im, s); W, H = im.size
    if b0[0] < -0.01 * W or b0[1] < -0.01 * H or b0[2] > 1.01 * W or b0[3] > 1.01 * H:
        reg = Image.new("RGB", (round(b0[2] - b0[0]), round(b0[3] - b0[1])), (255, 255, 255))
        reg.paste(im.convert("RGB"), (round(-b0[0]), round(-b0[1])))
        return reg
    b = (max(0, b0[0]), max(0, b0[1]), min(W, b0[2]), min(H, b0[3]))
    return im.crop(tuple(round(v) for v in b))


def make(name):
    if name in SKIP:
        return
    s = SLOTS[name]
    im = Image.open(SRC / f"{name}.src")
    if s["icon"]:
        r = region_of(im.convert("RGB"), s).resize((248, 248), Image.LANCZOS)
        r.save(OUT / f"{name}.webp", "WEBP", quality=90, method=6); print(name, "248 icon", flush=True); return
    region = region_of(im, s)
    alpha = region.getchannel("A") if region.mode == "RGBA" and region.getchannel("A").getextrema()[0] < 255 else None
    w, h = min(s["w"], 1920), s["h"]
    stretch = w / region.size[0]; note = ""
    if stretch > 0.9 and s["w"] < 1920 and name not in NO_UP:
        up = remote_x2(region.convert("RGB"))
        if alpha is not None:
            up = up.convert("RGBA"); up.putalpha(alpha.resize(up.size, Image.LANCZOS))
        region, note = up, f" (A3 x2, was {stretch:.2f}x)"
    out = region.resize((w, h), Image.LANCZOS)
    if alpha is None: out = out.convert("RGB")
    out.save(OUT / f"{name}.webp", "WEBP", quality=85, method=6)
    print(f"{name}.webp {w}x{h}{note}", flush=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for n in [a for a in sys.argv[1:] if a != "--mobile"] or ([] if "--mobile" in sys.argv else list(SLOTS)):
        make(n)


MOBILE = ["{{P}}-tag", "{{P}}-perf-1", "{{P}}-ext-1", "{{P}}-tech-1"] + [f"{{P}}-cnx-{i}" for i in range(1, 6)] + ["{{P}}-gal-1"]


def mobile_crop(name, ratio=2.15):
    """Phone file (-m, max-width 768) for a photo wider than 2.5:1: keep the desktop's horizontal span (nothing of the
    car is cut) and take more height from the source up to 2.15:1, centred on the desktop crop. Cut-out (transparent)
    photos are cropped around the subject's own outline instead."""
    s = SLOTS[name]; im = Image.open(SRC / f"{name}.src"); W, H = im.size
    if im.mode == "RGBA" and im.getchannel("A").getextrema()[0] < 255:
        x0, y0, x1, y1 = im.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox()
        w = (x1 - x0) * 1.08; h = w / ratio
        if h < (y1 - y0) * 1.1: h = (y1 - y0) * 1.1; w = h * ratio
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        b = [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]
        r = Image.new("RGBA", (round(w), round(h)), (0, 0, 0, 0)); r.paste(im, (round(-b[0]), round(-b[1])))
    else:
        im = im.convert("RGB")
        x0, y0, x1, y1 = box(im, s); x0, x1 = max(0, x0), min(W, x1)
        cy = (y0 + y1) / 2; w = x1 - x0; h = min(H, w / ratio)
        top = min(max(0, cy - h / 2), H - h)
        r = im.crop((round(x0), round(top), round(x1), round(top + h)))
    tw = 1000
    if r.size[0] < 0.9 * tw:
        r = remote_x2(r.convert("RGB"))
    r = r.resize((tw, round(tw * r.size[1] / r.size[0])), Image.LANCZOS)
    r.save(OUT / f"{name}-m.webp", "WEBP", quality=85, method=6)
    print(f"{name}-m.webp {r.size}", flush=True)
    return r.size


if __name__ == "__main__" and "--mobile" in sys.argv:
    json.dump({n: mobile_crop(n) for n in MOBILE}, open(ROOT / "tools/_work/mobile_sizes.json", "w"))
