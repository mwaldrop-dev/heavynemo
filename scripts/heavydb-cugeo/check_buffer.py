"""Check and time cugeo_buffer against ST_Buffer inside the HeavyDB fork (port 6284).

Real Overture buildings are copied, read-only, from the normal HeavyDB (port 6274, database cugeo_bench).
Usage: check_buffer.py [ROWS ...]      default 10000 100000. Also 1000000, 4000000 or 9634452 (all of them).
"""
import json
import os
import statistics
import sys
import time

import numpy as np
import pyarrow as pa
import shapely

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cugeo"))
from heavy_cugeo import HeavyDB, binary_to_hex, hex_to_binary  # noqa: E402

DIST = 10.0
RUNS = 5
REUSE = bool(os.environ.get("REUSE_TABLES"))  # keep the tables an earlier run loaded
OLD_ST = os.environ.get("REUSE_ST_TIMES")  # results file whose ST_Buffer times to keep; its answers are still recomputed
SOURCES = {1_000_000: "parcels_ny1000000", 4_000_000: "parcels_ny4000000", 9_634_452: "parcels_nyall"}


def geoms(table, column):
    return shapely.from_wkb(hex_to_binary(table[column]).to_numpy(zero_copy_only=False))


def load(src, db, n):
    if REUSE:
        assert db.scalar(f"SELECT COUNT(*) FROM b{n}") == db.scalar(f"SELECT COUNT(*) FROM b{n}_f") == n
        return
    db.sql(f"DROP TABLE IF EXISTS b{n}")
    db.sql(f"CREATE TABLE b{n} (id INTEGER, g GEOMETRY(POLYGON))")
    source, step = SOURCES.get(n, "parcels_ny100000"), 1_000_000  # one transfer cannot exceed 2 GB
    for a in range(0, n, step):
        t = src.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM {source} WHERE id >= {a} AND id < {min(a + step, n)}")
        g = shapely.to_wkb(geoms(t, "g"), byte_order=1)
        db.load_arrow(f"b{n}", pa.table({"id": t["id"].combine_chunks(), "g": binary_to_hex(pa.array(g, pa.large_binary()))}))
    # The split copy lets ST_Buffer use every core, which is its best case.
    db.sql(f"DROP TABLE IF EXISTS b{n}_f")
    db.sql(f"CREATE TABLE b{n}_f AS SELECT * FROM b{n} WITH (fragment_size={max(n // 50, 10)})")
    assert db.scalar(f"SELECT COUNT(*) FROM b{n}") == n


def by_id(t):
    order = np.argsort(t["id"].to_numpy())
    return t["id"].to_numpy()[order], t["a"].to_numpy()[order], order


def timed(db, text, runs):
    if runs > 2:
        db.scalar(text)  # warm up; the checks have already done that for the largest size
    out = []
    for _ in range(runs):
        t0 = time.perf_counter()
        answer = db.scalar(text)
        out.append(time.perf_counter() - t0)
    return statistics.median(out), min(out), max(out), answer


def main():
    sizes = [int(a) for a in sys.argv[1:]] or [10_000, 100_000]
    assert all(n <= 100_000 or n in SOURCES for n in sizes), "no source table of that size"
    src, db = HeavyDB(db="cugeo_bench"), HeavyDB(port=6284)
    results, failed = {}, False
    for n in sizes:
        runs = RUNS if n <= 1_000_000 else 3 if n <= 4_000_000 else 2  # large runs are long and vary little
        load(src, db, n)
        cu = f"TABLE(cugeo_buffer(CURSOR(SELECT id, g FROM b{n}), {DIST}))"
        ids1, a1, _ = by_id(db.arrow(f"SELECT id, ST_Area(ST_Buffer(g, {DIST})) AS a FROM b{n}_f"))
        ids2, a2, _ = by_id(db.arrow(f"SELECT id, ST_Area(geom) AS a FROM {cu}"))
        assert len(ids1) == n and (ids1 == ids2).all(), "ids differ"
        rel = np.abs(a1 - a2) / a1
        # Same area could hide a moved shape, so compare the outlines of up to 20,000 rows as well. HeavyDB cannot return
        # ST_Buffer's shape itself, so the reference is GEOS, which is what ST_Buffer runs.
        few = f"b{n} WHERE MOD(id, {max(n // 20000, 1)}) = 0"
        g1 = db.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM {few}")
        c = db.sql(f"SELECT id, geom FROM TABLE(cugeo_buffer(CURSOR(SELECT id, g FROM {few}), {DIST}))").row_set.columns
        o1, o2 = np.argsort(g1["id"].to_numpy()), np.argsort(c[0].data.int_col)
        s1 = shapely.buffer(geoms(g1, "g")[o1], DIST, quad_segs=8)
        s2 = shapely.from_wkt(c[1].data.str_col)[o2]
        assert len(s1) == len(s2) > 0
        off = shapely.area(shapely.symmetric_difference(s1, s2)) / shapely.area(s1)
        # HeavyDB's ST_Area multiplies full map coordinates (about 4.5 million metres north), which costs it digits.
        # GEOS works relative to the first vertex, so it shows how much of the difference is only that rounding.
        pos = np.searchsorted(ids1, g1["id"].to_numpy()[o1])
        exact1, exact2 = shapely.area(s1), shapely.area(s2)
        rounding = float((np.abs(a1[pos] - exact1) / exact1).max())
        shape = float((np.abs(exact2 - exact1) / exact1).max())
        print(f"   ST_Area's own rounding on ST_Buffer's shapes: up to {rounding:.2e}; same shapes measured by GEOS "
              f"differ by {shape:.2e}")
        # Where the two areas differ by more than rounding, ask GEOS which one is right.
        odd = ids1[rel > 1e-5]
        cugeo_right = True
        if len(odd):
            assert len(odd) <= 1000, f"{len(odd)} rows differ"
            t = db.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM b{n} WHERE id IN ({','.join(map(str, odd))})")
            ref = dict(zip(t["id"].to_pylist(), shapely.area(shapely.buffer(geoms(t, "g"), DIST, quad_segs=8))))
            for i in odd:
                k = np.searchsorted(ids1, i)
                good = abs(a2[k] - ref[i]) / ref[i] < 1e-5
                cugeo_right &= bool(good)
                print(f"   id {i}: ST_Buffer {a1[k]:.4f}, cugeo_buffer {a2[k]:.4f}, GEOS {ref[i]:.4f}: cuGeo {'agrees with GEOS' if good else 'IS WRONG'}")
        ok = bool(shape < 1e-8 and off.max() < 1e-8 and cugeo_right and shapely.is_valid(s2).all())
        failed |= not ok
        print(f"{n:,}: worst area difference {rel.max():.2e}, worst outline difference {off.max():.2e} over {len(s1):,}, "
              f"{'MATCH' if ok else 'MISMATCH'}", flush=True)
        if OLD_ST:
            with open(OLD_ST.format(n)) as f:
                st = tuple(json.load(f)[str(n)]["st_buffer"])
            assert abs(st[3] - a1.sum()) / st[3] < 1e-9, "saved ST_Buffer answer differs"
            print("   ST_Buffer time kept from an earlier run")
        else:
            st = timed(db, f"SELECT SUM(ST_Area(ST_Buffer(g, {DIST}))) FROM b{n}_f", runs)
        ct = timed(db, f"SELECT SUM(ST_Area(geom)) FROM {cu}", runs)
        print(f"   ST_Buffer    {st[0]:.3f} s ({st[1]:.3f}-{st[2]:.3f})  sum {st[3]:.6f}")
        print(f"   cugeo_buffer {ct[0]:.3f} s ({ct[1]:.3f}-{ct[2]:.3f})  sum {ct[3]:.6f}   {st[0] / ct[0]:.1f}x", flush=True)
        results[n] = dict(st_buffer=st, cugeo_buffer=ct, worst_area=float(rel.max()), worst_outline=float(off.max()), st_area_rounding=rounding, worst_shape_area=shape, match=ok, rows_st_buffer_differs=len(odd))
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "check_buffer.json"), "w") as f:
        json.dump(results, f, indent=1)
    src.close()
    db.close()
    sys.exit(failed)


if __name__ == "__main__":
    main()
