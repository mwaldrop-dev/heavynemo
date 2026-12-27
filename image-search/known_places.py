"""Where do known container terminals and airports rank among all tiles? Usage: known_places.py STORE_DIR"""
import sys

import numpy as np

from tiles import PIXEL, read_store, scene_grid, to_lonlat

t, v = read_store(sys.argv[1])
v = v.astype(float)
row, col = t["chip_row"].to_numpy(), t["chip_col"].to_numpy()
epsg, ulx, uly = scene_grid(t["source_id"][0].as_py())


def tile(lat, lon):
    x, y = to_lonlat(epsg).transform(lon, lat, direction="INVERSE")
    hit = np.flatnonzero((col == (x - ulx) // PIXEL // 128 * 128) & (row == (uly - y) // PIXEL // 128 * 128))
    return int(hit[0]) if len(hit) else None


groups = {
    "container terminals": {"Port Newark": (40.685, -74.150), "container docks": (40.6781, -74.1445), "Elizabeth": (40.6667, -74.1446),
                            "Bayonne": (40.6660, -74.0689), "Howland Hook": (40.6413, -74.1880), "Red Hook": (40.6840, -74.0080)},
    "airports": {"Newark": (40.690, -74.172), "LaGuardia": (40.777, -73.873), "Teterboro": (40.850, -74.061), "JFK west": (40.6521, -73.8117)},
}
for g, places in groups.items():
    ids = {n: tile(*p) for n, p in places.items()}
    print(g, ids)
    for n, q in ids.items():
        if q is None:
            continue
        rank = np.empty(len(v), int)
        rank[np.argsort(-(v @ v[q]), kind="stable")] = np.arange(len(v))
        print(f"  from {n:16s}", {m: int(rank[i]) for m, i in ids.items() if i is not None and i != q})
print("rank 1 is the closest of", len(v) - 1, "other tiles")
