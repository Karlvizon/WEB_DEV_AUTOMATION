"""Upscale photos ON THIS PC - for image revisions (user, 2026-12-29: "when there is an upscaling revisions for image dont use
the a3brands upscaler. You upscale it yourself. just use the upscaler when the MLP is new").

NEW MLP      -> tools/prep_images.py with the A3 Brands upscaler, as before.
REVISION     -> this tool (prep_images.py and upscale_stretched.py switch to it by themselves: see is_revision()).

Engine: Real-ESRGAN x4plus (official ncnn-vulkan release v0.2.5.0) on the graphics card, in <app folder>/upscaler/. Nothing is sent
to the internet. A PC without it gets a plain Lanczos + sharpen (says "basic"): then tell the user the result is not AI-upscaled.
One image at a time on every PC (a lock file), below-normal priority. Transparency is kept.

Usage:  python local_upscale.py <source image> <output .webp/.png> [--width 1160] [--crop x,y,w,h]   (crop = fractions of the source)
Start from the ORIGINAL (Figma / tools/_work/source file), never from a file that was upscaled or compressed before.
From Python:  from local_upscale import upscale;  im2 = upscale(im, 2)
"""
import argparse
import contextlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageFilter

BASE = (Path(os.environ.get("APPDATA") or Path.home()) if sys.platform == "win32" else Path.home() / "Library" / "Application Support") / "MLP Tracker"
ENGINE = BASE / "upscaler" / ("realesrgan-ncnn-vulkan.exe" if sys.platform == "win32" else "realesrgan-ncnn-vulkan")
MAX_IN = 2600          # longest side sent to the engine: bigger photos are already large enough
LAST = {"how": ""}     # "AI (this PC)" or "basic" - how the last image was made


def is_revision(project):
    """QA sent this page back at least once (revisions/<id>/ exists)."""
    r = Path(project) / "revisions"
    return r.is_dir() and any(d.is_dir() for d in r.iterdir())


@contextlib.contextmanager
def one_at_a_time(wait=1800):
    """Two Claude runs side by side never upscale together (the card has 4 GB)."""
    BASE.mkdir(parents=True, exist_ok=True)
    lk, end = BASE / "upscaler.lock", time.time() + wait
    while True:
        try:
            fd = os.open(lk, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            break
        except OSError:
            with contextlib.suppress(OSError):
                if time.time() - lk.stat().st_mtime > 900:      # left by a stopped run
                    lk.unlink()
                    continue
            if time.time() > end:
                raise RuntimeError("another upscale is still running")
            time.sleep(2)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            lk.unlink()


def _run(cmd, flags):
    """Run the engine and never leave it behind: stopped on a timeout or when this script is stopped (Ctrl+C / error)."""
    p = subprocess.Popen(cmd, cwd=str(ENGINE.parent), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace", creationflags=flags)
    try:
        _, err = p.communicate(timeout=840)
        return subprocess.CompletedProcess(cmd, p.returncode, "", err)
    finally:
        if p.poll() is None:
            p.kill()
            p.wait(10)


def pick_gpu():
    """[] = the engine's own choice (the fast card). When a game or another program is using the NVIDIA card (2026-12-29: a test made
    the user's game share it), use the Intel chip instead - about 1 minute per photo, the game keeps the fast card."""
    try:
        q = subprocess.run(["nvidia-smi", "--query-gpu=memory.free,utilization.gpu", "--format=csv,noheader,nounits"], capture_output=True,
                           text=True, timeout=10, creationflags=0x08000000 if sys.platform == "win32" else 0)
        free, busy = (int(v) for v in q.stdout.strip().splitlines()[0].split(","))
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return []
    if free >= 2000 and busy < 60:
        return []
    f = ENGINE.parent / "gpus.json"
    try:
        names = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        with tempfile.TemporaryDirectory(prefix="mlp-up-") as t:      # the engine lists its cards when it runs (tiny image)
            Image.new("RGB", (16, 16), "white").save(Path(t) / "a.png")
            q = subprocess.run([str(ENGINE), "-i", str(Path(t) / "a.png"), "-o", str(Path(t) / "b.png"), "-g", "0"], cwd=str(ENGINE.parent),
                               capture_output=True, text=True, errors="replace", timeout=60, creationflags=0x08000000 if sys.platform == "win32" else 0)
        names = dict(re.findall(r"^\[(\d+) ([^\]]+)\]", q.stderr or "", re.M))
        if names:
            f.write_text(json.dumps(names), encoding="utf-8")
    other = next((k for k, n in names.items() if "nvidia" not in n.lower()), None)
    print("  the graphics card is busy (a game?) - using the other chip, slower" if other else "  the graphics card is busy - this can be slow", flush=True)
    return ["-g", other] if other else []


def _ai_x4(rgb):
    with one_at_a_time(), tempfile.TemporaryDirectory(prefix="mlp-up-") as t:
        a, b = Path(t) / "in.png", Path(t) / "out.png"
        rgb.save(a, "PNG")
        flags = 0x08000000 | 0x00004000 if sys.platform == "win32" else 0      # no window, below-normal priority
        gpu = pick_gpu()
        for tile in ("256", "128"):       # smaller tiles when the graphics memory is busy
            r = _run([str(ENGINE), "-i", str(a), "-o", str(b), "-n", "realesrgan-x4plus", "-s", "4", "-t", tile, "-j", "1:1:1", *gpu],
                               flags)
            if r.returncode == 0 and b.exists():
                im = Image.open(b).convert("RGB")
                if im.size == (rgb.width * 4, rgb.height * 4) and im.resize((8, 8)).getextrema() != ((0, 0),) * 3:   # an out-of-memory run gives a black file
                    return im
        raise RuntimeError("local upscaler failed: " + (r.stderr or "")[-200:].strip())


def upscale(im, scale=2, size=None):
    """The image `scale` times bigger, or exactly `size`; RGB in = RGB out, transparent in = transparent out."""
    alpha = im.convert("RGBA").getchannel("A") if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info else None
    rgb = im.convert("RGB")
    size = size or (round(im.width * scale), round(im.height * scale))
    if ENGINE.exists() and max(rgb.size) <= MAX_IN:
        try:
            big, LAST["how"] = _ai_x4(rgb), "AI (this PC)"
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            print(f"  {e} - using basic sharpening", flush=True)
            big, LAST["how"] = None, "basic"
    else:
        big, LAST["how"] = None, "basic"
    out = big.resize(size, Image.LANCZOS) if big else rgb.resize(size, Image.LANCZOS).filter(ImageFilter.UnsharpMask(1.6, 90, 2))
    if alpha is not None:
        out = out.convert("RGBA")
        out.putalpha(alpha.resize(size, Image.LANCZOS))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source"), ap.add_argument("out")
    ap.add_argument("--width", type=int, help="final width in pixels (default: 2x, at most 1920)")
    ap.add_argument("--crop", help="x,y,w,h as fractions of the source: the area the page shows")
    a = ap.parse_args()
    im = Image.open(a.source)
    im.load()
    if a.crop:
        x, y, w, h = (float(v) for v in a.crop.split(","))
        im = im.crop((round(x * im.width), round(y * im.height), round((x + w) * im.width), round((y + h) * im.height)))
    w = min(a.width or im.width * 2, 1920)
    h = round(im.height * w / im.width)
    if h > 1080 and not a.width:
        w, h = round(w * 1080 / h), 1080
    t0, before = time.time(), im.size
    out = upscale(im, size=(w, h))
    p = Path(a.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    out.save(p, **({"quality": 88, "method": 6} if p.suffix.lower() == ".webp" else {}))
    print(f"{p.name}: {before[0]}x{before[1]} -> {w}x{h}, {LAST['how']}, {time.time() - t0:.0f} s, {p.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
