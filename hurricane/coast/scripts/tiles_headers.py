"""Read the header of every photo tile (bounds, size, blocks, overviews) -> data/tiles.parquet"""
from coast import D as ROOT
import csv, time, rasterio, pandas as pd, warnings
from concurrent.futures import ThreadPoolExecutor
warnings.filterwarnings("ignore")
T = list(csv.DictReader(open(ROOT + "data/tiles.csv")))
env = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="5", GDAL_HTTP_RETRY_DELAY="1", GDAL_HTTP_TIMEOUT="60")
def hd(r):
    try:
        with rasterio.Env(**env):
            with rasterio.open("/vsicurl/https://noaa-eri-pds.s3.amazonaws.com/" + r["key"]) as d:
                b = d.bounds
                return dict(flight=r["flight"], key=r["key"], bytes=int(r["bytes"]), west=b.left, south=b.bottom, east=b.right, north=b.top, w=d.width, h=d.height,
                            crs=str(d.crs), bands=d.count, dtype=d.dtypes[0], block=str(d.block_shapes[0]), ov=str(d.overviews(1)), ci=str([c.name for c in d.colorinterp]),
                            comp=str(d.compression), inter=str(d.interleaving), nodata=str(d.nodata), name_w=float(r["west"]), name_n=float(r["north"]))
    except Exception as e: return dict(flight=r["flight"], key=r["key"], error=str(e)[:200])
t = time.time()
with ThreadPoolExecutor(64) as ex: D = pd.DataFrame(ex.map(hd, T))
print(round(time.time() - t, 1), "s for", len(D)); D.to_parquet(ROOT + "data/tiles.parquet")
if "error" in D: print("errors", D.error.notna().sum(), D.error.dropna().head(3).tolist()); D = D[D.error.isna()]
for c in ("crs", "bands", "dtype", "block", "ov", "ci", "comp", "inter", "nodata"): print(c, D[c].value_counts().head(5).to_dict())
print("size px", D.w.describe()[["min", "50%", "max"]].tolist(), "deg", (D.east - D.west).round(6).value_counts().head(4).to_dict())
off = ((D.west - D.name_w).abs() > 1e-5) | ((D.north - D.name_n).abs() > 1e-5); print("start off the name's corner:", off.sum()); print(D[off][["key", "west", "name_w", "north", "name_n"]].head(3).to_string())
