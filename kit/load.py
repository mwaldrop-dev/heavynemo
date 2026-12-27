"""Load the New York buildings and neighborhoods for the demo and the benchmark.   load.py DIR ROWS|all [...]

  b<N>    the N buildings nearest to lower Manhattan
  b<N>_f  the same, split into more fragments than there are CPU threads, so that plain HeavyDB can use every core
  z<N>    the neighborhoods that touch that area
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import shapely

from heavy_cugeo import HeavyDB, binary_to_hex
from load_overture import CENTRE, HOODS, TF, project

d, sizes = sys.argv[1], sys.argv[2:]
db = HeavyDB(port=6294)
have = set(db.client.get_tables(db.session))
if all(s != "all" and f"loaded{s}" in have for s in sizes):
    sys.exit(print("already loaded"))

t0 = time.time()
f = pq.ParquetFile(os.path.join(d, "buildings.parquet"))
blobs = [f.read_row_group(i, columns=["geometry"])["geometry"].to_numpy() for i in range(f.num_row_groups)]
with ThreadPoolExecutor(min(os.cpu_count(), 32)) as ex:
    B = np.concatenate([r[0] for r in ex.map(project, blobs)])
del blobs
div = pq.read_table(os.path.join(d, "divisions.parquet"))
A, src, _ = project(div["geometry"].to_numpy())
hood = (np.array(div["class"].to_pylist())[src] == "land") & np.isin(np.array(div["subtype"].to_pylist())[src], HOODS)
c = shapely.points(*TF.transform(*CENTRE))
dist = shapely.distance(shapely.centroid(B), c)
order = np.argsort(dist, kind="stable")
print(f"{len(B):,} buildings read in {time.time() - t0:.0f} s", flush=True)


def table(name, g):
    db.sql(f"DROP TABLE IF EXISTS {name}")
    db.sql(f"CREATE TABLE {name} (id INTEGER, g GEOMETRY(POLYGON) ENCODING NONE)")
    for s in range(0, len(g), 200_000):
        w = pa.array(shapely.to_wkb(g[s:s + 200_000], byte_order=1), pa.large_binary())
        db.load_arrow(name, pa.table({"id": pa.array(np.arange(s, s + len(w), dtype=np.int32)), "g": binary_to_hex(w)}))
    assert db.scalar(f"SELECT COUNT(*) FROM {name}") == len(g), name


for size in sizes:
    # `all` is as many polygons as the file has buildings, as in our earlier timings. Buildings with several parts make a few
    # more polygons (1,024 in New York); the farthest are left out so that times and answers can be compared.
    n = f.metadata.num_rows if size == "all" else int(size)
    if f"loaded{n}" in have:
        print(f"{n:,}: already loaded")
        continue
    t0 = time.time()
    pick = order[:n]
    table(f"b{n}", B[pick])
    db.sql(f"DROP TABLE IF EXISTS b{n}_f")
    db.sql(f"CREATE TABLE b{n}_f AS SELECT * FROM b{n} WITH (fragment_size={max(n // max(50, 2 * os.cpu_count()), 10)})")
    table(f"z{n}", A[shapely.dwithin(A, c, dist[pick[-1]]) & hood])
    db.sql(f"CREATE TABLE loaded{n} (x INTEGER)")  # marks a size as complete
    print(f"{n:,}: loaded in {time.time() - t0:.0f} s", flush=True)
