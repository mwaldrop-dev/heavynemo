"""Check every number of the use cases against NumPy, GEOS, separate SQL and the site list itself. The page must be running.

Usage: check_cases.py STORE_DIR K [PORT]
"""
import csv
import io
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import shapely

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from engine import my_turn                               # noqa: E402
from queries import inside_sql, near_cells               # noqa: E402
from score import change                                 # noqa: E402
from tiles import connect, read_store, rows, scene_grid, to_lonlat  # noqa: E402

sys.path.insert(0, str(HERE.parent / "use-cases"))
import outlines as O                                     # noqa: E402

PORT = sys.argv[3] if len(sys.argv) > 3 else "8770"
KIND = {"quarry": "quarry", "industrial": "industrial", "farmland": "farmland", "golf": "golf_course"}
t, v = read_store(sys.argv[1])
w = change(v, int(sys.argv[2]))
epsg, ulx, uly = scene_grid(t["source_id"][0].as_py())
row, col, size = t["chip_row"].to_numpy(), t["chip_col"].to_numpy(), int(t["chip_size"][0].as_py())
squares = shapely.box(ulx + 10. * col, uly - 10. * (row + size), ulx + 10. * (col + size), uly - 10. * row)
sites = json.loads((HERE.parent / "use-cases" / "known_sites.json").read_text(encoding="utf-8"))
sub, cls, _, land = O.land_use(epsg)
shapes = {k: land[O.of_kind(v, sub, cls)] for k, v in KIND.items()}
db, bad = connect("imagery"), 0


def get(path, raw=False):
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}") as r:
        b = r.read()
    return b if raw else json.loads(b)


def ok(name, test, note=""):
    global bad
    bad += not test
    print(f"  {'ok ' if test else 'BAD'} {name} {note}", flush=True)


for n, c in enumerate(get("/start")["cases"]):
    print(c["name"])
    d = get(f"/case?case={n}")
    ex, kept = c["examples"], [m["tile"] for m in d["matches"]]
    P = [s for s in sites if s["kind"] == KIND[c["key"]]]
    x, y = to_lonlat(epsg).transform([s["lon"] for s in P], [s["lat"] for s in P], direction="INVERSE")
    pts = shapely.points(x, y)
    ok("every example holds a known site", len(set(ex)) == 10 and all(shapely.intersects(squares[i], pts).any() for i in ex))
    q = np.mean([w[i] for i in ex], 0)
    s = w @ (q / np.linalg.norm(q))
    free, mine = np.ones(len(w), bool), []
    for i in ex:
        free[(abs(row - row[i]) < size) & (abs(col - col[i]) < size)] = False
    for i in np.argsort(-s, kind="stable"):
        if free[i]:
            mine.append(int(i))
            free[(abs(row - row[i]) < size) & (abs(col - col[i]) < size)] = False
            if len(mine) == 25:
                break
    ok("the 25 squares, in order", mine == kept)
    ok("scores", all(abs(m["similarity"] - s[m["tile"]]) < 6e-5 for m in d["matches"]))
    k = d["click"]
    g = get(f"/why/scores?click={k}")
    grid = np.array([np.nan if u is None else u for u in g["grid"]]).reshape(g["side"], g["side"])
    ok("score of every square", np.abs(grid[row // 64, col // 64] - s).max() < 6e-5 and [m["is"] for m in g["walked"]].count("own") <= 10)
    ok("stored fingerprint", np.abs(np.array(get(f"/why/fingerprint?click={k}")["values"]) - q / np.linalg.norm(q)).max() < 6e-6)
    with my_turn(db):
        a, m, f = rows(db.sql(inside_sql(kept)))[:3]
        wide = ",".join(map(str, near_cells(kept, row, col, size, reach=6)))
        r = db.sql(f"SELECT id, g FROM demo_buildings WHERE cell IN ({wide})").row_set.columns
    by = dict(zip(a, m))
    ok("buildings inside, asked again on the CPU", all(by.get(e["tile"], 0) == e["buildings"] for e in d["matches"]) and sum(m) == d["inside"]["buildings"], sum(m))
    geoms = shapely.from_wkt(np.array(r[1].data.str_col, dtype=object))
    z, b = shapely.STRtree(geoms).query(shapely.buffer(squares[kept], 500, quad_segs=8), predicate="intersects")
    per = np.bincount(z, minlength=25)
    ok("within 500 m of each square, GEOS", per.tolist() == [e["near"] for e in d["matches"]], f"{per.min()} to {per.max()}")
    ok("within 500 m of any, GEOS", len(np.unique(b)) == d["nearby"]["buildings"], d["nearby"]["buildings"])
    ok("footprint within 500 m", abs(shapely.area(geoms[np.unique(b)]).sum() - d["nearby"]["footprint_m2"]) < 1e-4 * d["nearby"]["footprint_m2"])
    # The outlines once more, one square at a time and without the program's own helper for shares.
    share = []
    for i in kept:
        near = shapes[c["key"]][shapely.intersects(squares[i], shapes[c["key"]])]
        share.append(shapely.intersection(squares[i], shapely.union_all(near)).area / squares[i].area if len(near) else 0)
    ok("share covered by outlines", np.abs(np.array(share) - [e["covered"] for e in d["matches"]]).max() < 1e-6)
    ok("on the map or not", [2 if v >= .01 else 0 for v in share] == [e["known"] for e in d["matches"]], f"{sum(v >= .01 for v in share)} on, {sum(v < .01 for v in share)} not")
    ok("four HeavyDB queries, none about bridges", len(d["steps"]) == 4 and "bridge" not in json.dumps({**d, "matches": [{**m, "site": ""} for m in d["matches"]]}).lower())   # a site may be named after one
    text = get(f"/case.csv?click={k}", True).decode("utf-8-sig")
    L = list(csv.DictReader(io.StringIO(text)))
    ok("the saved list", [(float(u["latitude"]), float(u["longitude"]), int(u["buildings_inside"]), int(u["buildings_inside_or_within_500_m"])) for u in L]
       == [(e["lat"], e["lon"], e["buildings"], e["near"]) for e in d["matches"]] and not any(x in text.lower() for x in ("violation", "illegal", "unpermitted")) and not any("bridge" in x for x in L[0]))
print("the page")
for path in ("/", "/cases.js", "/cases.css", "/how.js", "/about"):
    ok(f"{path} does not mention bridges", "bridge" not in get(path, True).decode("utf-8").lower())
print("refusals")
for path in ("/case?case=4", "/case?case=-1", "/case?case=0;DROP", "/case", "/case?case=0&case=1", "/case.csv?click=999999", "/case.csv", "/bridges.csv?click=999999", "/use-cases.json", "/prepare_use_cases.py"):
    try:
        get(path, True)
        ok(path, False)
    except urllib.error.HTTPError as e:
        ok(path, e.code in (400, 404), e.code)
print("ALL OK" if not bad else f"{bad} BAD")
raise SystemExit(bool(bad))
