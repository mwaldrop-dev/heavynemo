"""Check every number "How it works" shows, against NumPy, GEOS, separate SQL and HeavyDB's log. The page must be running.

Usage: check_how.py STORE_DIR K [PORT] [TILE ...]   (K as in prepare.py; default the example spots and one free click)
"""
import io
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import shapely
from PIL import Image

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from engine import LOG, my_turn                          # noqa: E402
from queries import inside_sql, near_cells, nearby_exact, reach_for  # noqa: E402
from score import change                                 # noqa: E402
from tiles import connect, read_store, rows, scene_grid  # noqa: E402

PORT = sys.argv[3] if len(sys.argv) > 3 else "8770"
t, v = read_store(sys.argv[1])
w = change(v, int(sys.argv[2])).astype(np.float32)
_, ulx, uly = scene_grid(t["source_id"][0].as_py())
row, col, size = t["chip_row"].to_numpy(), t["chip_col"].to_numpy(), int(t["chip_size"][0].as_py())
db = connect("imagery")
bad = 0


def get(path, raw=False):
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}") as r:
        b = r.read()
    return b if raw else json.loads(b)


def ok(name, test, note=""):
    global bad
    bad += not test
    print(f"  {'ok ' if test else 'BAD'} {name} {note}", flush=True)


def sql(q):
    with my_turn(db):
        return rows(db.sql(q))


print("preparation")
a = get("/about")
ok("squares", a["tiles"] == len(v) == sql("SELECT COUNT(*) FROM demo_tiles")[0][0], a["tiles"])
ok("buildings", a["buildings"] == sql("SELECT COUNT(*) FROM demo_buildings")[0][0], a["buildings"])
ok("positions for a square", a["positions"] == len(range(0, 10980 - size + 1, 64)) ** 2, a["positions"])
h = connect("heavyai")
ok("buildings in the region", a["region_buildings"] == h.scalar("SELECT COUNT(*) FROM b9634452"), a["region_buildings"])
h.close()

spots = [f"tile={x}" for x in sys.argv[4:]] or [f"tile={e['tile']}" for e in get("/start")["examples"]] + ["x=6000&y=5000"]
for spot in spots:
    d = get("/search?" + spot)
    k, q = d["click"], d["chosen"]["tile"]
    print(spot, "square", q)
    kept = [m["tile"] for m in d["matches"]]
    if "x=" in spot:
        x, y = (int(s) for s in re.findall(r"\d+", spot))
        far = np.hypot(col + size / 2 - x, row + size / 2 - y)
        ok("closest square to the click", far[q] == far.min())
    f = np.array(get(f"/why/fingerprint?click={k}")["values"])
    ok("fingerprint", len(f) == 1024 and np.abs(f - w[q]).max() < 6e-6)
    s = get(f"/why/scores?click={k}")
    g = np.array([np.nan if u is None else u for u in s["grid"]]).reshape(s["side"], s["side"])
    exact = w @ w[q]
    ok("score of every square", np.isfinite(g).sum() == len(v) == s["rows"] and np.abs(g[row // 64, col // 64] - exact).max() < 6e-5)
    # The kept list, worked out another way: a mask of what is still free, over NumPy's own order.
    order, free, mine, walked = np.argsort(-exact, kind="stable"), np.ones(len(v), bool), [], 0
    free[(abs(row - row[q]) < size) & (abs(col - col[q]) < size)] = False
    for walked, i in enumerate(order, 1):
        if free[i]:
            mine.append(int(i))
            free[(abs(row - row[i]) < size) & (abs(col - col[i]) < size)] = False
            if len(mine) == 50:
                break
    kinds = [m["is"] for m in s["walked"]]
    ok("kept, dropped, places read", set(mine) == set(kept) and walked == d["how"]["walked"] == len(kinds) and kinds.count("kept") == 50 and kinds.count("own") == 1,
       f"{kinds.count('kept')} kept, {kinds.count('dropped')} dropped, {walked} read")
    ok("scores of the matches", all(abs(m["similarity"] - exact[m["tile"]]) < 6e-5 for m in d["matches"]))
    c, n, m2 = sql(inside_sql(kept))[:3]
    by = dict(zip(c, n))
    ok("buildings inside, asked again on the CPU", sum(n) == d["inside"]["buildings"] and all(by.get(m["tile"], 0) == m["buildings"] for m in d["matches"]) and
       abs(sum(m2) - d["inside"]["footprint_m2"]) < 1, d["inside"]["buildings"])
    z = get(f"/why/zones?click={k}")
    shapes = [shapely.Polygon(r[0], r[1:]) for r in z["shapes"]]
    want = {i: shapely.box(col[i], row[i], col[i] + size, row[i] + size).buffer(50, quad_segs=8) for i in kept}
    used = set()
    for p in shapes:
        i = min(want, key=lambda j: want[j].centroid.distance(p.centroid))
        used.add(i)
        if want[i].hausdorff_distance(p) > 0.2:          # pixels of 10 m; the page rounds to 0.1
            used.add("off")
    ok("areas against GEOS", used == set(kept) and z["corners"] == sum(len(r) for x in z["shapes"] for r in x), f"{len(shapes)} areas, {z['corners']} points")
    b = get(f"/why/buildings?click={k}")
    cells = near_cells(kept, row, col, size, reach_for(500))
    where = f"cell IN ({','.join(map(str, cells))})"
    with my_turn(db):
        text = db.sql(f"SELECT id, g FROM demo_buildings WHERE {where}").row_set.columns[1].data.str_col
    geoms = shapely.from_wkt(np.array(text, dtype=object))     # a plain list would take 25 GB: every text as long as the longest
    hit = nearby_exact(kept, row, col, size, ulx, uly, geoms)
    zones = shapely.buffer(shapely.box(ulx + 10. * col[kept], uly - 10. * (row[kept] + size), ulx + 10. * (col[kept] + size), uly - 10. * row[kept]), 500, quad_segs=8)
    pairs = len(shapely.STRtree(geoms).query(zones, predicate="intersects")[0])
    ok("buildings read, SQL count", b["read"] == len(text), b["read"])
    ok("different buildings, GEOS", b["found"] == d["nearby"]["buildings"] == len(hit), b["found"])
    if b["cugeo"]:
        ok("area and building pairs, GEOS", b["cugeo"]["join"]["rows"] == pairs, f"{b['cugeo']['join']['rows']} and {pairs}")
        ok("cuGeo's time fits in the query's", b["cugeo"]["buffer"]["gpu_ms"] + b["cugeo"]["join"]["gpu_ms"] < d["steps"][2]["ms"],
           f"{b['cugeo']} of {d['steps'][2]['ms']} ms")
    else:
        ok("cuGeo's log lines found", False)
    parts = d["ms_find"] + d["how"]["ms_pick"] + d["how"]["ms_sum"] + sum(x["ms"] for x in d["steps"])
    ok("parts fit in the total time", parts <= d["how"]["ms_all"] + d["ms_find"] + 0.5, f"{parts:.0f} of {d['how']['ms_all']:.0f} ms")
    im = np.array(Image.open(io.BytesIO(get(f"/why/buildings.png?click={k}", True))))
    cx, cy = shapely.get_x(shapely.centroid(geoms)), shapely.get_y(shapely.centroid(geoms))
    want = np.zeros((2745, 2745), np.uint8)
    px, py = np.floor((cx - ulx) / 40).astype(int), np.floor((uly - cy) / 40).astype(int)
    on = (px >= 0) & (px < 2745) & (py >= 0) & (py < 2745)
    found = np.zeros(len(geoms), bool)
    found[hit] = True
    want[py[on], px[on]] = 1
    want[py[on & found], px[on & found]] = 2
    # HeavyDB and GEOS place the centre of about 1 building in 3,000 more than 1 m apart, so a few fall in the next dot.
    ok("dots on the map", (im != want).sum() <= 60, f"{(im == 2).sum()} found and {(im == 1).sum()} other dots, {(im != want).sum()} differ")

print("refusals")
for path in ("/why/scores?click=999999", "/why/scores?click=1;DROP", "/why/scores", "/why/scores?click=-1", "/why/zones?click=1%20OR%201", "/why/../engine.py", "/engine.py", "/why/x?click=1"):
    try:
        get(path)
        ok(path, False)
    except urllib.error.HTTPError as e:
        ok(path, e.code in (400, 404), f"{e.code} {json.loads(e.read())['error']}")
print("ALL OK" if not bad else f"{bad} BAD")
raise SystemExit(bool(bad))
