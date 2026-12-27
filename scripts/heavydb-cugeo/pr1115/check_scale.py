"""Check our additions to pull request 1115 against GEOS: ids, shapes and pairs.  check_scale.py ROWS [REPEATS]

Needs the server on port 6294. Up to 100,000 rows every shape is compared. Above that a spread of 20,000 buildings is.
Repeats rerun the clip and compare its sorted answer with the first run's.
"""
import os
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "cugeo"))
from heavy_cugeo import HeavyDB, hex_to_binary  # noqa: E402

n, repeats = int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 0
db = HeavyDB(port=6294)
db.set_device(not os.environ.get("CPU"))
some = "" if n <= 100_000 else f" WHERE MOD(id, {n // 20_000}) = 0"
bad = False


def layer(table, where=""):
    t = db.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM {table}{where}")
    return dict(zip(t["id"].to_pylist(), shapely.from_wkb(hex_to_binary(t["g"]).to_numpy(zero_copy_only=False))))


def shapes(column):
    return shapely.from_wkt([None if null else w for w, null in zip(column.data.str_col, column.nulls)])


def report(what, ok):
    global bad
    bad |= not ok
    print(f"{n:,} {'OK      ' if ok else 'MISMATCH'} {what}", flush=True)


buildings, zones = layer(f"b{n}", some), layer(f"z{n}")

# Every building is buffered; only the ones picked come back as shapes.
c = db.sql(f"SELECT id, geom FROM TABLE(tf_cugeo_st_buffer_by_id(CURSOR(SELECT id, g FROM b{n}), 10.0, 8)){some}").row_set.columns
ids, got = np.array(c[0].data.int_col), shapes(c[1])
want = shapely.buffer([buildings[i] for i in ids], 10.0, quad_segs=8)
off = float((shapely.area(shapely.symmetric_difference(got, want)) / shapely.area(want)).max())
report(f"buffer: {len(ids):,} shapes, each id once: {sorted(ids) == sorted(buildings)}, worst mismatch with GEOS {off:.1e} of the area",
       off < 1e-8 and sorted(ids) == sorted(buildings))

join = f"TABLE(tf_cugeo_st_intersection_join(CURSOR(SELECT id, g FROM b{n}), CURSOR(SELECT id, g FROM z{n})))"
where = some.replace("id", "left_id")
c = db.sql(f"SELECT left_id, right_id, geom FROM {join}{where}").row_set.columns
left, right, got = np.array(c[0].data.int_col), np.array(c[1].data.int_col), shapes(c[2])
zone_ids, building_ids = np.array(list(zones)), np.array(list(buildings))
tree = shapely.STRtree(list(zones.values()))
q, z = tree.query(np.array(list(buildings.values())), predicate="intersects")
pairs = {(int(a), int(b)) for a, b in zip(building_ids[q], zone_ids[z])}
found = {(int(a), int(b)) for a, b in zip(left, right)}
report(f"clip pairs: {len(left):,} from cuGeo, {len(pairs):,} from GEOS", found == pairs and len(found) == len(left))
want = shapely.intersection([buildings[i] for i in left], [zones[i] for i in right])
empty = shapely.is_missing(got) | shapely.is_empty(got)
off = np.where(empty, shapely.area(want), shapely.area(shapely.symmetric_difference(got, want)))
moved = float((off / shapely.length([buildings[i] for i in left])).max())
report(f"clip shapes: outlines moved at most {moved * 1e9:.2f} nm; {int(empty.sum())} only touch", moved < 1e-8)

# HeavyDB's ST_Area is negative for a shell that runs clockwise, which is how cuGeo writes them.
low = [db.scalar(f"SELECT MIN(ST_Area(geom)) FROM {tf}") for tf in
       (join, f"TABLE(tf_cugeo_st_buffer_by_id(CURSOR(SELECT id, g FROM b{n}), 10.0, 8))",
        f"TABLE(tf_cugeo_st_buffer(CURSOR(SELECT g FROM b{n}), 10.0, 8))")]
report(f"ST_Area is never negative: smallest {low}", min(low) >= 0)


def answer():
    t = db.arrow(f"SELECT left_id, right_id, ST_Area(geom) AS a FROM {join}")
    key = t["left_id"].to_numpy().astype(np.int64) << 32 | t["right_id"].to_numpy()
    order = np.argsort(key)
    return key[order], t["a"].combine_chunks().fill_null(0.0).to_numpy()[order]


if repeats:
    k0, a0 = answer()
    wrong = 0
    for _ in range(repeats):
        k, a = answer()
        wrong += not (len(k) == len(k0) and (k == k0).all() and (a == a0).all())
    report(f"clip repeated {repeats} times over all {len(k0):,} pairs, {wrong} runs differ", wrong == 0)
sys.exit(bad)
