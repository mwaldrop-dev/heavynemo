"""Big Bend: building there on 7 or 8 August 2024, gone after Hurricane Helene. One small scorer for "nothing stands here", used on both photo
dates; rank = after score x (1 - August score). Held out by area; Keaton Beach and Horseshoe Beach are separate tests, sample 4 is only tested
at the end. CPU. Output: out/change.parquet, leads to check by eye, not a damage count."""
import numpy as np, pandas as pd, pyarrow.parquet as pq
from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components; from scipy.spatial import cKDTree
from sklearn.pipeline import make_pipeline; from sklearn.preprocessing import StandardScaler; from sklearn.linear_model import LogisticRegression
from est import *; from coast import save_scorer
new = lambda: make_pipeline(StandardScaler(), LogisticRegression(C=.01, class_weight="balanced", max_iter=5000))
a = pd.read_parquet(D + "data/aug.parquet"); a = a[a.aug == "whole"].reset_index(drop=True); w = np.load(D + "data/aug_feat.npz"); assert int(w["n"]) == len(a) and (w["id"] == a.id.values).all(); XB = w["feat"].astype(np.float32)
b = pq.read_table(D + "data/b.parquet", columns=["i", "id"]).to_pandas(); a = a.merge(b, on="id"); a["row"] = np.arange(len(a)); F = features(a.i); XA = np.stack([F[i] for i in a.i]); print("Big Bend buildings with both photos", len(a), a.aug_flight.value_counts().to_dict())
lab = L.table(); t4 = lab[(lab.set == "sample4") & (lab.august != "")]; s = lab[(lab.set != "sample4") & ~lab.id.isin(t4.id)].drop_duplicates("id").merge(a[["id", "row", "lon", "lat", "flight", "score_old_keaton"]], on="id")
s["src"] = np.where(s.set.str.startswith("sample"), "samples", s.set); s["ya"] = np.where(s.label == "S", 0, np.where(s.label == "U", -1, 1)); s["yb"] = s.august.map({"B": 0, "N": 1}).fillna(-1).astype(int); s["y"] = np.where(s.ya == 0, 0, np.where((s.ya == 1) & (s.yb >= 0), 1 - s.yb, -1)); print(pd.crosstab(s.src, s.y).to_string(), " (1 = there in August, gone after; -1 = cannot tell)")
p = population(); o = samples(p); o = o[~o.bend & (o.label != "U")].merge(b, on="id"); FO = features(o.i); XO = np.stack([FO[i] for i in o.i]); yo = o.label.isin(["D", "E"]).astype(int).values      # labels of the rest of the coast: always in the training
q = cKDTree(np.c_[(s.lon + 83.6) * 96500, (s.lat - 29.8) * 110900]).query_pairs(1000, output_type="ndarray"); s["area"] = connected_components(coo_matrix((np.ones(len(q)), q.T), (len(s),) * 2), directed=False)[1]
for k, t in ((-1, "keaton"), (-2, "horseshoe")): s.loc[s.area.isin(set(s[s.src == t].area)), "area"] = k
r, ya, yb = s.row.values, s.ya.values, s.yb.values; notH = (s.area != -2).values
def fit(m): A, B = m & (ya >= 0), m & (yb >= 0); return new().fit(np.vstack([XO, XA[r[A]], XB[r[B]]]), np.r_[yo, ya[A], yb[B]])
rank = lambda M, i: M.predict_proba(XA[i])[:, 1] * (1 - M.predict_proba(XB[i])[:, 1]); s["rank"] = np.nan
for v in s.area.unique(): h = (s.area == v).values; s.loc[h, "rank"] = rank(fit(~h & notH), r[h])
full = fit(notH); save_scorer(full, "state_both_dates"); a["rank"] = rank(full, a.row.values); S = s[(s.src == "samples") & (s.y >= 0)].drop(columns=["area"]).copy(); S["bend"] = True; S["group"] = G(S.score_old_keaton)
report(S, p[p.bend], "rank", (.1, .2, .3, .6), "samples, held out by area; 'gone' here = there in August and gone after")
for t in ("keaton", "horseshoe"): g = s[(s.src == t) & (s.y >= 0)]; print(t, {c: f"{((g['rank'] > c) & (g.y == 1)).sum()} of {(g.y == 1).sum()} found, {((g['rank'] > c) & (g.y == 0)).sum()} of {(g.y == 0).sum()} wrong" for c in (.3, .6)})
x = t4.merge(a[["id", "rank"]], on="id"); print("sample 4, tested once:", {n: f"{(x['rank'][x.august == n] > .3).sum()} of {(x.august == n).sum()} above .3" for n in ("B", "N")}, "(B = stood in August, N = gone by then)")
print("leads to check by eye:", {c: int((a["rank"] > c).sum()) for c in (.3, .6)}); a[["id", "lon", "lat", "flight", "aug_flight", "rank"]].to_parquet(RES + "change.parquet", index=False)
