"""List every see-through layer in a project's Figma (user, 2026-12-16: "its not checking everything from figma").

Why: the per-project outline.py scripts print an image fill as "IMG:<ref>:FILL" and drop its opacity, so the
2027 Lincoln Aviator Discover photo (opacity 0.3 in the Figma) was built at full strength. This tool reads
figma/full.json directly, so it works for every project whatever outline script it has.

For each visible layer it prints:
  - image fills with opacity < 1      (IMG 30%)
  - solid / gradient fills with opacity < 1 on a layer that also has a picture (the tint stack, bottom -> top)
  - the layer's own opacity < 1       (LAYER 60%)
  - what is BEHIND it: the nearest parent with a visible solid fill (or "nothing")

Usage:  python "<toolkit>/tools/figma_opacity.py" "<project folder>"
Then: build those values literally in the CSS (photo opacity on the backing colour, tints in the same order), and
check the tone against a screenshot of the Figma DESIGN (whole page frame, not a node rendered alone - a node render
has nothing behind it and comes out darker). Sample a few pixels of both; within about 10 grey levels is a match.
"""
import json
import sys
from pathlib import Path


def hexc(c, o=1.0):
    a = round(c.get("a", 1) * o, 2)
    h = "#%02x%02x%02x" % (round(c["r"] * 255), round(c["g"] * 255), round(c["b"] * 255))
    return h if a == 1 else f"{h} at {round(a * 100)}%"


def paint(f):
    o = f.get("opacity", 1)
    t = f["type"]
    if t == "IMAGE":
        return f"PHOTO {round(o * 100)}%" + (f" ({f.get('scaleMode')})" if f.get("scaleMode") else "")
    if t == "SOLID":
        return "tint " + hexc(f["color"], o)
    if "GRADIENT" in t:
        stops = ", ".join(f"{hexc(s['color'])} {round(s['position'] * 100)}%" for s in f.get("gradientStops", []))
        return f"gradient{'' if o == 1 else ' at ' + str(round(o * 100)) + '%'} ({stops})"
    return t.lower()


def visible(fills):
    return [f for f in fills or [] if f.get("visible", True) is not False]


def main(proj):
    p = Path(proj) / "figma" / "full.json"
    if not p.exists():
        print(f"No figma/full.json in {proj}")
        return 1
    d = json.loads(p.read_text(encoding="utf-8"))
    roots = [v["document"] for v in d["nodes"].values()] if "nodes" in d else [d.get("document", d)]
    rows = []

    def walk(n, behind, path):
        if n.get("visible", True) is False:
            return
        fills = visible(n.get("fills"))
        has_img = any(f["type"] == "IMAGE" for f in fills)
        img_see = [f for f in fills if f["type"] == "IMAGE" and f.get("opacity", 1) < 0.999]
        lay = n.get("opacity", 1)
        if img_see or (lay < 0.999 and (has_img or fills)):
            stack = " -> ".join(paint(f) for f in fills) if has_img else ", ".join(paint(f) for f in fills)
            rows.append(f"{n.get('type', '')[:5]} {n.get('id')} '{n.get('name', '')[:40]}'"
                        + (f"  LAYER {round(lay * 100)}%" if lay < 0.999 else "")
                        + f"\n    fills bottom -> top: {stack or 'none'}"
                        + f"\n    behind it: {behind}"
                        + f"\n    in: {' > '.join(path[-3:])}")
        solid = [f for f in fills if f["type"] == "SOLID" and f.get("opacity", 1) >= 0.999 and f["color"].get("a", 1) >= 0.999]
        nb = f"{hexc(solid[-1]['color'])} (fill of '{n.get('name', '')[:30]}')" if solid and not has_img else behind
        for c in n.get("children") or []:
            walk(c, nb, path + [n.get("name", "")[:25]])

    for r in roots:
        walk(r, "nothing (canvas)", [])
    print(f"See-through layers in the Figma of {Path(proj).name}: {len(rows)}")
    for r in rows:
        print(r)
    if rows:
        print("\nBuild each value literally (photo opacity over the 'behind it' colour, tints in this order), then check "
              "the tone against a screenshot of the Figma design in place (not a node rendered alone).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
