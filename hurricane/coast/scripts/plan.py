"""Which photos could show each building? For every building and flight: the tiles its 40 m square touches, and how much of
the square has a picture, judged from the coarsest level of each tile. Writes data/pairs.parquet."""
import os, sys, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, pyarrow.parquet as pq, shapely, rasterio, tempfile
from concurrent.futures import ThreadPoolExecutor
from coast import *; import ranges as R
t0 = time.time(); T = pd.read_parquet(D + "data/tiles.parquet"); b = pq.read_table(D + "data/b.parquet", columns=["lon", "lat"]).to_pandas(); lo, la = b.lon.values, b.lat.values; hx, hy = 20 / MX(la), 20 / MY
i, t = shapely.STRtree(shapely.box(T.west, T.south, T.east, T.north)).query(shapely.box(lo - hx, la - hy, lo + hx, la + hy), predicate="intersects")
fl = np.sort(T.flight.unique()); f = np.searchsorted(fl, T.flight.values)[t]
W, S_, E_, N_ = (T[c].values[t] for c in ("west", "south", "east", "north")); m = np.minimum.reduce([(lo[i] - W) / hx[i], (E_ - lo[i]) / hx[i], (la[i] - S_) / hy, (N_ - la[i]) / hy]) * 20   # metres from the centre to the tile's edge
p = pd.DataFrame(dict(i=i, f=f, t=t, m=m)).sort_values(["i", "f", "m"], ascending=[True, True, False]); g = p.groupby(["i", "f"]); best = g.m.transform("first"); p = p[(best < 20.0) | (g.cumcount() == 0)].reset_index(drop=True)
def coarse(k):
    r = T.iloc[k]; n = r.ov.count(",") + 1 - 1; head, off, cnt, w, h = R.index(r.key, int(r.bytes), n); c = cnt > 0; a, e = int(off[c].min()), int((off + cnt)[c].max())
    with tempfile.NamedTemporaryFile(dir="/dev/shm", suffix=".tif") as x:
        x.truncate(int(r.bytes)); x.write(head); x.seek(max(0, a - 8)); x.write(R.get(r.key, max(0, a - 8), min(int(r.bytes), e + 8))); x.flush()
        with rasterio.open(x.name, overview_level=n) as d: return d.read(4) > 127
used = np.unique(p.t.values); n0 = net_bytes()
with ThreadPoolExecutor(48) as ex: A = dict(zip(used, ex.map(coarse, used)))
print(len(used), "tiles, coarse pictures", round((net_bytes() - n0) / 1e6), "MB", round(time.time() - t0), "s; share of tile with picture, median", round(float(np.median([a.mean() for a in A.values()])), 2))
o = (np.arange(9) + .5) / 9 * 2 - 1; ox, oy = [v.ravel() for v in np.meshgrid(o, o)]; hit = np.zeros((len(p), 81), bool); order = np.argsort(p.t.values, kind="stable"); cut = np.searchsorted(p.t.values[order], used, side="left").tolist() + [len(p)]
for n, k in enumerate(used):
    q = order[cut[n]:cut[n + 1]]; j = p.i.values[q]; r = T.iloc[k]; a = A[k]; x = ((lo[j][:, None] + ox * hx[j][:, None]) - r.west) / (r.east - r.west) * a.shape[1]; y = (r.north - (la[j][:, None] + oy * hy)) / (r.north - r.south) * a.shape[0]
    ok = (x >= 0) & (y >= 0) & (x < a.shape[1]) & (y < a.shape[0]); hit[q] = ok & a[np.clip(y, 0, a.shape[0] - 1).astype(int), np.clip(x, 0, a.shape[1] - 1).astype(int)]
k = (p.i.values != np.r_[-1, p.i.values[:-1]]) | (p.f.values != np.r_[-1, p.f.values[:-1]]); gi = np.cumsum(k) - 1; cov = np.logical_or.reduceat(hit, np.flatnonzero(k)).mean(1); p["cov"] = cov[gi]; p["multi"] = np.bincount(gi)[gi] > 1
p.to_parquet(D + "data/pairs.parquet"); h = p[k]; e = h[h["cov"] > .9].groupby("i").f.min(); print(p.i.nunique(), "buildings touched by a tile,", len(h), "building and flight pairs,", int(h.multi.sum()), "need two tiles or more")
print("buildings with a likely whole picture", len(e), "; first four flights only", int((e < 4).sum()), "; only partly", int((h.groupby("i")["cov"].max().between(.02, .9)).sum()), "; none", int((h.groupby("i")["cov"].max() <= .02).sum())); print(pd.Series(fl[e.values]).value_counts().sort_index().to_string())
L = [level(*r) for r in T[["w", "h", "west", "south", "east", "north"]].itertuples(index=False)]; T["lev"] = [-9 if x[0] is None else x[0] for x in L]; T["px"] = [x[1] for x in L]; T.to_parquet(D + "data/tiles2.parquet")
u = p.merge(e.rename("ef"), left_on="i", right_index=True); u = u[u.f == u.ef]
def size(kj):
    k, j = kj; r = T.iloc[k]; h_, off, cnt, w, h = R.index(r.key, int(r.bytes), None if r.lev == -9 else int(r.lev)); return int(cnt[R.blocks(R.wins(lo[j], la[j], rasterio.transform.from_bounds(r.west, r.south, r.east, r.north, w, h)), w, h)].sum())
with ThreadPoolExecutor(48) as ex: print("download for the first round:", round(sum(ex.map(size, [(k, v.values) for k, v in u.groupby("t").i])) / 1e9, 1), "GB from", u.t.nunique(), "tiles;", round(time.time() - t0), "s")
