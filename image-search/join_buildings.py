"""Find the tiles that look most like a place and count the buildings in them, in one HeavyDB query.

Usage: join_buildings.py STORE_DIR DATABASE [--query TILE_ID] [--k 50] [--buildings heavyai.b9634452_f] [--gpu] [--json FILE]
A building belongs to the tile that holds its centroid. Areas are whole footprints. Buildings are only read.
Checked against NumPy: the centroid of every building is fetched once and assigned to its tile independently.
"""
import argparse
import json
import statistics
import time

import numpy as np

from tiles import PIXEL, connect, read_store, rows, scene_grid

ap = argparse.ArgumentParser()
ap.add_argument("store")
ap.add_argument("database")
ap.add_argument("--query", type=int, required=True)
ap.add_argument("--k", type=int, default=50)
ap.add_argument("--buildings", default="heavyai.b9634452_f")
ap.add_argument("--runs", type=int, default=3)
ap.add_argument("--gpu", action="store_true")
ap.add_argument("--no-check", action="store_true")
ap.add_argument("--json")
a = ap.parse_args()

t, _ = read_store(a.store)
_, ulx, uly = scene_grid(t["source_id"][0].as_py())
row, col, size = (t[c].to_numpy() for c in ("chip_row", "chip_col", "chip_size"))
sz, m = int(size[0]), int(size[0]) * PIXEL
db = connect(a.database, a.gpu)
# Comparing with the tile's stored fingerprint, not a literal: a literal silently sends the search to the CPU.
# Tiles sit on a regular grid, so the building's grid cell is an exact, hashable join key.
sql = f"""SELECT t.tile_id, t.similarity, COUNT(b.cx) AS buildings, SUM(b.area) AS footprint_m2
FROM (SELECT /*+ loop_join_inner_table_max_num_rows(1000000), allow_loop_join */ i.tile_id, i.chip_row, i.chip_col,
             DOT_PRODUCT(i.fingerprint, p.fingerprint) AS similarity
      FROM image_tiles i, image_tiles p WHERE p.tile_id = {a.query} ORDER BY similarity DESC LIMIT {a.k}) t
LEFT JOIN (SELECT CAST(FLOOR((ST_X(ST_Centroid(g)) - {ulx}) / {m}) AS INTEGER) * {sz} AS cx,
                  CAST(FLOOR(({uly} - ST_Y(ST_Centroid(g))) / {m}) AS INTEGER) * {sz} AS cy, ST_Area(g) AS area
           FROM {a.buildings}) b
ON t.chip_col = b.cx AND t.chip_row = b.cy
GROUP BY t.tile_id, t.similarity ORDER BY t.similarity DESC"""
times = []
for r in range(a.runs + 1):
    s = time.perf_counter()
    res = db.sql(sql)
    if r:
        times.append(time.perf_counter() - s)
    else:
        first = time.perf_counter() - s
ids, sim, n, area = rows(res)[:4]
nulls = res.row_set.columns[3].nulls
area = [0.0 if z else x for x, z in zip(area, nulls)]
print(f"{'GPU' if a.gpu else 'CPU'} mode: median {statistics.median(times):.2f} s (first {first:.2f} s); "
      f"{len(ids)} tiles, {sum(n):,} buildings, {sum(area) / 1e6:.2f} km2 of footprint")
out = {"mode": "GPU" if a.gpu else "CPU", "query": a.query, "median_s": statistics.median(times), "first_s": first,
       "tiles": [{"tile_id": i, "similarity": s, "buildings": k, "footprint_m2": x} for i, s, k, x in zip(ids, sim, n, area)]}

if not a.no_check:
    c = db.arrow(f"SELECT ST_X(ST_Centroid(g)) AS x, ST_Y(ST_Centroid(g)) AS y, ST_Area(g) AS s FROM {a.buildings}")
    x, y, s = (c[k].to_numpy() for k in ("x", "y", "s"))
    cell = np.floor((x - ulx) / m).astype(np.int64) + 100_000 * np.floor((uly - y) / m).astype(np.int64)
    want = {int(i): (col[i] // sz) + 100_000 * (row[i] // sz) for i in ids}
    bad = 0
    for i, k, ar in zip(ids, n, area):
        hit = cell == want[int(i)]
        bad += int(hit.sum()) != k or abs(float(s[hit].sum()) - ar) > 1e-6 * max(ar, 1)
    print(f"check against NumPy on {len(x):,} buildings: {bad} of {len(ids)} tiles differ")
    inside = np.isin(cell, (col // sz) + 100_000 * (row // sz))
    print(f"{int(inside.sum()):,} of the {len(x):,} buildings lie in any tile of this scene")
    out["check_bad"] = int(bad)
if a.json:
    json.dump(out, open(a.json, "w"), indent=1)
db.close()
