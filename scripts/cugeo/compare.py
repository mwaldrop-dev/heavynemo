"""Draft query set: HeavyDB alone against HeavyDB with cuGeo, on the generated layers (see make_data.py).

WARNING: this script uses the one-fragment tables, where HeavyDB runs its GEOS functions on ONE CPU core. Its answers are
valid but its HeavyDB times are not a fair baseline. Use scale.py for times.

Each query runs on both sides and must give the same answer before its times count. For cuGeo there are two times:
  end to end  read the layers from HeavyDB, convert, upload, run the query, return the answer
  query only  the layers are already on the GPU for cuGeo (reused across queries)
Every query runs once to warm up (HeavyDB compiles, cuGeo prepares), then RUNS times; the median is reported.

Usage: compare.py SUFFIX [RUNS] [query ...]       e.g. compare.py 10000 3 buffer dissolve
Writes results/compare_<suffix>.json beside this script.
"""
import json
import os
import statistics
import subprocess
import sys
import time

import numpy as np
import pyarrow as pa

import cugeo.geometry as geo
from heavy_cugeo import HeavyDB, Timer, binary_to_hex, fetch_layer

DB = "cugeo_bench"
G = "ST_GeomFromWKB({0}.g)"
P, Z, Q = G.format("p"), G.format("z"), G.format("q")
JOIN_H = "FROM parcels_{s} p, zones_{s} z WHERE ST_Intersects(p.g, z.g)"
JOIN_C = f"FROM parcels p JOIN zones z ON ST_Intersects({P}, {Z})"

# name: (what it shows, layers cuGeo needs, HeavyDB SQL or None, cuGeo SQL, relative tolerance)
# In HeavyDB, contains and intersects have GPU code; buffer, hull and overlay run on the CPU through GEOS.
QUERIES = {
    "buffer": ("Buffer every parcel by 10 m, total area", ["parcels"],
               "SELECT SUM(ST_Area(ST_Buffer(g, 10.0))) FROM parcels_{s}",
               f"SELECT SUM(ST_Area(ST_Buffer({P}, 10.0))) FROM parcels p", 1e-6),
    "hull": ("Convex hull of every parcel, total area", ["parcels"],
             "SELECT SUM(ST_Area(ST_ConvexHull(g))) FROM parcels_{s}",
             f"SELECT SUM(ST_Area(ST_ConvexHull({P}))) FROM parcels p", 1e-9),
    "intersection": ("Clip parcels to zones, total area", ["parcels", "zones"],
                     f"SELECT SUM(ST_Area(ST_Intersection(p.g, z.g))) {JOIN_H}",
                     f"SELECT SUM(ST_Area(ST_Intersection({P}, {Z}))) {JOIN_C}", 1e-9),
    "union": ("Union each intersecting parcel and zone, total area", ["parcels", "zones"],
              f"SELECT SUM(ST_Area(ST_Union(p.g, z.g))) {JOIN_H}",
              f"SELECT SUM(ST_Area(ST_Union({P}, {Z}))) {JOIN_C}", 1e-9),
    "difference": ("Subtract zones from parcels, total area", ["parcels", "zones"],
                   f"SELECT SUM(ST_Area(ST_Difference(p.g, z.g))) {JOIN_H}",
                   f"SELECT SUM(ST_Area(ST_Difference({P}, {Z}))) {JOIN_C}", 1e-9),
    "dissolve": ("Merge the parcels touching each zone into one shape (HeavyDB has no aggregate union)",
                 ["parcels", "zones"], None,
                 f"SELECT SUM(ST_Area(u)) FROM (SELECT z.id, ST_Union({P}) AS u {JOIN_C} GROUP BY z.id) d", 1e-9),
    # Controls: HeavyDB already runs these on the GPU.
    # Contains differs by about 0.2%: on uncompressed coordinates HeavyDB treats a point within 0.3% of an edge's length
    # from that edge as on the edge, so not contained (point_in_polygon_winding_number). cuGeo and GEOS agree exactly.
    "intersects": ("Control: count parcel and zone pairs that intersect", ["parcels", "zones"],
                   f"SELECT COUNT(*) {JOIN_H}", f"SELECT COUNT(*) {JOIN_C}", 0),
    "contains": ("Control: count points inside parcels", ["parcels", "pts"],
                 "SELECT COUNT(*) FROM pts_{s} q, parcels_{s} p WHERE ST_Contains(p.g, q.g)",
                 f"SELECT COUNT(*) FROM pts q JOIN parcels p ON ST_Contains({P}, {Q})", 5e-3),
}


def timed(fn):
    t = time.perf_counter()
    r = fn()
    return time.perf_counter() - t, r


def gpu_used_mb():
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True)
    return int(out.stdout.split()[0])


def main():
    sfx = sys.argv[1]
    runs = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    names = sys.argv[3:] or list(QUERIES)
    db = HeavyDB(db=DB)
    session = geo.Session()
    layers, report = {}, {"suffix": sfx, "runs": runs, "queries": {}}

    def fetch(layer, timer=None):
        return fetch_layer(db, session, f"{layer}_{sfx}", "g", timer=timer)

    print(f"{'query':13}{'HeavyDB':>9}{'cuGeo e2e':>11}{'query only':>12}{'e2e gain':>10}{'query gain':>12}  check")
    for name in names:
        what, need, hsql, csql, tol = QUERIES[name]
        row = {"what": what, "heavydb_sql": hsql and hsql.format(s=sfx), "cugeo_sql": csql}
        if hsql:
            h = [timed(lambda: db.scalar(hsql.format(s=sfx))) for _ in range(runs + 1)]
            row.update(heavydb_first=h[0][0], heavydb_runs=[t for t, _ in h[1:]], heavydb_answer=h[0][1])
            row["heavydb"] = statistics.median(row["heavydb_runs"])

        def ask(tables):
            return session.sql(csql, tables=tables).rows[0][0]

        try:
            for n in need:
                if n not in layers:
                    layers[n] = fetch(n)
            held = {n: layers[n] for n in need}
            c = [timed(lambda: ask(held)) for _ in range(runs + 1)]
            row.update(cugeo_first=c[0][0], cugeo_runs=[t for t, _ in c[1:]], cugeo_answer=c[0][1])
            row["cugeo_query"] = statistics.median(row["cugeo_runs"])
            e2e, steps = [], []
            for _ in range(runs):
                tm = Timer()
                fresh = {n: fetch(n, tm) for n in need}
                with tm("query"):
                    ask(fresh)
                for r in fresh.values():
                    r.release()
                e2e.append(tm.total)
                steps.append(tm.steps)
            row["cugeo_e2e"] = statistics.median(e2e)
            row["steps"] = {k: statistics.median(s[k] for s in steps) for k in steps[0]}
        except Exception as e:
            row["cugeo_error"] = f"{type(e).__name__}: {e}"[:600]
        report["queries"][name] = row

        if "cugeo_error" in row:
            print(f"{name:13}{row.get('heavydb', float('nan')):9.3f}  cuGeo failed: {row['cugeo_error'][:200]}")
            continue
        if hsql:
            a, b = float(row["heavydb_answer"]), float(row["cugeo_answer"])
            row["relative_difference"] = abs(a - b) / max(abs(a), 1e-300)
            row["match"] = row["relative_difference"] <= tol
            check = ("same" if row["relative_difference"] <= 1e-6 else f"HeavyDB differs by {row['relative_difference']:.2%}, known") if row["match"] else f"DIFFERENT {a} vs {b}"
            print(f"{name:13}{row['heavydb']:9.3f}{row['cugeo_e2e']:11.3f}{row['cugeo_query']:12.3f}"
                  f"{row['heavydb'] / row['cugeo_e2e']:9.1f}x{row['heavydb'] / row['cugeo_query']:11.1f}x  {check}")
        else:
            print(f"{name:13}{'n/a':>9}{row['cugeo_e2e']:11.3f}{row['cugeo_query']:12.3f}{'':22}  "
                  f"no HeavyDB equivalent")
    report["gpu_used_mb"] = gpu_used_mb()
    print("GPU memory in use, both engines:", report["gpu_used_mb"], "MB")

    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, f"compare_{sfx}.json"), "w") as f:
        json.dump(report, f, indent=1, default=str)
    db.close()


if __name__ == "__main__":
    main()
