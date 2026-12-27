"""Art-of-the-possible benchmark: how HeavyDB and cuGeo times change as the data grows.

HeavyDB is timed at its best: every query runs on both table layouts (one fragment on the GPU, many fragments on the
CPU, where its GEOS functions use every core) and the faster median counts.
cuGeo is timed two ways, never mixed:
  compute     layers already on the GPU; the ceiling cuGeo could add if it lived inside HeavyDB
  end to end  compute plus reading the needed layers out of HeavyDB today (export, convert, upload)
Answers must agree (relative tolerance per query in compare.py) or the row is marked.

Usage: scale.py N [N ...]      writes results/scale_<gpu>_<N>.json. Layers come from make_data.py N.
       scale.py nyN [nyN ...]  the same on real Overture buildings, from load_overture.py N.
Runs unchanged on another machine or GPU: set HEAVY_HOST for a HeavyDB elsewhere.
"""
import json
import os
import statistics
import subprocess
import sys
import time

import pyarrow as pa

import cugeo.geometry as geo
from compare import QUERIES
from heavy_cugeo import HeavyDB, Timer, hex_to_binary

CHUNK = 500_000        # rows per export request; one Thrift reply must stay under 2 GB
BUDGET = 20            # seconds of measured runs per query and engine, after which no further run starts
# Buffer makes far more geometry than it reads. Past about 500,000 parcels it does not fit 16 GB in one go and slows
# about 4 times, so cuGeo buffers this many parcels per query. A larger GPU can take more: set BUFFER_BATCH.
BUFFER_BATCH = int(os.environ.get('BUFFER_BATCH', 250_000))
HERE = os.path.dirname(os.path.abspath(__file__))


# Real data: contains asks which administrative areas each building's point is in.
REAL_CONTAINS = ("Find every area each building is in", ["areas", "pts"],
                 "SELECT COUNT(*) FROM pts_{s} q, areas_{s} p WHERE ST_Contains(p.g, q.g)",
                 "SELECT COUNT(*) FROM pts q JOIN areas p "
                 "ON ST_Contains(ST_GeomFromWKB(p.g), ST_GeomFromWKB(q.g))", 5e-3)


def smi(field):
    return subprocess.run(["nvidia-smi", f"--query-gpu={field}", "--format=csv,noheader,nounits"],
                          capture_output=True, text=True).stdout.strip().split("\n")[0]


def median_runs(fn, runs=3):
    """One warm-up, then up to `runs` timed runs. Returns (warm-up seconds, [seconds], answer)."""
    out, first, answer = [], None, None
    for i in range(runs + 1):
        t = time.perf_counter()
        answer = fn()
        s = time.perf_counter() - t
        if i == 0:
            first = s
        else:
            out.append(s)
        if i and sum(out) > BUDGET:
            break
    return first, out, answer


def fetch(db, session, table, rows, timer):
    parts = []
    for lo in range(0, rows, CHUNK):
        with timer("export"):
            t = db.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM {table} WHERE id >= {lo} AND id < {lo + CHUNK}")
        with timer("convert"):
            parts.append(t.set_column(1, "g", hex_to_binary(t["g"])))
    with timer("upload"):
        return session.table_from_arrow(pa.concat_tables(parts), geometry="g")


def bench(sfx):
    db = HeavyDB(host=os.environ.get("HEAVY_HOST", "localhost"), db="cugeo_bench")
    real = sfx.startswith("ny")
    n = db.scalar(f"SELECT COUNT(*) FROM parcels_{sfx}")
    queries = {**QUERIES, "contains": REAL_CONTAINS} if real else QUERIES
    # Without a limit cuGeo filled all 16 GB here, and Windows then paged GPU memory instead of refusing.
    # Do not raise this on the laptop: at 12.5 GB the GPU driver hung and froze it (2026-12-25).
    # Tables too big for the limit: see slices.py.
    limit = float(os.environ.get('CUGEO_GPU_GB', int(smi('memory.total')) / 1024 * 0.55))
    session = geo.Session(device_memory_limit=int(limit * 2**30))
    names = [q for q in queries if real or n <= 1_000_000 or q != "contains"]
    rep = {"n": n, "tables": sfx, "gpu": smi("name"), "gpu_memory_mb": smi("memory.total"), "cugeo_limit_gb": limit, "queries": {}, "layers": {}}

    # HeavyDB first, then release its GPU memory so cuGeo has room.
    heavy = {}
    slug = rep["gpu"].replace("NVIDIA ", "").replace(" ", "_")
    out = os.path.join(HERE, "results", f"scale_{slug}_{sfx}.json")
    if os.environ.get("REUSE_HEAVYDB"):                # keep the HeavyDB times already in the results file
        with open(out) as f:
            heavy = {q: r["heavydb"] for q, r in json.load(f)["queries"].items() if r.get("heavydb")}
    for q in [] if heavy else names:
        sql = queries[q][2]
        if not sql:
            continue
        sql = sql.format(s=sfx)
        split = sql
        for l in ("parcels", "zones", "areas"):
            split = split.replace(f"{l}_{sfx}", f"{l}_{sfx}_f")
        res = {}
        modes = [("gpu_one_fragment", True, sql), ("cpu_split", False, split)]
        if n > 100_000 and q not in ("intersects", "contains") and not (real and q == "hull"):
            modes = modes[1:]      # GEOS functions: one fragment means one core, 5 to 12 times slower at 100,000
        for mode, gpu, text in modes:
            db.set_device(gpu)
            first, runs, ans = median_runs(lambda: db.scalar(text))
            res[mode] = {"first": first, "runs": runs, "median": statistics.median(runs), "answer": ans, "sql": text}
        best = min(res, key=lambda m: res[m]["median"])
        heavy[q] = {"best_mode": best, "best": res[best]["median"], "answer": res[best]["answer"], "modes": res}
        print(f"  HeavyDB {q:13}", {m: round(r["median"], 3) for m, r in res.items()}, flush=True)
    db.set_device(True)
    db.sql("ALTER SYSTEM CLEAR GPU MEMORY")

    layers = {}
    for layer in sorted({l for q in names for l in queries[q][1]}):
        tab = f"{layer}_{sfx}" + ("" if layer == "pts" else "_f")
        rows = db.scalar(f"SELECT COUNT(*) FROM {tab}")
        steps = []
        for _ in range(2):                             # first pass warms HeavyDB's compile
            tm = Timer()
            if layer in layers:
                layers.pop(layer).release()
            layers[layer] = fetch(db, session, tab, rows, tm)
            steps.append(tm.steps)
        rep["layers"][layer] = {"rows": rows, "steps": steps[-1], "seconds": sum(steps[-1].values())}
        print(f"  transfer {layer}: {rows} rows,", {k: round(v, 3) for k, v in steps[-1].items()}, flush=True)

    print(f"{n:>9} {'query':13}{'HeavyDB best':>13}{'cuGeo compute':>14}{'gain':>8}{'end to end':>12}{'gain':>8}  check")
    for q in names:
        what, need, _, csql, tol = queries[q]
        row = {"what": what, "heavydb": heavy.get(q), "cugeo_sql": csql}
        rep["queries"][q] = row
        try:
            held = {l: layers[l] for l in need}
            texts = [csql] if q != 'buffer' or n <= BUFFER_BATCH else [
                f'{csql} WHERE p.id >= {lo} AND p.id < {lo + BUFFER_BATCH}' for lo in range(0, n, BUFFER_BATCH)]
            first, runs, ans = median_runs(lambda: sum(session.sql(x, tables=held).rows[0][0] for x in texts))
            row['batches'] = len(texts)
        except Exception as e:
            row["cugeo_error"] = f"{type(e).__name__}: {e}"[:800]
            print(f"{n:>9} {q:13} cuGeo failed: {row['cugeo_error'][:220]}", flush=True)
            continue
        c = statistics.median(runs)
        e = c + sum(rep["layers"][l]["seconds"] for l in need)
        row.update(compute=c, compute_first=first, compute_runs=runs, answer=ans, end_to_end=e,
                   gpu_used_mb=smi("memory.used"))
        h = heavy.get(q)
        if h:
            d = abs(float(h["answer"]) - float(ans)) / abs(float(h["answer"]))
            row.update(difference=d, compute_gain=h["best"] / c, end_to_end_gain=h["best"] / e)
            check = "same" if d <= 1e-6 else (f"HeavyDB differs {d:.2%}, known" if d <= tol else f"DIFFERENT {d:.2e}")
            print(f"{n:>9} {q:13}{h['best']:13.3f}{c:14.3f}{h['best'] / c:7.1f}x{e:12.3f}{h['best'] / e:7.2f}x  {check}", flush=True)
        else:
            print(f"{n:>9} {q:13}{'n/a':>13}{c:14.3f}{'':8}{e:12.3f}", flush=True)
    for l in layers.values():
        l.release()
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    with open(out, "w") as f:
        json.dump(rep, f, indent=1, default=str)
    db.close()


if __name__ == "__main__":
    for size in sys.argv[1:]:
        bench(size)
