"""Check and time cugeo_intersection against ST_Intersection inside the HeavyDB fork (port 6284).

Clips Overture buildings to the neighbourhoods they touch. Buildings are the tables check_buffer.py loads; the
neighbourhoods are copied, read-only, from the normal HeavyDB (port 6274, database cugeo_bench).
Usage: check_clip.py [ROWS ...]      default 10000 100000. Also 1000000, 4000000 or 9634452 (all of them).
"""
import json
import os
import sys

import numpy as np
import pyarrow as pa
import shapely

import check_buffer
from check_buffer import HeavyDB, binary_to_hex, geoms, timed

ZONES = {1_000_000: "zones_ny1000000", 4_000_000: "zones_ny4000000", 9_634_452: "zones_nyall"}
MOST = 20_000  # shapes compared in full, of each kind


def load_zones(src, db, n):
    t = src.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM {ZONES.get(n, 'zones_ny100000')}")
    g = geoms(t, "g")
    db.sql(f"DROP TABLE IF EXISTS z{n}")
    db.sql(f"CREATE TABLE z{n} (id INTEGER, g GEOMETRY(POLYGON))")
    db.load_arrow(f"z{n}", pa.table({"id": t["id"].combine_chunks(),
                                     "g": binary_to_hex(pa.array(shapely.to_wkb(g, byte_order=1), pa.large_binary()))}))
    return dict(zip(t["id"].to_pylist(), g))


def pairs(t):
    """Sorted pair keys and areas. A pair that only touches has no area."""
    key = t["id"].to_numpy().astype(np.int64) << 32 | t["z"].to_numpy()
    area = t["a"].combine_chunks().fill_null(0.0).to_numpy()
    order = np.argsort(key)
    return key[order], area[order]


def main():
    sizes = [int(a) for a in sys.argv[1:]] or [10_000, 100_000]
    assert all(n <= 100_000 or n in ZONES for n in sizes), "no source table of that size"
    src, db = HeavyDB(db="cugeo_bench"), HeavyDB(port=6284)
    failed = False
    for n in sizes:
        runs = 5 if n <= 1_000_000 else 3
        check_buffer.load(src, db, n)
        zones = load_zones(src, db, n)
        cu = "TABLE(cugeo_intersection(CURSOR(SELECT id, g FROM {}), CURSOR(SELECT id, g FROM " + f"z{n})))"
        every = cu.format(f"b{n}")
        join = f"FROM b{n}_f p, z{n} z WHERE ST_Intersects(p.g, z.g)"
        k1, a1 = pairs(db.arrow(f"SELECT p.id AS id, z.id AS z, ST_Area(ST_Intersection(p.g, z.g)) AS a {join}"))
        k2, a2 = pairs(db.arrow(f"SELECT id, other_id AS z, ST_Area(geom) AS a FROM {every}"))
        same_pairs = len(k1) == len(k2) and bool((k1 == k2).all())
        print(f"{n:,}: {len(k1):,} pairs from ST_Intersects, {len(k2):,} from cuGeo, {'same' if same_pairs else 'DIFFERENT'}")
        assert same_pairs, f"for example {np.setxor1d(k1, k2)[:5]}"
        worst = float(np.abs(a1 - a2).max())  # square metres: a sliver's relative difference means nothing

        # Shapes. A building in two neighbourhoods is one a boundary cuts, so take those first, then a spread of the rest.
        ids = k1 >> 32
        found, counts = np.unique(ids, return_counts=True)
        cut, whole = found[counts > 1], found[counts == 1]
        odd = np.unique(ids[np.abs(a1 - a2) > 0.01])
        pick = np.unique(np.concatenate([odd, cut[:: len(cut) // MOST + 1], whole[:: len(whole) // MOST + 1]]))
        db.sql("DROP TABLE IF EXISTS pick")
        db.sql("CREATE TABLE pick (id INTEGER)")
        db.load_arrow("pick", pa.table({"id": pa.array(pick, pa.int32())}))
        some = f"b{n} WHERE id IN (SELECT id FROM pick)"
        t = db.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM {some}")
        buildings = dict(zip(t["id"].to_pylist(), geoms(t, "g")))
        c = db.sql(f"SELECT id, other_id, geom FROM {cu.format(some)}").row_set.columns
        i, z = np.array(c[0].data.int_col), np.array(c[1].data.int_col)
        assert len(buildings) == len(pick) and len(i) == int(np.isin(ids, pick).sum()), "some pairs are missing"
        ours = shapely.from_wkt([None if null else w for w, null in zip(c[2].data.str_col, c[2].nulls)])
        want = shapely.intersection([buildings[k] for k in i], [zones[k] for k in z])
        off = np.where(shapely.is_missing(ours), shapely.area(want), shapely.area(shapely.symmetric_difference(ours, want)))
        size = shapely.area([buildings[k] for k in i])
        outline = float((off / size).max())
        # Coordinates of about 4.5 million metres are stored to 0.93 nanometres, so a crossing point can only be that exact.
        # The mismatched area over the building's perimeter is how far, on average, the outline would have to have moved.
        moved = off / shapely.length([buildings[k] for k in i])
        shift = float(moved.max())
        j = int((off / size).argmax())
        print(f"   largest relative mismatch: building {i[j]}, neighbourhood {z[j]}: {off[j]:.2e} m2 of {size[j]:.2f} m2, "
              f"outline moved {moved[j] * 1e9:.2f} nanometres")
        # Where the two databases disagree by more than rounding, GEOS says which is right.
        where = np.searchsorted(k1, i.astype(np.int64) << 32 | z)
        differs = np.abs(a1[where] - a2[where]) > 0.01
        for j in np.flatnonzero(differs)[:10]:
            print(f"   building {i[j]}, neighbourhood {z[j]}: ST_Intersection {a1[where[j]]:.4f}, "
                  f"cugeo_intersection {a2[where[j]]:.4f}, GEOS {shapely.area(want[j]):.4f}")
        valid = bool(shapely.is_valid(ours[~shapely.is_missing(ours)]).all())
        # The areas are from the full run and the shapes from a second, smaller one: both have to be right. Every pair whose
        # areas differ is in the sample, so this covers the whole result.
        wrong = np.abs(a2[where] - shapely.area(want)) > 0.01
        if wrong.any():
            print(f"   {int(wrong.sum()):,} areas from cugeo_intersection are WRONG")
        ok = shift < 1e-8 and valid and not wrong.any()
        failed |= not ok
        print(f"   worst area difference {worst:.2e} m2; outlines of {len(i):,} pairs against GEOS ({len(cut):,} buildings are "
              f"cut, {min(len(cut), len(cut[:: len(cut) // MOST + 1])):,} of them checked): worst {outline:.2e}, moved at most {shift * 1e9:.2f} nm; "
              f"{int(shapely.is_missing(ours).sum())} only touch; {'MATCH' if ok else 'MISMATCH'}", flush=True)

        st = timed(db, f"SELECT SUM(ST_Area(ST_Intersection(p.g, z.g))) {join}", runs)
        ct = timed(db, f"SELECT SUM(ST_Area(geom)) FROM {every}", runs)
        print(f"   ST_Intersection    {st[0]:.3f} s ({st[1]:.3f}-{st[2]:.3f})  sum {st[3]:.4f}")
        print(f"   cugeo_intersection {ct[0]:.3f} s ({ct[1]:.3f}-{ct[2]:.3f})  sum {ct[3]:.4f}   {st[0] / ct[0]:.1f}x", flush=True)
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, f"check_clip_{n}.json"), "w") as f:
            json.dump(dict(st_intersection=st, cugeo_intersection=ct, pairs=len(k1), buildings_cut=len(cut),
                           shapes_checked=len(i), worst_area_m2=worst, worst_outline=outline, outline_moved_m=shift,
                           pairs_that_differ=int(differs.sum()), match=ok), f, indent=1)
    src.close()
    db.close()
    sys.exit(failed)


if __name__ == "__main__":
    main()
