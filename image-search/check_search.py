"""Compare HeavyDB's look-alike search with an exact NumPy ranking of the same fingerprints.

Usage: check_search.py STORE_DIR DATABASE [--query TILE_ID ...] [--k 50] [--runs 5] [--gpu] [--json FILE]
CPU mode unless --gpu is given; this literal form falls back to the CPU even then (see gpu_variants.py). See judge.py for what counts as right.
"""
import argparse
import json
import statistics
import time

import numpy as np

from judge import judge
from tiles import connect, literal, read_store, rows

ap = argparse.ArgumentParser()
ap.add_argument("store")
ap.add_argument("database")
ap.add_argument("--query", type=int, nargs="*")
ap.add_argument("--k", type=int, default=50)
ap.add_argument("--runs", type=int, default=5)
ap.add_argument("--gpu", action="store_true")
ap.add_argument("--json")
a = ap.parse_args()

_, v = read_store(a.store)
v64 = v.astype(np.float64)
v64 /= np.linalg.norm(v64, axis=1, keepdims=True)
queries = a.query or np.random.default_rng(1).choice(len(v), 5, replace=False).tolist()
db = connect(a.database, a.gpu)
bad, times, out = 0, [], []
for q in queries:
    sql = (f"SELECT tile_id, DOT_PRODUCT(fingerprint, {literal(v[q])}) AS similarity "
           f"FROM image_tiles ORDER BY similarity DESC LIMIT {a.k}")
    for r in range(a.runs + 1):
        t = time.perf_counter()
        res = db.sql(sql)
        if r:                                            # the first run warms up
            times.append(1000 * (time.perf_counter() - t))
    ids, sim = rows(res)[:2]
    ok, same, err = judge(ids, sim, v64 @ v64[q], a.k)
    bad += not ok
    out.append({"query": int(q), "ok": ok, "identical_order": same, "max_score_error": err})
    print(f"tile {q}: {'ok' if ok else 'WRONG'}; order {'identical' if same else 'not identical'}; "
          f"largest score difference {err:.1e}; best other match {sim[1]:.4f}, number {len(sim)} {sim[-1]:.4f}")
res = {"mode": "GPU" if a.gpu else "CPU", "tiles": len(v), "k": a.k, "queries": out,
       "median_ms": statistics.median(times), "max_ms": max(times)}
print(f"{res['mode']} mode, {len(v)} tiles: median {res['median_ms']:.0f} ms, slowest {res['max_ms']:.0f} ms "
      f"over {len(times)} runs; {bad} of {len(queries)} queries wrong")
if a.json:
    with open(a.json, "w") as f:
        json.dump(res, f, indent=1)
db.close()
raise SystemExit(bool(bad))
