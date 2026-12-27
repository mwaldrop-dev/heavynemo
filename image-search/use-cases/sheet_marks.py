"""The marks by eye: every "not on this map" place, and the "on the map" places covered least, with the outlines drawn in yellow.

Usage: sheet_marks.py SCENE_RGB.npy SAFE_DIR OUT.jpg [PORT]   (the page must be running)
"""
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import outlines as O                                     # noqa: E402
from tiles import PIXEL, scene_grid                      # noqa: E402

rgb = np.load(sys.argv[1], mmap_mode="r")
epsg, ulx, uly = scene_grid(sys.argv[2] + "/MTD_MSIL2A.xml")
sub, cls, _, g = O.land_use(epsg)
S, C, M, show = 330, 5, 48, []                           # M: pixels shown around the square
for n, kind in enumerate(("quarry", "industrial", "farmland", "golf_course")):
    with urllib.request.urlopen(f"http://127.0.0.1:{sys.argv[4] if len(sys.argv) > 4 else 8770}/case?case={n}") as r:
        d = json.load(r)
    ms = list(enumerate(d["matches"], 1))
    pick = [m for m in ms if not m[1]["known"]] + sorted((m for m in ms if m[1]["known"]), key=lambda m: m[1]["covered"])[:4 if n < 2 else 2]
    show += [(kind, k, m, g[O.of_kind(kind, sub, cls)]) for k, m in pick]
im = Image.new("RGB", (C * (S + 6), -(-len(show) // C) * (S + 46)), "white")
draw, font = ImageDraw.Draw(im), ImageFont.load_default(15)
for i, (kind, k, m, shapes) in enumerate(show):
    r, c = m["row"] - M, m["col"] - M
    W, k2 = 128 + 2 * M, S / (128 + 2 * M)
    a = np.zeros((W, W, 3), np.uint8)
    part = np.asarray(rgb[max(r, 0):r + W, max(c, 0):c + W])
    a[max(-r, 0):max(-r, 0) + part.shape[0], max(-c, 0):max(-c, 0) + part.shape[1]] = part
    p = Image.fromarray(a).resize((S, S), Image.LANCZOS)
    q = ImageDraw.Draw(p)
    q.rectangle([M * k2, M * k2, (M + 128) * k2, (M + 128) * k2], outline="cyan" if m["known"] else "orange", width=2)
    win = shapely.box(ulx + PIXEL * c, uly - PIXEL * (r + W), ulx + PIXEL * (c + W), uly - PIXEL * r)
    for s in shapes[shapely.intersects(shapes, win)]:
        for poly in shapely.get_parts(s):
            if poly.geom_type == "Polygon":
                q.line([(((x - ulx) / PIXEL - c) * k2, ((uly - y) / PIXEL - r) * k2) for x, y in poly.exterior.coords], fill="yellow", width=1)
    x, y = i % C * (S + 6), i // C * (S + 46)
    im.paste(p, (x, y + 40))
    draw.text((x + 2, y + 1), f"{kind} {k}: {'on, ' + format(m['covered'], '.0%') if m['known'] else 'NOT ON MAP'}", fill="black" if m["known"] else "red", font=font)
    draw.text((x + 2, y + 20), f"map: {m['main'] or 'nothing'} {m['main_covered']:.0%}", fill="black", font=font)
im.save(sys.argv[3], quality=88)
print(len(show), "places")
