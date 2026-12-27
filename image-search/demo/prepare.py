"""Load everything the demo page needs into HeavyDB (port 6294, database imagery). The server must be running.

Usage: prepare.py STORE_DIR K [--buildings heavyai.b9634452]
  K = common directions removed from the fingerprints after subtracting the mean (0 = mean only, -1 = leave as is)
Tables made (each replaced if it exists):
  demo_tiles       tile_id, chip_row, chip_col, lon, lat, footprint (UTM metres), fingerprint FLOAT[1024], length 1
  demo_tile_cells  tile_id, cell       the 640 m grid cells a tile covers
  demo_buildings   id, g, cell, area   Overture buildings in and just around the scene, with the cell of their centroid
Buildings are only read from heavyai. A cell is 1000 * row + column, counted from 10 cells outside the scene's corner.
"""
import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pyarrow as pa

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from score import change                                 # noqa: E402
from tiles import DIM, PIXEL, boxes, connect, read_store, scene_grid, to_columns  # noqa: E402

CELL, EDGE = 64, 10                                      # pixels per cell; cells kept outside the scene

ap = argparse.ArgumentParser()
ap.add_argument("store")
ap.add_argument("k", type=int)
ap.add_argument("--buildings", default="heavyai.b9634452")
ap.add_argument("--keep-buildings", action="store_true")
a = ap.parse_args()

t, v = read_store(a.store)
v = change(v, None if a.k < 0 else a.k).astype(np.float32)
_, ulx, uly = scene_grid(t["source_id"][0].as_py())
row, col, size = (t[c].to_numpy().astype(np.int64) for c in ("chip_row", "chip_col", "chip_size"))
if (row % CELL).any() or (col % CELL).any() or (size % CELL).any():
    raise SystemExit("tiles must line up with the 640 m cells")
n = len(t)
x0, y0, x1, y1 = boxes(row, col, size, ulx, uly)
tiles = pa.table({
    "tile_id": pa.array(np.arange(n, dtype=np.int32)),
    "chip_row": pa.array(row.astype(np.int32)), "chip_col": pa.array(col.astype(np.int32)),
    "lon": t["center_lon"].cast(pa.float64()), "lat": t["center_lat"].cast(pa.float64()),
    "footprint": pa.array([f"POLYGON(({p} {q},{r} {q},{r} {u},{p} {u},{p} {q}))" for p, q, r, u in zip(x0, y0, x1, y1)]),
    "fingerprint": pa.ListArray.from_arrays(np.arange(0, (n + 1) * DIM, DIM, dtype=np.int32), pa.array(v.ravel()))})
w = int(size[0]) // CELL
base = (row // CELL + EDGE) * 1000 + col // CELL + EDGE
cells = pa.table({"tile_id": pa.array(np.repeat(np.arange(n, dtype=np.int32), w * w)),
                  "cell": pa.array((base[:, None] + np.array([1000 * i + j for i in range(w) for j in range(w)])).ravel().astype(np.int32))})

db = connect("heavyai")
if "imagery" not in [d.db_name for d in db.client.get_databases(db.session)]:
    db.sql("CREATE DATABASE imagery")
db.close()
db = connect("imagery")


def fill(name, ddl, data, step):
    s = time.time()
    db.sql(f"DROP TABLE IF EXISTS {name}")
    db.sql(f"CREATE TABLE {name} ({ddl})")
    for i in range(0, len(data), step):
        db.client.load_table_binary_columnar(db.session, name, to_columns(data.slice(i, step).combine_chunks()), data.column_names)
    got = db.scalar(f"SELECT COUNT(*) FROM {name}")
    if got != len(data):
        raise SystemExit(f"{name}: {got} of {len(data)} rows")
    print(f"{name}: {got:,} rows, {time.time() - s:.1f} s", flush=True)


fill("demo_tiles", f"tile_id INTEGER, chip_row INTEGER, chip_col INTEGER, lon DOUBLE, lat DOUBLE, footprint GEOMETRY(POLYGON), "
     f"fingerprint FLOAT[{DIM}]", tiles, 1000)
fill("demo_tile_cells", "tile_id INTEGER, cell INTEGER", cells, 100_000)
if not a.keep_buildings:
    s = time.time()
    m, last = CELL * PIXEL, 10980 // CELL + 2 * EDGE
    cx = f"CAST(FLOOR((ST_X(ST_Centroid(g)) - {ulx}) / {m}) AS INTEGER) + {EDGE}"
    cy = f"CAST(FLOOR(({uly} - ST_Y(ST_Centroid(g))) / {m}) AS INTEGER) + {EDGE}"
    db.sql("DROP TABLE IF EXISTS demo_buildings")
    # One flat SELECT: HeavyDB does not pass shapes through a subquery.
    db.sql(f"""CREATE TABLE demo_buildings AS SELECT id, g, 1000 * ({cy}) + {cx} AS cell, ST_Area(g) AS area
      FROM {a.buildings} WHERE {cx} BETWEEN 0 AND {last} AND {cy} BETWEEN 0 AND {last} WITH (fragment_size=200000)""")
    print(f"demo_buildings: {db.scalar('SELECT COUNT(*) FROM demo_buildings'):,} rows, {time.time() - s:.1f} s")
db.close()
