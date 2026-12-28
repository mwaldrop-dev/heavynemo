"""Train on Keaton Beach, check on Horseshoe Beach."""
import sys, time; sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np, pandas as pd, pyarrow.parquet as pq, pyarrow.compute as pc, shapely, rasterio
from concurrent.futures import ThreadPoolExecutor
from coast import *; import labels as L
T = pd.read_parquet(D + "data/tiles.parquet"); t = time.time()
B = pq.read_table(D + "data/buildings.parquet")
bb = B["bbox"].combine_chunks(); x = pc.struct_field(bb, "xmin").to_numpy(); y = pc.struct_field(bb, "ymin").to_numpy()
def town(box, gone, stand):
    k = (x >= box[0] - .002) & (x <= box[1] + .002) & (y >= box[2] - .002) & (y <= box[3] + .002)
    b = B.filter(k).select(["id", "wkb"]).to_pandas(); b["s"] = b.id.str[:8]
    lab = {**{i: 1 for i in gone}, **{i: 0 for i in stand}}; b = b[b.s.isin(lab)].copy(); b["y"] = b.s.map(lab)
    print("labels found", len(b), "of", len(lab), "; repeated short ids", int(b.s.duplicated().sum())); g = shapely.from_wkb(b.wkb.values); c = shapely.centroid(g)
    b["lon"], b["lat"] = shapely.get_x(c), shapely.get_y(c); return b.reset_index(drop=True), g
def pick(b, flight=None):
    """earliest flight that covers the centroid; within it, the tile where the point is farthest from an edge"""
    out = []
    for lo, la in zip(b.lon, b.lat):
        c = T[(T.west <= lo) & (T.east >= lo) & (T.south <= la) & (T.north >= la)]
        if flight: c = c[c.flight == flight]
        f = c[c.flight == c.flight.min()]; m = np.minimum.reduce([lo - f.west, f.east - lo, la - f.south, f.north - la]); out.append((f.iloc[int(np.argmax(m))].key, f.flight.iloc[0], sorted(c.flight.unique())))
    b["key"], b["flight"], fl = zip(*out); print("flights used", b.flight.value_counts().to_dict(), "covering", pd.Series([",".join(f) for f in fl]).value_counts().to_dict()); print("pixels per tile", T[T.key.isin(b.key)].w.value_counts().to_dict())
def crops(b):
    px = np.zeros((len(b), 3, 128, 128), np.uint8); ok = np.zeros(len(b)); n0, t0 = net_bytes(), time.time()
    def one(kv):
        with rasterio.Env(**GDAL): return kv[1].index.values, read_tile(kv[0], kv[1].lon.values, kv[1].lat.values)
    with ThreadPoolExecutor(16) as ex:
        for i, (a, o) in ex.map(one, b.groupby("key")): px[i], ok[i] = a, o
    print(f"photos: {len(b)} in {time.time()-t0:.1f} s, {(net_bytes()-n0)/1e6:.0f} MB, {b.key.nunique()} tiles, incomplete squares {(ok < .99).sum()}"); return px
kb, kg = town((-83.6, -83.575, 29.8125, 29.85), L.K_GONE, L.K_STAND); hb, hg = town((-83.31, -83.2625, 29.425, 29.455), L.H_GONE, L.H_STAND)
pick(kb); pick(hb, "20241002c"); kp, hp = crops(kb), crops(hb)
gpu = Gpu("check1"); run = clay(); feat = lambda b, g, p: np.concatenate([run(p[i:i + 64], b.lon.values[i:i + 64], b.lat.values[i:i + 64], masks(g[i:i + 64], b.lon.values[i:i + 64], b.lat.values[i:i + 64])) for i in range(0, len(b), 64)])
kf, hf = feat(kb, kg, kp), feat(hb, hg, hp); print(gpu.end())
from sklearn.pipeline import make_pipeline; from sklearn.preprocessing import StandardScaler; from sklearn.linear_model import LogisticRegression
m = make_pipeline(StandardScaler(), LogisticRegression(C=.01, class_weight="balanced", max_iter=5000)).fit(kf, kb.y)
s = m.predict_proba(hf)[:, 1]; hb["score"] = s; hit = int((s[hb.y == 1] > .5).sum()); fa = int((s[hb.y == 0] > .5).sum())
print(f"HORSESHOE BEACH: found {hit} of {(hb.y==1).sum()} gone, wrongly flagged {fa} of {(hb.y==0).sum()} standing   (expected about 23 of 24 and 1 of 92)")
print("missed", hb[(hb.y == 1) & (s <= .5)][["s", "score"]].values.tolist(), "wrong", hb[(hb.y == 0) & (s > .5)][["s", "score"]].values.tolist()); print("closest to .5", np.sort(np.abs(s - .5))[:5].round(3), "Keaton fit", ((m.predict(kf) == kb.y).mean()))
save_scorer(m, "old_keaton"); np.savez(D + "data/check.npz", kf=kf, ky=kb.y, hf=hf, hy=hb.y, hs=s); print(round(time.time() - t, 1), "s")
