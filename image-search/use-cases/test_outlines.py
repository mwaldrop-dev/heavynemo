"""The held-out test once more for the four chosen kinds, scored against outlines instead of points. Added after the first test; it replaces nothing.

Usage: test_outlines.py STORE_DIR BIG.npy OUT.json [bridges]   (bridges: also check the unused bridge positions)
Same splits, examples and squares taken out as in test_kinds.py. Here a square is right when outlines of the kind cover at least 1% of it.
Also taken out: squares touched by an outline that holds an example's point, because a big example can reach past its own square.
"""
import json
import sys
from pathlib import Path

import numpy as np
import shapely

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import outlines as O                                     # noqa: E402
import test_kinds as T                                   # noqa: E402
from tiles import PIXEL, read_store, scene_grid          # noqa: E402

WAY = {"quarry": "averaged", "industrial": "largest", "farmland": "largest", "golf_course": "averaged"}

if __name__ == "__main__":
    row, col, size, w, kinds = T.load(*sys.argv[1:3])
    epsg, ulx, uly = scene_grid(read_store(sys.argv[1])[0]["source_id"][0].as_py())
    squares = shapely.box(ulx + PIXEL * col, uly - PIXEL * (row + size), ulx + PIXEL * (col + size), uly - PIXEL * row)
    sub, cls, _, g = O.land_use(epsg)
    out = {}
    for kind, way in WAY.items():
        shapes = g[O.of_kind(kind, sub, cls)]
        share, _ = O.coverage(squares, shapes)
        right, tree = share >= O.LEAST, shapely.STRtree(shapes)
        P = np.array([s[:3] for s in kinds[kind]])
        home = np.array([T.under(row, col, size, *p[:2]) for p in P])
        P, home = P[home >= 0], home[home >= 0]
        pts = shapely.points(ulx + PIXEL * P[:, 0], uly - PIXEL * P[:, 1])
        got = []
        for train, _, r in T.splits(kind, P, home):
            ex = train[:T.EXAMPLES] if way == "averaged" else train[np.argsort(-P[train, 2], kind="stable")][:T.EXAMPLES]
            free = T.outside(home[ex], row, col, size)
            for i in train:                              # as in the first test: no square that holds a practice site's point
                free &= ~((P[i, 0] >= col) & (P[i, 0] < col + size) & (P[i, 1] >= row) & (P[i, 1] < row + size))
            seen = np.unique(tree.query(pts[ex], predicate="intersects")[1])
            if len(seen):
                free[np.unique(shapely.STRtree(squares).query(shapes[seen], predicate="intersects")[1])] = False
            s = T.ranked(np.argsort(-(w @ w[home[ex]].mean(0)), kind="stable"), free, row, col, size, 25)
            got.append((right[s].mean(), np.mean([right[T.ranked(r.permutation(len(row)), free, row, col, size, 25)].mean() for _ in range(T.DRAWS)])))
        a = np.array(got)
        out[kind] = {"outlines": len(shapes), "hits": [float(a[:, 0].mean()), float(a[:, 0].min()), float(a[:, 0].max())], "random": float(a[:, 1].mean()), "all_squares": float(right.mean())}
        print(kind, f"{len(shapes)} outlines; right in 25: {a[:, 0].mean():.0%} ({a[:, 0].min():.0%}-{a[:, 0].max():.0%}); random {a[:, 1].mean():.1%}; all squares {right.mean():.1%}", flush=True)
    Path(sys.argv[3]).write_text(json.dumps(out, indent=1))
    if sys.argv[4:] != ["bridges"]:
        raise SystemExit
    # How trustworthy are the bridge positions? An OpenStreetMap bridge should be near each one.
    import pyarrow.parquet as pq
    import pyproj
    t = pq.read_table(HERE / "overture" / "infrastructure.parquet", columns=["subtype", "geometry"], filters=[("subtype", "=", "bridge")])
    tr = pyproj.Transformer.from_crs(4326, epsg, always_xy=True)
    b = shapely.transform(shapely.from_wkb(t["geometry"].to_numpy(zero_copy_only=False)), lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1])))
    keep, dropped, total = O.bridges(epsg)
    near = lambda p: len(np.unique(shapely.STRtree(b).query(p, predicate="dwithin", distance=60)[0])) / len(p)   # noqa: E731
    p = shapely.points([(k["x"], k["y"]) for k in keep])
    kept = {(k["state"], k["number"]) for k in keep}
    rest = [r for r in json.loads((HERE / "bridges" / "bridges.json").read_text()) if (r["STATE_CODE_001"], r["STRUCTURE_NUMBER_008"].strip()) not in kept]
    print(f"bridges: {len(keep)} kept, {dropped} of {total} left out; no readable date {sum(k['inspected'] == 0 for k in keep)}")
    print(f"an OpenStreetMap bridge within 60 m: kept {near(p):.0%}, left out {near(shapely.points(np.column_stack(tr.transform([r['LONGDD'] for r in rest], [r['LATDD'] for r in rest])))):.0%}, "
          f"kept ones moved 500 m east {near(shapely.points(shapely.get_coordinates(p) + [500, 0])):.0%}")
