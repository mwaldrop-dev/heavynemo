"""Exact NumPy matches for the tile over a place, written as GeoNeMo's render_matches.py expects.

Usage: nearest.py STORE_DIR OUT.json [--lat 40.685] [--lon -74.150] [--k 15]
"""
import argparse
import json
from pathlib import Path

import numpy as np

from tiles import PIXEL, read_store, scene_grid, to_lonlat

ap = argparse.ArgumentParser()
ap.add_argument("store")
ap.add_argument("out")
ap.add_argument("--lat", type=float, default=40.685)
ap.add_argument("--lon", type=float, default=-74.150)
ap.add_argument("--k", type=int, default=15)
a = ap.parse_args()

t, v = read_store(a.store)
c = {n: t[n].to_pylist() for n in ("chip_row", "chip_col", "chip_size", "center_lat", "center_lon", "sensing_time", "source_id")}
epsg, ulx, uly = scene_grid(c["source_id"][0])
x, y = to_lonlat(epsg).transform(a.lon, a.lat, direction="INVERSE")
col, row = (x - ulx) / PIXEL, (uly - y) / PIXEL
hit = [i for i in range(len(t)) if 0 <= row - c["chip_row"][i] < c["chip_size"][i] and 0 <= col - c["chip_col"][i] < c["chip_size"][i]]
if not hit:
    raise SystemExit("no tile covers that place")
q = hit[0]
v = v.astype(np.float64)
s = v @ v[q]
order = [i for i in np.argsort(-s, kind="stable") if i != q][:a.k]


def chip(i):
    return {"tile_id": int(i), "similarity": float(s[i]), "product_name": Path(c["source_id"][i]).parent.name,
            **{n: c[n][i] for n in ("chip_row", "chip_col", "chip_size", "center_lat", "center_lon", "sensing_time")}}


Path(a.out).write_text(json.dumps({"query": chip(q), "matches": [chip(i) for i in order]}, indent=1))
print(f"tile {q} covers {a.lat}, {a.lon}; {len(t)} tiles; similarity: all tiles median {np.median(s):.3f}")
for n, i in enumerate(order, 1):
    print(f"{n:3d}  tile {i:5d}  {s[i]:.4f}  {c['center_lat'][i]:.4f}, {c['center_lon'][i]:.4f}")
