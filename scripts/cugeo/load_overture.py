"""Load Overture buildings and areas (from get_overture.py) into HeavyDB's `cugeo_bench` as benchmark layers.

  parcels_ny<N>  the N buildings nearest to lower Manhattan, one row per polygon
  zones_ny<N>    neighbourhoods (Overture macrohood, neighborhood, microhood) touching that circle, one row per polygon
  areas_ny<N>    every land area (region, county, locality and the neighbourhoods) touching it; large detailed outlines
  pts_ny<N>      one point inside each building
Each polygon table also gets the split copy <table>_f, as in make_data.py. N may be `all`.

Longitude and latitude are projected to UTM zone 18N (EPSG:32618), so areas and distances are in metres. In a region this
wide the projection's scale is off by at most about 0.1%; both engines read the same coordinates, so timings are fair.
Usage: load_overture.py DIR N [N ...]
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pyproj
import shapely

from heavy_cugeo import HeavyDB, binary_to_hex

HOODS = ("macrohood", "neighborhood", "microhood")
CENTRE = (-74.006, 40.7128)
TF = pyproj.Transformer.from_crs(4326, 32618, always_xy=True)


def project(wkb):
    g = shapely.transform(shapely.from_wkb(wkb), lambda c: np.column_stack(TF.transform(c[:, 0], c[:, 1])))
    bad = ~shapely.is_valid(g)
    if bad.any():
        g[bad] = shapely.make_valid(g[bad])
    parts, src = shapely.get_parts(g, return_index=True)
    parts, k = shapely.get_parts(parts, return_index=True)      # collections from make_valid may hold multipolygons
    src = src[k]
    ok = (shapely.get_type_id(parts) == 3) & ~shapely.is_empty(parts) & (shapely.area(parts) > 0)
    return parts[ok], src[ok], int(bad.sum())


def main():
    d, sizes = sys.argv[1], sys.argv[2:]
    t0 = time.time()
    f = pq.ParquetFile(os.path.join(d, "buildings.parquet"))
    blobs = [f.read_row_group(i, columns=["geometry"])["geometry"].to_numpy() for i in range(f.num_row_groups)]
    with ThreadPoolExecutor(12) as ex:
        res = list(ex.map(project, blobs))
    del blobs
    B = np.concatenate([r[0] for r in res])
    print(f"{f.metadata.num_rows:,} buildings -> {len(B):,} polygons, {sum(r[2] for r in res)} repaired, "
          f"{time.time() - t0:.0f} s", flush=True)
    div = pq.read_table(os.path.join(d, "divisions.parquet"))
    A, src, fixed = project(div["geometry"].to_numpy())
    sub = np.array(div["subtype"].to_pylist())[src]
    land = np.array(div["class"].to_pylist())[src] == "land"
    print(f"{div.num_rows:,} areas -> {len(A):,} polygons, {fixed} repaired", flush=True)
    c = shapely.points(*TF.transform(*CENTRE))
    dist = shapely.distance(shapely.centroid(B), c)
    order = np.argsort(dist, kind="stable")

    db = HeavyDB(db="cugeo_bench")

    def table(name, g, split=True):
        kind = "POLYGON" if split else "POINT"
        db.sql(f"DROP TABLE IF EXISTS {name}")
        db.sql(f"CREATE TABLE {name} (id INTEGER, g GEOMETRY({kind}))")
        for s in range(0, len(g), 200_000):
            w = pa.array(shapely.to_wkb(g[s:s + 200_000], byte_order=1), pa.large_binary())
            db.load_arrow(name, pa.table({"id": pa.array(np.arange(s, s + len(w), dtype=np.int32)),
                                          "g": binary_to_hex(w)}))
        if split:
            db.sql(f"DROP TABLE IF EXISTS {name}_f")
            db.sql(f"CREATE TABLE {name}_f AS SELECT * FROM {name} WITH (fragment_size={max(len(g) // 50, 10)})")
        rows = db.scalar(f"SELECT COUNT(*) FROM {name}")
        assert rows == len(g), (name, rows, len(g))
        print(f"  {name}: {rows:,} rows, {int(shapely.get_num_coordinates(g).sum()):,} coordinates", flush=True)

    for size in sizes:
        t0 = time.time()
        n = len(B) if size == "all" else int(size)
        pick = order[:n]
        near = shapely.dwithin(A, c, dist[pick[-1]])
        table(f"parcels_ny{size}", B[pick])
        table(f"zones_ny{size}", A[near & land & np.isin(sub, HOODS)])
        table(f"areas_ny{size}", A[near & land])
        table(f"pts_ny{size}", shapely.point_on_surface(B[pick]), split=False)
        print(f"ny{size}: radius {dist[pick[-1]] / 1000:.1f} km, loaded in {time.time() - t0:.0f} s", flush=True)
    db.close()


if __name__ == "__main__":
    main()
