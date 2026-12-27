"""Time and check pull request 1115's tf_cugeo_* functions on the same buildings as our fork's functions.

Usage: compare.py LABEL PORT buffer|clip ROWS [ROWS ...]     results are added to results.json under LABEL
Port 6294 is the PR (with or without our handover change), 6284 our fork. Run one server at a time.
"""
import json
import os
import statistics
import sys
import time

import numpy as np
import shapely

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "cugeo"))
from heavy_cugeo import HeavyDB  # noqa: E402

DIST = 10.0


def timed(db, text, runs):
    out = []
    for _ in range(runs + 1):  # the first run warms up and is dropped
        t = time.perf_counter()
        answer = db.scalar(text)
        out.append(time.perf_counter() - t)
    return dict(first=out[0], median=statistics.median(out[1:]), low=min(out[1:]), high=max(out[1:]), answer=answer)


def main():
    label, port, what = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    pr = port != 6284
    path = os.path.join(HERE, "results.json")
    results = json.load(open(path)) if os.path.exists(path) else {}
    for n in map(int, sys.argv[4:]):
        db = HeavyDB(port=port)
        # CPU query mode is the PR's best case: cuGeo still uses the GPU, but HeavyDB's own GPU join took 7 s here (0.09 s on CPU).
        db.set_device(not os.environ.get("CPU"))
        b, z = f"b{n}", f"z{n}"
        if what == "buffer":
            tf = (f"TABLE(tf_cugeo_st_buffer(CURSOR(SELECT g FROM {b}), {DIST}, 8))" if pr
                  else f"TABLE(cugeo_buffer(CURSOR(SELECT id, g FROM {b}), {DIST}))")
        else:
            # The PR clips row by row, so HeavyDB has to find the pairs first. Ours finds them on the GPU.
            tf = (f"TABLE(tf_cugeo_st_intersection(CURSOR(SELECT p.g, z.g FROM {b}_f p, {z} z WHERE ST_Intersects(p.g, z.g))))" if pr
                  else f"TABLE(cugeo_intersection(CURSOR(SELECT id, g FROM {b}), CURSOR(SELECT id, g FROM {z})))")
        if os.environ.get("SCALE"):  # our additions to the PR
            tf = (f"TABLE(tf_cugeo_st_buffer_by_id(CURSOR(SELECT id, g FROM {b}), {DIST}, 8))" if what == "buffer"
                  else f"TABLE(tf_cugeo_st_intersection_join(CURSOR(SELECT id, g FROM {b}), CURSOR(SELECT id, g FROM {z})))")
        area = (f"SELECT SUM(area) FROM TABLE(tf_cugeo_st_area(CURSOR(SELECT geom FROM {tf})))" if pr
                else f"SELECT SUM(ST_Area(geom)) FROM {tf}")
        entry = {}
        runs = 5 if n <= 100_000 else 3 if n <= 1_000_000 else 2
        # NOAREA: the unmodified PR aborts HeavyDB when one table function reads another's shapes in GPU mode.
        queries = [("count", f"SELECT COUNT(*) FROM {tf}"), ("area", area)][:1 if os.environ.get("NOAREA") else 2]
        for name, text in queries:
            try:
                entry[name] = timed(db, text, runs)
                e = entry[name]
                print(f"{label} {what} {n:,} {name}: {e['median']:.3f} s ({e['low']:.3f}-{e['high']:.3f}), first {e['first']:.3f}, answer {e['answer']}", flush=True)
            except Exception as ex:
                entry[name] = dict(error=str(getattr(ex, "error_msg", ex))[:500])
                print(f"{label} {what} {n:,} {name}: FAILED {entry[name]['error']}", flush=True)
                break
        results.setdefault(label, {}).setdefault(what, {})[str(n)] = entry
        json.dump(results, open(path, "w"), indent=1)


if __name__ == "__main__":
    main()
