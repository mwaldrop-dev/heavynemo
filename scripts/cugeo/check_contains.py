"""Settle the ST_Contains count: compare HeavyDB (GPU and CPU), cuGeo and GEOS pair by pair. Usage: check_contains.py SUFFIX"""
import sys

import numpy as np
import shapely

import cugeo.geometry as geo
from heavy_cugeo import HeavyDB, fetch_layer

s = sys.argv[1]
db, session = HeavyDB(db="cugeo_bench"), geo.Session()


def wkb(t):
    return shapely.from_wkb(np.array([bytes.fromhex(h) for h in t["g"].to_pylist()], object))


P = db.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM parcels_{s}").sort_by("id")
Q = db.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM pts_{s}").sort_by("id")
poly, pt = wkb(P), wkb(Q)
i, j = shapely.STRtree(poly).query(pt, predicate="within")
pairs = {"GEOS": set(zip(i.tolist(), j.tolist()))}


def rows(t):
    return set(zip(t["q"].to_pylist(), t["p"].to_pylist()))


sql = f"SELECT q.id AS q, p.id AS p FROM pts_{s} q, parcels_{s} p WHERE ST_Contains(p.g, q.g)"
for name, gpu in (("HeavyDB GPU", True), ("HeavyDB CPU", False)):
    db.set_device(gpu)
    print(name, "count query:", db.scalar(sql.replace("q.id AS q, p.id AS p", "COUNT(*)")))
    pairs[name] = rows(db.arrow(sql))
db.set_device(True)
print("HeavyDB with x, y columns:", db.scalar(
    f"SELECT COUNT(*) FROM pts_{s} q, parcels_{s} p WHERE ST_Contains(p.g, ST_Point(q.x, q.y))"))
t = {n: fetch_layer(db, session, f"{n}_{s}", "g") for n in ("parcels", "pts")}
r = session.sql("SELECT q.id AS q, p.id AS p FROM pts q JOIN parcels p "
                "ON ST_Contains(ST_GeomFromWKB(p.g), ST_GeomFromWKB(q.g))", tables=t).to_arrow()
pairs["cuGeo"] = rows(r)
ref = pairs["GEOS"]
for n, v in pairs.items():
    print(f"{n:12} {len(v)} pairs; missing {len(ref - v)}, extra {len(v - ref)} against GEOS")
bad = sorted(ref ^ pairs["HeavyDB GPU"])[:5]
for q, p in bad:
    b = shapely.bounds(poly[p])
    print("point", q, "parcel", p, "GEOS inside:", bool(shapely.contains(poly[p], pt[q])),
          "distance to boundary", round(shapely.distance(shapely.boundary(poly[p]), pt[q]), 4),
          "vertices", shapely.get_num_coordinates(poly[p]), "x range", b[0], b[2], "xy", pt[q].x, pt[q].y)
db.close()
