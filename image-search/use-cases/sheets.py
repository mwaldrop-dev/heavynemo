"""Pictures of the first 25 squares of split 1's query, for judging by eye, and the examples to use in the demo.

Usage: sheets.py STORE_DIR BIG.npy SCENE_RGB.npy OUT_DIR KIND=averaged|largest ...
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True
import test_kinds as T                                   # noqa: E402

row, col, size, w, kinds = T.load(*sys.argv[1:3])
rgb, out = np.load(sys.argv[3], mmap_mode="r"), Path(sys.argv[4])
out.mkdir(exist_ok=True)
font = ImageFont.load_default(18)
S, C, record = 300, 5, {}
for a in sys.argv[5:]:
    kind, way = a.split("=")
    P = np.array([s[:3] for s in kinds[kind]])
    home = np.array([T.under(row, col, size, *p[:2]) for p in P])
    P, home = P[home >= 0], home[home >= 0]
    train, held, _ = next(T.splits(kind, P, home))
    ex = train[:T.EXAMPLES] if way == "averaged" else train[np.argsort(-P[train, 2], kind="stable")][:T.EXAMPLES]
    free = T.outside(home[ex], row, col, size)           # as in the demo: only the examples themselves are left out
    s = T.ranked(np.argsort(-(w @ w[home[ex]].mean(0)), kind="stable"), free, row, col, size, 50)
    # Listed: a site's point is in the square, or a circle of the site's area reaches into it.
    px, py, rad = P[:, 0], P[:, 1], np.sqrt(P[:, 2] / np.pi) / T.PIXEL
    dx = np.maximum(np.maximum(col[s][:, None] - px, px - col[s][:, None] - size), 0)
    dy = np.maximum(np.maximum(row[s][:, None] - py, py - row[s][:, None] - size), 0)
    point, near = ((dx == 0) & (dy == 0)).any(1), (np.hypot(dx, dy) <= rad).any(1)
    record[kind] = {"way": way, "examples": [int(i) for i in home[ex]], "top": [int(i) for i in s],
                    "point": [bool(x) for x in point], "near": [bool(x) for x in near]}
    im = Image.new("RGB", (C * (S + 6), 5 * (S + 28)), "white")
    d = ImageDraw.Draw(im)
    for n, i in enumerate(s[:25]):
        x, y = n % C * (S + 6), n // C * (S + 28)
        im.paste(Image.fromarray(np.asarray(rgb[row[i]:row[i] + size, col[i]:col[i] + size])).resize((S, S), Image.LANCZOS), (x, y + 24))
        d.text((x + 2, y + 1), f"{n + 1}  " + ("listed" if near[n] else "NOT LISTED"), fill="green" if near[n] else "red", font=font)
    im.save(out / f"{kind}.jpg", quality=88)
    print(kind, way, "listed in top 25:", int(near[:25].sum()), "of which by point:", int(point[:25].sum()), "| top 50:", int(near.sum()))
(out / "record.json").write_text(json.dumps(record))
