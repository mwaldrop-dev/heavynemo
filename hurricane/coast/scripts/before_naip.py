"""Before squares from USDA NAIP photos (Microsoft Planetary Computer, no account): 2023, else 2022, else 2021. Small windows only.
Makes data/before_labelled.npz for every labelled building. In the Big Bend the August 2024 photos (august_fetch.py) replaced these."""
import os, sys, json, time, threading, urllib.request
import numpy as np, pandas as pd, shapely, rasterio; from concurrent.futures import ThreadPoolExecutor
from rasterio.vrt import WarpedVRT; from rasterio.windows import from_bounds; from rasterio.enums import Resampling
from coast import D, MX, MY, net_bytes
A = "https://planetarycomputer.microsoft.com/api/"
def J(u, d=None): return json.loads(urllib.request.urlopen(urllib.request.Request(u, json.dumps(d).encode() if d else None, {"Content-Type": "application/json", "User-Agent": "python"}), timeout=60).read())
def catalogue(year):
    f = D + f"data/naip{year}.json"
    if not os.path.exists(f):
        out, u, q = [], A + "stac/v1/search", dict(collections=["naip"], limit=500, bbox=[-85.8, 26.88, -82.3, 30.22], datetime=f"{year}-01-01/{year}-12-31")
        while True:
            r = J(u, q); out += [dict(id=i["id"], day=i["properties"]["datetime"][:10], href=i["assets"]["image"]["href"], g=i["geometry"]) for i in r["features"]]; n = [l for l in r["links"] if l["rel"] == "next"]
            if not n: break
            q = n[0].get("body", q); u = n[0]["href"]
        json.dump(out, open(f, "w"))
    return json.load(open(f))
def squares(lon, lat, threads=24):
    C = sum((catalogue(y) for y in (2023, 2022, 2021)), []); G = shapely.STRtree([shapely.geometry.shape(c["g"]) for c in C]); hx, hy = 20 / MX(lat), 20 / MY; box = shapely.box(lon - hx, lat - hy, lon + hx, lat + hy); first = {}
    for i, k in sorted(zip(*[v.tolist() for v in G.query(box, predicate="within")])): first.setdefault(i, k)
    for i, k in sorted(zip(*[v.tolist() for v in G.query(shapely.points(lon, lat), predicate="within")])): first.setdefault(i, k)      # no photo holds the whole square: take one that holds the middle
    todo = {}; [todo.setdefault(k, []).append(i) for i, k in first.items()]; parts = [(k, v[j:j + 40]) for k, v in todo.items() for j in range(0, len(v), 40)]
    px = np.zeros((len(lon), 3, 128, 128), np.uint8); ok = np.zeros(len(lon), np.float32); day = np.array([""] * len(lon), "U10"); tok = [0, ""]; lock = threading.Lock(); bad = []
    def token():
        with lock:
            if time.time() - tok[0] > 1200: tok[:] = [time.time(), J(A + "sas/v1/token/naip")["token"]]
            return tok[1]
    def one(p):
        c = C[p[0]]
        for go in range(3):
            try:
                with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="1", GDAL_HTTP_TIMEOUT="60"), rasterio.open("/vsicurl/" + c["href"] + "?" + token()) as d, WarpedVRT(d, crs="EPSG:4326", resampling=Resampling.bilinear, add_alpha=True) as v:
                    for i in p[1]:
                        w = from_bounds(lon[i] - hx[i], lat[i] - hy, lon[i] + hx[i], lat[i] + hy, v.transform); z = v.read([1, 2, 3, v.count], window=w, out_shape=(4, 128, 128), resampling=Resampling.bilinear) if w.col_off >= 0 and w.row_off >= 0 and w.col_off + w.width <= v.width and w.row_off + w.height <= v.height else None
                        if z is not None: px[i] = z[:3]; ok[i] = (z[3] > 0).mean(); day[i] = c["day"]
                return
            except Exception as e: err = str(e)[:80].split("?")[0]; time.sleep(2)
        bad.append((c["id"], len(p[1]), err))
    with ThreadPoolExecutor(threads) as ex: list(ex.map(one, sorted(parts, key=lambda p: -len(p[1]))))
    print("photos", len(todo), "| failed", bad); return px, ok, day
if __name__ == "__main__":
    from est import population, samples
    s = samples(population()); s = s[s.label != "U"].drop_duplicates("id").reset_index(drop=True); t, n = time.time(), net_bytes(); px, ok, day = squares(s.lon.values, s.lat.values); print(len(s), "squares", round(time.time() - t, 1), "s", round((net_bytes() - n) / 1e6), "MB; whole", int((ok > .99).sum()), pd.Series(day).str[:4].value_counts().to_dict())
    np.savez(D + "data/before_labelled.npz", id=s.id.values.astype(str), label=s.label.values.astype(str), lon=s.lon, lat=s.lat, px=px, ok=ok, day=day)
