"""The same queries in plain GEOS (Shapely) on every CPU thread, without HeavyDB.

This shows how much of a HeavyDB-to-cuGeo gain comes from the GPU and how much from overhead in HeavyDB's own GEOS path.
Times cover the calculation only, with the shapes already parsed in memory, like cuGeo's compute times.
Usage: geos_baseline.py N       writes results/geos_<N>.json. N may be nyN for the real layers of load_overture.py.
"""
import json
import os
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import shapely

from heavy_cugeo import HeavyDB, hex_to_binary

n = sfx = sys.argv[1]
W = os.cpu_count()
db = HeavyDB(host=os.environ.get("HEAVY_HOST", "localhost"), db="cugeo_bench")


def load(table, chunk=250_000):
    out, rows = [], db.scalar(f"SELECT COUNT(*) FROM {table}")
    for lo in range(0, rows, chunk):
        t = db.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM {table} WHERE id >= {lo} AND id < {lo + chunk}")
        out.append(shapely.from_wkb(hex_to_binary(t["g"]).to_numpy()))
    return np.concatenate(out)


P, Z = load(f"parcels_{sfx}_f"), load(f"zones_{sfx}_f")
n = len(P)
pool = ThreadPoolExecutor(W)


def total(fn, *arrays):
    parts = max(W * 8, 1)
    return sum(pool.map(lambda c: fn(*c), zip(*(np.array_split(a, parts) for a in arrays))))


def pairs():
    tree = shapely.STRtree(Z)
    idx = np.array_split(np.arange(n), W * 8)

    def one(i):
        a, b = tree.query(P[i], predicate="intersects")
        return i[a], b
    r = list(pool.map(one, idx))
    return np.concatenate([x[0] for x in r]), np.concatenate([x[1] for x in r])


def overlay(op):
    a, b = pairs()
    return total(lambda x, y: float(shapely.area(op(P[x], Z[y])).sum()), a, b)


Q = {
    "buffer": lambda: total(lambda g: float(shapely.area(shapely.buffer(g, 10.0, quad_segs=8)).sum()), P),
    "hull": lambda: total(lambda g: float(shapely.area(shapely.convex_hull(g)).sum()), P),
    "intersects": lambda: len(pairs()[0]),
    "intersection": lambda: overlay(shapely.intersection),
    "union": lambda: overlay(shapely.union),
    "difference": lambda: overlay(shapely.difference),
}
if sfx.startswith("ny"):
    A, T = load(f"areas_{sfx}_f"), load(f"pts_{sfx}")
    shapely.prepare(A)

    def contains():
        tree = shapely.STRtree(T)
        return sum(pool.map(lambda c: tree.query(c, predicate="contains").shape[1], np.array_split(A, len(A))))
    Q["contains"] = contains
rep = {"n": n, "tables": sfx, "threads": W, "geos": shapely.geos_version_string, "queries": {}}
for name, fn in Q.items():
    runs = []
    for i in range(3):
        t = time.perf_counter()
        ans = fn()
        runs.append(time.perf_counter() - t)
    rep["queries"][name] = {"runs": runs[1:], "median": statistics.median(runs[1:]), "answer": ans}
    print(f"{n:>9} {name:13}{rep['queries'][name]['median']:9.3f}  {ans}", flush=True)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", f"geos_{sfx}.json"), "w") as f:
    json.dump(rep, f, indent=1)
