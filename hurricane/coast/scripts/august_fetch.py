"""Photos of 7, 8 and 12 August 2024 (NOAA, after Hurricane Debby, seven weeks before Helene) for every Big Bend building with a readable after
photo. Only the blocks needed are read. Same 40 m squares as after the storm. Labelled ones and high scores first -> data/aug.npz"""
import re, json, time, numpy as np, pandas as pd, rasterio, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from coast import *; import ranges as R, labels as L; from est import BEND
NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"; FL = ["20240808a", "20240807a", "20240812a"]
def ls(f):
    tok, o = None, []
    while True:
        q = {"list-type": "2", "prefix": f"2024_Hurricane_Debby/{f}_RGB/", **({"continuation-token": tok} if tok else {})}; r = ET.fromstring(urllib.request.urlopen(R.HOST + "?" + urllib.parse.urlencode(q), timeout=60).read())
        o += [(c.find(NS + "Key").text, int(c.find(NS + "Size").text)) for c in r.iter(NS + "Contents")]; t = r.find(NS + "NextContinuationToken")
        if t is None: return o
        tok = t.text
a = pd.read_parquet(RES + "scores.parquet"); a["bend"] = a.lon.between(*BEND[:2]) & a.lat.between(*BEND[2:]); a = a[a.bend & (a.picture == "whole")]
lab = set(L.table().id)
a["first"] = a.id.isin(lab); a = a.sort_values(["first", "score_new"], ascending=False).reset_index(drop=True); lo, la = a.lon.values, a.lat.values; print("buildings", len(a), "labelled", int(a["first"].sum()))
rows = []
for f in FL:
    n = 0
    for k, s in ls(f):
        m = re.search(r"C(\d{3})(\d\d)(\d\d)w(\d\d)(\d\d)(\d\d)n\.tif$", k)
        if not m: continue
        g = [int(x) for x in m.groups()]; w, no = -(g[0] + g[1] / 60 + g[2] / 3600), g[3] + g[4] / 60 + g[5] / 3600; n += 1; rows.append((f, k, s, w, no))
    print(f, n, "tiles")
t = pd.DataFrame(rows, columns=["flight", "key", "bytes", "w0", "n0"]); near = np.array([((lo > w - .0015) & (lo < w + .0145) & (la < n + .0015) & (la > n - .0145)).any() for w, n in zip(t.w0, t.n0)]); t = t[near].reset_index(drop=True); print("tiles near a building", t.groupby("flight").size().to_dict())
def head(k):
    with rasterio.Env(**GDAL), rasterio.open(URL + k) as d: b = d.bounds; return b.left, b.bottom, b.right, b.top, d.width, d.height, len(d.overviews(1)), d.count
with ThreadPoolExecutor(24) as ex: h = list(ex.map(head, t.key))
t[["west", "south", "east", "north", "w", "h", "ov", "bands"]] = h; print(t[["w", "h", "ov", "bands"]].drop_duplicates().to_string()); lv = [level(int(q.w), int(q.h), q.west, q.south, q.east, q.north) for q in t.itertuples()]; t["lev"] = [-9 if v[0] is None else v[0] for v in lv]; t["px"] = [v[1] for v in lv]; print("read levels", t.lev.value_counts().to_dict(), "pixel", t.px.min().round(3), t.px.max().round(3)); t.to_parquet(D + "data/aug_tiles.parquet")
hx, hy = 20 / MX(la), 20 / MY; N = len(a); px = np.zeros((N, 3, 128, 128), np.uint8); cov = np.zeros(N, np.float32); fl = np.array([""] * N, "U9"); tile = np.array([""] * N, "U60"); t0, n0 = time.time(), net_bytes()
def one(q):
    i = np.flatnonzero((cov < .999) & (lo + hx > q.west) & (lo - hx < q.east) & (la + hy > q.south) & (la - hy < q.north))
    if not len(i): return None
    for go in range(4):
        try: return q, i, *R.read_part(q.key, int(q.bytes), (q.west, q.south, q.east, q.north), lo[i], la[i], None if q.lev == -9 else int(q.lev))
        except Exception as e: err = e; time.sleep(2 + 5 * go)
    print("FAILED", q.key, str(err)[:100]); return None
for f in FL:
    G = {}
    with ThreadPoolExecutor(32) as ex:
        for r in ex.map(one, list(t[t.flight == f].itertuples())):
            if r is not None:
                for j, i in enumerate(r[1]):
                    if r[3][j].any(): G.setdefault(int(i), []).append((r[3][j].mean(), r[2][j], r[3][j], r[0].key.split("/")[-1]))
    n = 0
    for i, v in G.items():
        v.sort(key=lambda x: -x[0]); p = np.zeros((3, 128, 128), np.uint8); al = np.zeros((128, 128), bool)
        for _, q, m, _k in v: m = m & ~al; p[:, m] = q[:, m]; al |= m
        if al.mean() > cov[i]: px[i] = p; cov[i] = al.mean(); fl[i] = f; tile[i] = v[0][3]; n += 1
    print(f, "squares taken", n, "| whole so far", int((cov >= .999).sum()), f"| {time.time() - t0:.0f} s {(net_bytes() - n0) / 1e6:.0f} MB", flush=True)
g = px.astype(np.float32).mean(1).reshape(N, 32, 4, 32, 4).mean((2, 4)).reshape(N, -1); q = np.percentile(g, [5, 50, 95], axis=1); a["cover"], a["aug_flight"], a["aug_tile"], a["aug_mid"], a["aug_contrast"] = cov, fl, tile, q[1], q[2] - q[0]; a["aug"] = np.where(cov < .999, np.where(cov > 0, "partial", "none"), np.where((a.aug_contrast < 15) | (a.aug_mid < 30), "cannot be judged", "whole"))
print(a.aug.value_counts().to_dict(), "\nlabelled:", a[a["first"]].aug.value_counts().to_dict(), "\n", pd.crosstab(a.aug_flight, a.aug).to_string()); a.to_parquet(D + "data/aug.parquet", index=False)
k = np.flatnonzero((a.aug == "whole").values); np.savez(D + "data/aug.npz", id=a.id.values[k].astype(str), lon=lo[k], lat=la[k], px=px[k]); print("saved", len(k))
