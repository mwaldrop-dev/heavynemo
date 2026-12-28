"""GEOS (shapely STRtree) on all cores: buildings in photo tiles, nearest named road within 250 m. Loading and results timed apart."""
import time, json, os, numpy as np, pyarrow.parquet as pq, shapely, multiprocessing as mp, statistics as st
D = __import__("coast").D + "data/"; clock = lambda: time.clock_gettime(time.CLOCK_MONOTONIC_RAW)
B, R, T = pq.read_table(D + "b.parquet", columns=["pt", "g"]), pq.read_table(D + "r.parquet"), pq.read_table(D + "t.parquet"); out = {}
t = clock(); pt = shapely.from_wkb(B["pt"].to_numpy()); tl = shapely.from_wkb(T["g"].to_numpy()); out["tiles_load"] = clock() - t
t = clock(); bg = shapely.from_wkb(B["g"].to_numpy()); rg = shapely.from_wkb(R["g"].to_numpy()); out["roads_load"] = clock() - t; N = len(bg)
def f_tiles(se): i, j = tree.query(pt[se[0]:se[1]], predicate="within"); return i + se[0], j
def f_roads(se): (i, j), d = tree.query_nearest(bg[se[0]:se[1]], max_distance=250, return_distance=True, all_matches=True); return i + se[0], j, d
def go(kind, w):
    global tree
    t = clock(); tree = shapely.STRtree(tl if kind == "tiles" else rg); tree.query(shapely.box(0, 0, 1, 1)); ch = 8000; se = [(a, min(N, a + ch)) for a in range(0, N, ch)]
    with mp.get_context("fork").Pool(w) as p: r = p.map(f_tiles if kind == "tiles" else f_roads, se, chunksize=1)
    r = [np.concatenate(x) for x in zip(*r)]; return clock() - t, r
for kind in ("tiles", "roads"):
    best = None
    for w in sorted({max(1, os.cpu_count() * k // 8) for k in (5, 6, 7, 8)}):
        s, r = go(kind, w); print(kind, w, "processes", round(s, 2), "s", len(r[0]), "pairs", flush=True)
        if best is None or s < best[0]: best = (s, w)
    ss = [go(kind, best[1])[0] for _ in range(3)]; out[kind] = dict(processes=best[1], runs=[round(x, 3) for x in ss], median=round(st.median(ss), 3), pairs=len(r[0]))
    o = np.lexsort((r[1], r[0])); np.savez(D + f"cpu_{kind}.npz", *[x[o] for x in r])
json.dump(out, open(D + "geo_cpu.json", "w")); print(json.dumps(out))
