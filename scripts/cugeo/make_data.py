"""Create the generated benchmark layers in HeavyDB, in their own database `cugeo_bench`.

  parcels  N star-shaped polygons on a jittered 100 m grid, 16 to 64 vertices, overlapping their neighbours
  zones    N/100 larger star-shaped polygons (128 vertices, about 400 m radius), overlapping
  pts      10 N uniform points

Each parcels and zones table also gets a copy named <table>_f split into about 50 fragments. HeavyDB runs its GEOS
functions on one CPU core per fragment, so the split copy lets it use every core.
Above 1,000,000 parcels no point layer is made.

Coordinates are planar metres (no SRID), stored as float64, so both engines read identical values. Fixed seed.
Usage: make_data.py N [suffix]     tables are named parcels_<suffix>, zones_<suffix>, pts_<suffix>
"""
import sys

import numpy as np
import pyarrow as pa

from heavy_cugeo import HeavyDB, binary_to_hex

DB = "cugeo_bench"


def polygons_wkb(cx, cy, radius, nvert, rng):
    """WKB for one ring per polygon: sorted angles with jitter, radius varying by up to 25%. Always simple."""
    n = len(cx)
    off = np.concatenate([[0], np.cumsum(nvert)])
    row = np.repeat(np.arange(n), nvert)
    k = np.arange(off[-1]) - off[row]
    ang = 2 * np.pi * (k + rng.uniform(0, 0.8, off[-1])) / nvert[row]
    r = radius[row] * rng.uniform(0.75, 1.0, off[-1])
    x, y = cx[row] + r * np.cos(ang), cy[row] + r * np.sin(ang)
    head = np.dtype([("bo", "u1"), ("type", "<u4"), ("rings", "<u4"), ("n", "<u4")])
    out = []
    for i in range(n):
        s, e = off[i], off[i + 1]
        xy = np.empty((e - s + 1, 2), "<f8")
        xy[:-1, 0], xy[:-1, 1] = x[s:e], y[s:e]
        xy[-1] = xy[0]
        out.append(np.array((1, 3, 1, e - s + 1), head).tobytes() + xy.tobytes())
    return pa.array(out, pa.large_binary())


def main():
    n = int(sys.argv[1])
    sfx = sys.argv[2] if len(sys.argv) > 2 else str(n)
    rng = np.random.default_rng(20261225)
    side = int(np.ceil(np.sqrt(n)))
    extent = side * 100.0

    root = HeavyDB()
    root.sql(f"CREATE DATABASE IF NOT EXISTS {DB}")
    root.close()
    db = HeavyDB(db=DB)

    def poly_table(name, cx, cy, radius, nvert):
        g = polygons_wkb(cx, cy, radius, nvert, rng)
        t = pa.table({"id": pa.array(np.arange(len(cx), dtype=np.int32)), "g": binary_to_hex(g)})
        db.sql(f"DROP TABLE IF EXISTS {name}")
        db.sql(f"CREATE TABLE {name} (id INTEGER, g GEOMETRY(POLYGON))")
        for s in range(0, len(cx), 100_000):
            db.load_arrow(name, t.slice(s, 100_000).combine_chunks())
        frag = max(len(cx) // 50, 1000)
        db.sql(f"DROP TABLE IF EXISTS {name}_f")
        db.sql(f"CREATE TABLE {name}_f AS SELECT * FROM {name} WITH (fragment_size={frag})")
        print(name, db.scalar(f"SELECT COUNT(*) FROM {name}"), "polygons,", int(nvert.sum()), "vertices")

    i = np.arange(n)
    poly_table(f"parcels_{sfx}", (i % side + 0.5) * 100 + rng.uniform(-20, 20, n),
               (i // side + 0.5) * 100 + rng.uniform(-20, 20, n), rng.uniform(35, 70, n), rng.integers(16, 65, n))
    m = max(n // 100, 4)
    poly_table(f"zones_{sfx}", rng.uniform(0, extent, m), rng.uniform(0, extent, m),
               rng.uniform(300, 500, m), np.full(m, 128))

    if n > 1_000_000:
        return
    p = 10 * n
    name = f"pts_{sfx}"
    db.sql(f"DROP TABLE IF EXISTS {name}")
    db.sql(f"CREATE TABLE {name} (id INTEGER, x DOUBLE, y DOUBLE, g GEOMETRY(POINT))")
    x, y = rng.uniform(0, extent, p), rng.uniform(0, extent, p)
    rec = np.empty(p, np.dtype([("bo", "u1"), ("type", "<u4"), ("x", "<f8"), ("y", "<f8")]))
    rec["bo"], rec["type"], rec["x"], rec["y"] = 1, 1, x, y
    g = pa.Array.from_buffers(pa.large_binary(), p, [None, pa.py_buffer(np.arange(p + 1, dtype=np.int64) * 21),
                                                     pa.py_buffer(rec.tobytes())])
    t = pa.table({"id": pa.array(np.arange(p, dtype=np.int32)), "x": x, "y": y, "g": binary_to_hex(g)})
    for s in range(0, p, 500_000):
        db.load_arrow(name, t.slice(s, 500_000).combine_chunks())
    print(name, db.scalar(f"SELECT COUNT(*) FROM {name}"), "points")
    db.close()


if __name__ == "__main__":
    main()
