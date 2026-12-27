"""Overture land_use and infrastructure rows around the scene, from Overture's public storage. Usage: fetch_overture.py land_use|infrastructure OUT_DIR"""
import sys
import time
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.fs as fs
import pyarrow.parquet as pq

RELEASE, BOX = "2026-12-16.0", (-75.05, 40.50, -73.65, 41.60)   # west, south, east, north
kind, out = sys.argv[1], Path(sys.argv[2])
s = time.time()
s3 = fs.S3FileSystem(anonymous=True, region="us-west-2")
d = ds.dataset(f"overturemaps-us-west-2/release/{RELEASE}/theme=base/type={kind}/", filesystem=s3, format="parquet")
w, b, e, n = BOX
f = pc.field
t = d.to_table(columns=["id", "subtype", "class", "names", "sources", "geometry"],
               filter=(f("bbox", "xmin") < e) & (f("bbox", "xmax") > w) & (f("bbox", "ymin") < n) & (f("bbox", "ymax") > b))
pq.write_table(t, out / f"{kind}.parquet", compression="zstd")
print(f"{kind}: {len(t):,} rows, {(out / f'{kind}.parquet').stat().st_size / 1e6:.0f} MB, {time.time() - s:.0f} s")
