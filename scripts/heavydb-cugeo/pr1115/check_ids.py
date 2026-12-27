"""Does the PR's row_id say which building a buffered shape came from, and are the shapes right?  check_ids.py ROWS [PORT]"""
import os
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "cugeo"))
from heavy_cugeo import HeavyDB, hex_to_binary  # noqa: E402

n, port = int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 6294
db = HeavyDB(port=port)
if os.environ.get("CPU"):  # the unmodified PR aborts HeavyDB when shapes are returned in GPU mode
    db.set_device(False)
t = db.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM b{n}")
ids = t["id"].to_numpy()
g = shapely.from_wkb(hex_to_binary(t["g"]).to_numpy(zero_copy_only=False))
want = shapely.buffer(g[np.argsort(ids)], 10.0, quad_segs=8)  # in id order
print(f"table rows come back in id order: {bool((np.diff(ids) > 0).all())}; ids {ids.min()} to {ids.max()}")
previous = None
for run in range(2):
    c = db.sql(f"SELECT row_id, geom FROM TABLE(tf_cugeo_st_buffer(CURSOR(SELECT g FROM b{n}), 10.0, 8))").row_set.columns
    row = np.array(c[0].data.int_col)
    got = np.array(shapely.from_wkt(c[1].data.str_col))[np.argsort(row)]
    a, b = shapely.area(got), shapely.area(want)
    print(f"run {run + 1}: {len(got):,} shapes; sorted areas agree to {np.max(np.abs(np.sort(a) - np.sort(b)) / np.sort(b)):.1e}; "
          f"row_id points at the right building for {np.mean(np.abs(a - b) / b < 1e-9) * 100:.1f}%"
          + ("" if previous is None else f"; same order as run 1: {bool(np.allclose(a, previous))}"), flush=True)
    previous = a
