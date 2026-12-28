"""Buildings of 40 m2 or more, named roads and photo tiles, in degrees and in metres (EPSG:3086, Florida)."""
import time, numpy as np, pandas as pd, pyarrow as pa, pyarrow.parquet as pq, shapely, pyproj
D = __import__("coast").D + "data/"; t = time.time(); tr = pyproj.Transformer.from_crs(4326, 3086, always_xy=True)
m = lambda g: shapely.transform(g, lambda c: np.column_stack(tr.transform(c[:, 0], c[:, 1])))
b = pq.read_table(D + "buildings.parquet", columns=["id", "wkb"]); g = shapely.from_wkb(b["wkb"].to_numpy()); c = shapely.centroid(g); lon, lat = shapely.get_x(c), shapely.get_y(c)
area = shapely.area(g) * 111320 * np.cos(np.radians(lat)) * 110900
k = (area >= 40) & (lon >= -85.8) & (lon <= -82.3) & (lat >= 26.88) & (lat <= 30.22); print(len(g), "buildings,", k.sum(), "kept")
g, lon, lat = g[k], lon[k], lat[k]; n = len(g)
pq.write_table(pa.table({"i": np.arange(n, dtype=np.int64), "id": b["id"].filter(pa.array(k)), "lon": lon, "lat": lat, "area": area[k], "pt": pa.array(shapely.to_wkb(shapely.points(lon, lat)), pa.binary()), "deg": pa.array(shapely.to_wkb(g), pa.binary()), "g": pa.array(shapely.to_wkb(m(g)), pa.binary())}), D + "b.parquet", compression="zstd")
r = pd.read_parquet(D + "segment.parquet", columns=["id", "subtype", "name", "wkb"]); r = r[(r.subtype == "road") & r.name.notna() & (r.name.str.strip() != "")].sort_values("id"); q = m(shapely.from_wkb(r.wkb.values))
pq.write_table(pa.table({"r": np.arange(len(r), dtype=np.int64), "name": r.name.values, "g": pa.array(shapely.to_wkb(q), pa.binary())}), D + "r.parquet"); print(len(r), "named road pieces,", shapely.get_num_coordinates(q).sum(), "points")
T = pd.read_parquet(D + "tiles.parquet"); pq.write_table(pa.table({"t": np.arange(len(T), dtype=np.int64), "g": pa.array(shapely.to_wkb(shapely.box(T.west, T.south, T.east, T.north)), pa.binary())}), D + "t.parquet")
print("building corners", shapely.get_num_coordinates(g).sum(), "invalid", (~shapely.is_valid(g)).sum(), round(time.time() - t, 1), "s")
