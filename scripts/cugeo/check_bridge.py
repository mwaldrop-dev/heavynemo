"""Check both directions of the bridge and compare cuGeo with GEOS (Shapely), independently of HeavyDB.

HeavyDB -> cuGeo -> HeavyDB: buffer the parcels in cuGeo, write the shapes to a new HeavyDB table, and measure them there.
Usage: check_bridge.py SUFFIX
"""
import sys
import time

import numpy as np
import pyarrow as pa
import shapely

import cugeo.geometry as geo
from heavy_cugeo import HeavyDB, Timer, binary_to_hex, fetch_layer

sfx = sys.argv[1]
db = HeavyDB(db="cugeo_bench")
session = geo.Session()
b = geo.build_identity()
print("cuGeo library:", b.library, "| SDK", b.cuda_sdk.version, b.cuda_sdk.provider)

tm = Timer()
parcels = fetch_layer(db, session, f"parcels_{sfx}", "g", timer=tm)
with tm("query"):
    res = session.sql("SELECT p.id AS id, ST_AsBinary(ST_Buffer(ST_GeomFromWKB(p.g), 10.0)) AS g FROM parcels p",
                      tables={"parcels": parcels})
with tm("download"):
    t = res.to_arrow()
with tm("convert_out"):
    out = pa.table({"id": t["id"].cast(pa.int32()), "g": binary_to_hex(t["g"])}).combine_chunks()
db.sql("DROP TABLE IF EXISTS bridge_out")
db.sql("CREATE TABLE bridge_out (id INTEGER, g GEOMETRY(POLYGON))")
with tm("heavydb_load"):
    db.load_arrow("bridge_out", out)
print("steps (s):", {k: round(v, 3) for k, v in tm.steps.items()}, "total", round(tm.total, 3))

# The same work inside HeavyDB, for comparison.
db.sql("DROP TABLE IF EXISTS bridge_heavy")
s = time.perf_counter()
db.sql(f"CREATE TABLE bridge_heavy AS SELECT id, ST_Buffer(g, 10.0) AS g FROM parcels_{sfx}")
print("HeavyDB alone, CREATE TABLE AS:", round(time.perf_counter() - s, 3), "s")

n, a = db.scalar("SELECT COUNT(*) FROM bridge_out"), db.scalar("SELECT SUM(ST_Area(g)) FROM bridge_out")
n0, a0 = db.scalar("SELECT COUNT(*) FROM bridge_heavy"), db.scalar("SELECT SUM(ST_Area(g)) FROM bridge_heavy")
print("rows", n, n0, "| area", a, a0, "| relative difference", abs(a - a0) / a0)

# Row by row against GEOS, from the values cuGeo returned.
src = shapely.from_wkb(np.array([bytes.fromhex(h) for h in
                                 db.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM parcels_{sfx}")
                                 .sort_by("id")["g"].to_pylist()], object))
got = shapely.from_wkb(np.array(t.sort_by("id")["g"].to_pylist(), object))
want = shapely.buffer(src, 10.0, quad_segs=8)
rel = np.abs(shapely.area(got) - shapely.area(want)) / shapely.area(want)
print("against GEOS row by row: worst relative area difference", rel.max(), "| all valid:", bool(shapely.is_valid(got).all()))
ok = n == n0 and abs(a - a0) / a0 < 1e-6 and rel.max() < 1e-4
db.sql("DROP TABLE bridge_out")
db.sql("DROP TABLE bridge_heavy")
db.close()
print("PASS" if ok else "FAIL")
sys.exit(not ok)
