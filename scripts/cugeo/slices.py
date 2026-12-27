"""The four join queries on all 9.6 million real buildings, with the buildings on the GPU in slices so they fit.

scale.py cannot fit these queries in its GPU memory limit. Prints times and gains against the HeavyDB times in the results file.
Cut down from the script that measured results/slices_nyall.json; this shortened form has not been run.
"""
import glob, json, os, statistics, time
import pyarrow as pa
import cugeo.geometry as geo
from compare import QUERIES
from heavy_cugeo import HeavyDB, hex_to_binary
db = HeavyDB(db="cugeo_bench")
def get(tab, rows):
    p = []
    for lo in range(0, rows, 500_000):
        t = db.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM {tab} WHERE id >= {lo} AND id < {lo+500_000}")
        p.append(t.set_column(1, "g", hex_to_binary(t["g"])))
    return pa.concat_tables(p)
N = 9635476
P, Z = get("parcels_nyall_f", N), get("zones_nyall_f", 578)
old = json.load(open(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "scale_*_nyall.json"))[0]))
for gb, size in ((8.8, 5_000_000),):
    try:
        s = geo.Session(device_memory_limit=int(gb * 2**30))
        z = s.table_from_arrow(Z, geometry="g")
        ps = [s.table_from_arrow(P.slice(o, size), geometry="g") for o in range(0, N, size)]
        for q in ("intersects", "intersection", "union", "difference"):
            r = []
            for _ in range(4):
                t = time.perf_counter()
                a = sum(s.sql(QUERIES[q][3], tables={"parcels": p, "zones": z}).rows[0][0] for p in ps)
                r.append(time.perf_counter() - t)
            h = old["queries"][q]["heavydb"]; m = statistics.median(r[1:])
            print(gb, size, q, [round(x, 3) for x in r], f"HeavyDB {h['best']:.2f} gain {h['best']/m:.1f}x diff {abs(a-float(h['answer']))/float(h['answer']):.1e}", flush=True)
    except Exception as e:
        print(gb, size, "FAILED", str(e)[:900], flush=True)
    for x in list(locals().get("ps", [])) + [z]: x.release()
    ps = []; del s
