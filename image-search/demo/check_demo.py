"""Check the demo's three queries against NumPy and GEOS, and time them. HeavyDB must be running on port 6294.

Usage: check_demo.py STORE_DIR K [TILE ...]   (K as in prepare.py; default tiles are the example spots)
"""
import json
import os
import statistics
import sys
import time
from pathlib import Path

import numpy as np
import shapely

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from judge import judge                                  # noqa: E402
from queries import CANDIDATES, inside_sql, near_cells, nearby_exact, nearby_sql, pick, search_sql  # noqa: E402
from score import change                                 # noqa: E402
from tiles import PIXEL, connect, read_store, rows, scene_grid, to_lonlat  # noqa: E402

LOG = os.environ.get("HEAVY_LOG") or "/opt/heavydb-cugeo-pr1115/data/log/heavydb.INFO"
sys.path.insert(0, str(HERE.parent.parent / "scripts" / "cugeo"))
from heavy_cugeo import hex_to_binary                    # noqa: E402

t, v = read_store(sys.argv[1])
w = change(v, None if int(sys.argv[2]) < 0 else int(sys.argv[2]))
epsg, ulx, uly = scene_grid(t["source_id"][0].as_py())
row, col, size = t["chip_row"].to_numpy(), t["chip_col"].to_numpy(), int(t["chip_size"][0].as_py())
chosen = [int(x) for x in sys.argv[3:]]
if not chosen:
    for e in json.loads((HERE / "examples.json").read_text()):
        x, y = to_lonlat(epsg).transform(e["lon"], e["lat"], direction="INVERSE")
        chosen.append(int(np.argmin(np.maximum(np.abs(col + size / 2 - (x - ulx) / PIXEL), np.abs(row + size / 2 - (uly - y) / PIXEL)))))
db, cpu = connect("imagery", True), connect("imagery")


def timed(c, sql, n=4):
    ms = []
    for _ in range(n):
        s = time.perf_counter()
        r = c.sql(sql)
        ms.append(1000 * (time.perf_counter() - s))
    return r, statistics.median(ms[1:]), ms[0]


bad = 0
with open(LOG) as log:
    log.seek(0, 2)
    for q in chosen:
        r, a1, f1 = timed(db, search_sql(q, CANDIDATES))
        ids, sim = rows(r)[:2]
        ok1, _, err = judge(ids, sim, w @ w[q], CANDIDATES)
        kept = pick(ids, row, col, size, q, 50)
        cells = near_cells(kept, row, col, size)
        r, a2, f2 = timed(db, inside_sql(kept))
        got = {i: (n, s) for i, n, s in zip(*rows(r)[:3])}
        r, a3, f3 = timed(db, nearby_sql(kept, cells))
        near = set(rows(r)[0])
        # Independent: every building in a wider ring than the query looked at, counted by NumPy and GEOS.
        wide = ",".join(map(str, near_cells(kept, row, col, size, reach=6)))
        b = cpu.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM demo_buildings WHERE cell IN ({wide})")
        g = shapely.from_wkb(hex_to_binary(b["g"]).combine_chunks().to_numpy(zero_copy_only=False))
        area, c = shapely.area(g), shapely.get_coordinates(shapely.centroid(g))
        # HeavyDB and GEOS put the centroid elsewhere for about 2 buildings in 900,000, so a tile may be one off.
        moved = 0
        for i in kept:
            x0, y1 = ulx + PIXEL * col[i], uly - PIXEL * row[i]
            m = (c[:, 0] >= x0) & (c[:, 0] < x0 + PIXEL * size) & (c[:, 1] <= y1) & (c[:, 1] > y1 - PIXEL * size)
            n, s = got.get(i, (0, 0.0))
            moved += abs(int(m.sum()) - n)
            if int(m.sum()) == n and abs(area[m].sum() - s) > 1e-4 * max(s, 1):
                moved += 1000
        ok2 = moved <= 2
        hit = nearby_exact(np.array(kept), row, col, size, ulx, uly, g)
        want = set(b["id"].to_numpy()[hit].tolist())
        ok3 = near == want and len(rows(r)[0]) == len(near)
        bad += not (ok1 and ok2 and ok3)
        print(f"tile {q}: search {'ok' if ok1 else 'WRONG'} {a1:.0f} ms (first {f1:.0f}); {len(kept)} tiles kept; inside "
              f"{'ok' if ok2 else 'WRONG'} {sum(n for n, _ in got.values()):,} buildings ({moved} off) {a2:.0f} ms (first {f2:.0f}); within 500 m "
              f"{'ok' if ok3 else 'DIFFERS'} HeavyDB+cuGeo {len(near):,}, GEOS {len(want):,}, only in one {len(near ^ want)} {a3:.0f} ms (first {f3:.0f})", flush=True)
    new = log.read()
print("steps that fell back to the CPU:", new.count("Retrying current query step"))
raise SystemExit(bool(bad))