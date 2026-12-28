"""overture.py buildings|segment : Overture 2026-12-16.0 for the coast box, straight from its public bucket."""
import os, sys, time, duckdb
from coast import D as ROOT
what = sys.argv[1]; t = time.time(); D = ROOT + "data/"
theme = {"buildings": "buildings/type=building", "segment": "transportation/type=segment"}[what]
cols = {"buildings": "id, bbox, ST_AsWKB(geometry) AS wkb", "segment": "id, subtype, class, names.\"primary\" AS name, bbox, ST_AsWKB(geometry) AS wkb"}[what]
c = duckdb.connect(); c.execute(f"SET extension_directory='{ROOT}tmp/duckdb'; INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; SET s3_region='us-west-2'; SET threads={os.cpu_count()}; SET memory_limit='{os.environ.get('COAST_DUCKDB_MEMORY', '12GB')}'")
c.execute(f"""COPY (SELECT {cols} FROM read_parquet('s3://overturemaps-us-west-2/release/2026-12-16.0/theme={theme}/*', hive_partitioning=false)
  WHERE bbox.xmax >= -85.8 AND bbox.xmin <= -82.3 AND bbox.ymax >= 26.88 AND bbox.ymin <= 30.22) TO '{D}{what}.parquet.part' (FORMAT parquet, COMPRESSION zstd)""")
os.replace(f"{D}{what}.parquet.part", f"{D}{what}.parquet")
print(what, c.execute(f"SELECT count(*) FROM '{D}{what}.parquet'").fetchone()[0], "rows", round(os.path.getsize(f"{D}{what}.parquet") / 1e6), "MB", round(time.time() - t, 1), "s")
