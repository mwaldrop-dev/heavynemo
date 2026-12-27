"""Load GeoNeMo fingerprints into HeavyDB as table `image_tiles`.

Usage: load_tiles.py STORE_DIR DATABASE [--replace | --dry-run FILE.arrow]
The database is created if missing. Only databases named imagery* are ever written to.
The server is the demo copy on port 6294 (HEAVY_PORT changes that). --dry-run contacts no server: it writes the rows to a file.

  tile_id      number of the tile, in store order
  chip_id      GeoNeMo's own id (scene, row, column, size)
  mgrs_tile    Sentinel-2 tile, such as 18TWL
  sensed       time the picture was taken (UTC)
  chip_row/col pixel offset of the tile's top left corner in the scene (10 m pixels)
  lon, lat     centre, WGS84
  footprint    the tile's square in the scene's UTM zone, metres (18TWL: EPSG:32618, as in the parcels_ny* tables)
  fingerprint  1,024 values, length 1
"""
import argparse
import json
import re
import time

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc

from tiles import DIM, boxes, connect, read_store, scene_grid, to_columns, to_lonlat

ap = argparse.ArgumentParser()
ap.add_argument("store")
ap.add_argument("database")
ap.add_argument("--replace", action="store_true", help="drop image_tiles first if it exists")
ap.add_argument("--dry-run", metavar="FILE")
a = ap.parse_args()
if not re.fullmatch(r"imagery\w*", a.database):
    raise SystemExit("the database name must start with imagery")

t0 = time.time()
t, v = read_store(a.store)
norm = np.linalg.norm(v.astype(np.float64), axis=1)
if (norm < 1e-6).any():
    raise SystemExit(f"{int((norm < 1e-6).sum())} fingerprints are all zero")
if np.abs(norm - 1).max() > 1e-4:
    print(f"normalizing: lengths were {norm.min():.4f} to {norm.max():.4f}")
    v = (v / norm[:, None]).astype(np.float32)

sources = pc.unique(t["source_id"]).to_pylist()
src = np.array(t["source_id"].to_pylist())
row, col, size = (t[c].to_numpy() for c in ("chip_row", "chip_col", "chip_size"))
lon, lat = t["center_lon"].to_numpy(), t["center_lat"].to_numpy()
wkt, off = np.empty(len(t), object), 0.0
for s in sources:
    k = np.flatnonzero(src == s)
    epsg, ulx, uly = scene_grid(s)
    x0, y0, x1, y1 = boxes(row[k], col[k], size[k], ulx, uly)
    # The box comes from the pixel offset, the centre from GeoNeMo. They must agree.
    cx, cy = to_lonlat(epsg).transform(lon[k], lat[k], direction="INVERSE")
    off = max(off, float(np.hypot(cx - (x0 + x1) / 2, cy - (y0 + y1) / 2).max()))
    wkt[k] = [f"POLYGON(({p} {q},{r} {q},{r} {u},{p} {u},{p} {q}))" for p, q, r, u in zip(x0, y0, x1, y1)]
if off > 10:
    raise SystemExit(f"tile boxes and recorded centres disagree by up to {off:.1f} m")

meta = [json.loads(m) for m in t["metadata_json"].to_pylist()]
sensed = np.array([s[:19] for s in t["sensing_time"].to_pylist()], dtype="datetime64[s]")
out = pa.table({
    "tile_id": pa.array(np.arange(len(t), dtype=np.int32)),
    "chip_id": t["chip_id"].cast(pa.string()),
    "mgrs_tile": pa.array([str(m.get("tile_id") or "") for m in meta]),
    "sensed": pa.array(sensed, pa.timestamp("s")),
    "chip_row": pa.array(row.astype(np.int32)), "chip_col": pa.array(col.astype(np.int32)),
    "lon": pa.array(lon.astype(np.float64)), "lat": pa.array(lat.astype(np.float64)),
    "footprint": pa.array(wkt.tolist(), pa.string()),
    "fingerprint": pa.ListArray.from_arrays(np.arange(0, (len(t) + 1) * DIM, DIM, dtype=np.int32), pa.array(v.ravel())),
})

if a.dry_run:
    with pa.OSFile(a.dry_run, "wb") as f, pa.ipc.new_file(f, out.schema) as w:
        w.write_table(out)
    print(f"{len(out)} tiles written to {a.dry_run}; boxes and centres agree within {off:.2f} m; no server contacted")
    raise SystemExit

admin = connect("heavyai")                               # only to create the database
if a.database not in [d.db_name for d in admin.client.get_databases(admin.session)]:
    admin.sql(f"CREATE DATABASE {a.database}")
admin.close()
db = connect(a.database)
if "image_tiles" in db.client.get_tables(db.session):
    if not a.replace:
        raise SystemExit(f"{a.database}.image_tiles exists; pass --replace to load it again")
    db.sql("DROP TABLE image_tiles")
db.sql(f"""CREATE TABLE image_tiles (tile_id INTEGER, chip_id TEXT ENCODING DICT(32), mgrs_tile TEXT ENCODING DICT(32),
  sensed TIMESTAMP(0), chip_row INTEGER, chip_col INTEGER, lon DOUBLE, lat DOUBLE,
  footprint GEOMETRY(POLYGON), fingerprint FLOAT[{DIM}])""")
t1 = time.time()
for s in range(0, len(out), 500):
    db.client.load_table_binary_columnar(db.session, "image_tiles", to_columns(out.slice(s, 500).combine_chunks()), out.column_names)
n = db.scalar("SELECT COUNT(*) FROM image_tiles")
if n != len(out):
    raise SystemExit(f"loaded {n} of {len(out)} tiles")
print(f"{n} tiles in {a.database}.image_tiles; boxes and centres agree within {off:.2f} m; "
      f"load {time.time() - t1:.1f} s, total {time.time() - t0:.1f} s")
db.close()
