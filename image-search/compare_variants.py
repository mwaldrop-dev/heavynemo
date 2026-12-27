"""Paired comparison of the scored variants, and a picture of their closest matches side by side.

Usage: compare_variants.py DATA_DIR OUT.png
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from score import change, shown
from tiles import PIXEL, read_store, scene_grid, to_lonlat

D = Path(sys.argv[1])
R = {(r["store"], r["change"]): r for f in ("base", "small", "overlap") for r in json.loads((D / f"score-{f}.json").read_text())}
old = R["base", "as is"]["ranks"]
clicked = sorted({k.split(" -> ")[0] for k in old})
rng = np.random.default_rng(0)
print("against the first version; better/worse pairs by rank; 90% range from resampling the clicked sites")
for key in [("base", "minus mean"), ("base", "minus mean and 1"), ("base", "minus mean and 8"), ("overlap", "minus mean and 1"),
            ("overlap", "minus mean and 8")]:
    new = R[key]["ranks"]
    a = {c: np.array([[old[k], new[k]] for k in old if k.split(" -> ")[0] == c]) for c in clicked}
    m = np.concatenate(list(a.values()))
    gain = {}
    for n in (15, 50):
        b = [np.concatenate([a[clicked[i]] for i in rng.integers(0, len(clicked), len(clicked))]) for _ in range(2000)]
        gain[n] = np.percentile([(x[:, 1] <= n).mean() - (x[:, 0] <= n).mean() for x in b], [5, 95])
    print(f"{key[0]:8s}{key[1]:18s} better {int((m[:, 1] < m[:, 0]).sum())}, worse {int((m[:, 1] > m[:, 0]).sum())} of {len(m)};  "
          f"top15 change {gain[15][0]:+.0%} to {gain[15][1]:+.0%};  top50 change {gain[50][0]:+.0%} to {gain[50][1]:+.0%}")

stores = {"first version": (next(D.glob("run-full-*")), None), "plain grid, minus mean and 1": (next(D.glob("run-full-*")), 1),
          "overlapping, minus mean and 1": (D / "variant-128-64", 1)}
spots = {"docks": (40.6781, -74.1445), "Newark airport": (40.690, -74.172), "Oak Island rail yard": (40.707, -74.135),
         "Pelham Bay golf": (40.878, -73.810), "Prospect Park": (40.661, -73.969)}
rgb = np.load(D / "scene_rgb.npy", mmap_mode="r")
S, N = 116, 11
sheet = Image.new("RGB", ((N + 1) * (S + 3), len(spots) * len(stores) * (S + 17)), "white")
d = ImageDraw.Draw(sheet)
for v, (path, k) in enumerate(stores.values()):
    t, f = read_store(path / "vectors" / "sentinel2")
    w = change(f, k)
    epsg, ulx, uly = scene_grid(t["source_id"][0].as_py())
    row, col = t["chip_row"].to_numpy(), t["chip_col"].to_numpy()
    for p, (name, (lat, lon)) in enumerate(spots.items()):
        x, y = to_lonlat(epsg).transform(lon, lat, direction="INVERSE")
        q = int(np.argmin(np.maximum(np.abs(col + 64 - (x - ulx) / PIXEL), np.abs(row + 64 - (uly - y) / PIXEL))))
        for i, m in enumerate([q, *shown(w @ w[q], col, row, 128, q, N)]):
            px, py = i * (S + 3), (p * len(stores) + v) * (S + 17)
            sheet.paste(Image.fromarray(np.asarray(rgb[row[m]:row[m] + 128, col[m]:col[m] + 128])).resize((S, S)), (px, py + 15))
            d.text((px + 1, py + 2), str(i) if i else name[:18], fill="black")
        d.text((S + 20, (p * len(stores) + v) * (S + 17) + 2), list(stores)[v], fill="red")
sheet.save(sys.argv[2])
