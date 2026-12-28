"""The same two jobs with cuGeo. Upload, compute and download timed apart."""
import sys, time, json, numpy as np, statistics as st; sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import pyarrow as pa, pyarrow.parquet as pq
from coast import Gpu, CUGEO_GB, D as DD
import cugeo.geometry as cg
D = DD + "data/"; clock = lambda: time.clock_gettime(time.CLOCK_MONOTONIC_RAW); gpu = Gpu("cugeo", burst=80)
B, R, T = pq.read_table(D + "b.parquet", columns=["i", "pt", "g"]), pq.read_table(D + "r.parquet", columns=["r", "g"]), pq.read_table(D + "t.parquet")
s = cg.Session(device_memory_limit=int(CUGEO_GB * 2**30)); out = {}
def tiles(n):
    a = clock(); tb = {"p": s.table_from_arrow(B.select(["i", "pt"]).slice(0, n), geometry="pt"), "t": s.table_from_arrow(T, geometry="g")}; b = clock()
    r = s.sql("SELECT p.i AS i, t.t AS t FROM p JOIN t ON ST_Contains(ST_GeomFromWKB(t.g), ST_GeomFromWKB(p.pt))", tables=tb); c = clock(); r = r.to_arrow(); d = clock()
    return (b - a, c - b, d - c), [r["i"].to_numpy(), r["t"].to_numpy()]
def roads(n):
    a = clock(); tb = {"a": s.table_from_arrow(B.select(["i", "g"]).slice(0, n), geometry="g"), "b": s.table_from_arrow(R, geometry="g")}; b = clock()
    r = s.sql("""SELECT q.i AS i, q.r AS r, q.d AS d FROM (SELECT a.i AS i, n.r AS r, ST_Distance(ST_GeomFromWKB(a.g), ST_GeomFromWKB(n.g)) AS d FROM a CROSS JOIN LATERAL
        (SELECT b.r AS r, b.g AS g FROM b ORDER BY ST_GeomFromWKB(a.g) <-> ST_GeomFromWKB(b.g) LIMIT 1) n) q WHERE q.d <= 250""", tables=tb); c = clock()
    r = r.to_arrow(); d = clock(); return (b - a, c - b, d - c), [r[k].to_numpy() for k in ("i", "r", "d")]
for kind, f in (("tiles", tiles), ("roads", roads)):
    for n in (100_000, len(B)):
        w, r = f(n); print(kind, n, "first run: upload %.2f compute %.2f download %.2f s" % w, len(r[0]), "pairs", gpu.smi(), flush=True); gpu.rest()
    runs = []
    for _ in range(3): x, r = f(len(B)); runs.append(x); gpu.rest()
    med = [round(st.median(v), 3) for v in zip(*runs)]; tot = [sum(x) for x in runs]
    out[kind] = dict(upload=med[0], compute=med[1], download=med[2], total_median=round(st.median(tot), 3), runs=[[round(v, 3) for v in x] for x in runs], pairs=len(r[0]), first_full=[round(v, 3) for v in w]); print(kind, out[kind], flush=True)
    o = np.lexsort((r[1], r[0])); np.savez(D + f"gpu_{kind}.npz", *[x[o] for x in r])
out["gpu"] = gpu.end(); json.dump(out, open(D + "geo_gpu.json", "w")); print(out["gpu"])
