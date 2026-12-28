"""train.py NAME SET...: a small scorer for the after photos from the saved features and the labels made by eye. CPU, about a minute.
"train.py new_again sample1 sample2" makes the scorer that came with this folder (scorers/new.npz) again.
Judged by leaving out whole areas (buildings under 1 km apart are one area). Horseshoe Beach is only tested. AS_D=b14309d1 counts that building as wreckage."""
import os, sys, numpy as np, pandas as pd, pyarrow.parquet as pq
from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components; from scipy.spatial import cKDTree
from sklearn.pipeline import make_pipeline; from sklearn.preprocessing import StandardScaler; from sklearn.linear_model import LogisticRegression
from est import *; from coast import save_scorer, load_scorer
name, sets = sys.argv[1], sys.argv[2:] or ["sample1", "sample2"]; new = lambda: make_pipeline(StandardScaler(), LogisticRegression(C=.01, class_weight="balanced", max_iter=5000))
b = pq.read_table(D + "data/b.parquet", columns=["i", "id", "lon", "lat"]).to_pandas(); c = np.load(D + "data/check.npz"); lab = L.table(); kt = b[b.id.isin(lab.id[lab.set == "keaton"])]; assert len(kt) == len(c["ky"])
s = lab[lab.set.isin(sets)].merge(b, on="id"); h = s.id.str.startswith(os.environ.get("AS_D") or "-"); s.loc[h, "label"] = "D"; s = s[(s.label != "U") & ~near_horseshoe(s.lon, s.lat)]; F = features(s.i); s = s[s.i.isin(F)].reset_index(drop=True); X = np.stack([F[i] for i in s.i]); y = s.label.isin(["D", "E"]).astype(int).values; s["y"] = y
xy = lambda q: np.c_[(q.lon - kt.lon.mean()) * 96500, (q.lat - kt.lat.mean()) * 110900]; P = np.vstack([xy(s), xy(kt)]); q = cKDTree(P).query_pairs(1000, output_type="ndarray"); q = np.vstack([q, np.c_[np.full(len(kt) - 1, len(s)), np.arange(len(s) + 1, len(P))]]); g = connected_components(coo_matrix((np.ones(len(q)), q.T), (len(P),) * 2), directed=False)[1]; area, ka = g[:len(s)], g[len(s)]; s["p"] = np.nan
for v in np.unique(area):
    t = area == v; k = v != ka; s.loc[t, "p"] = new().fit(np.vstack([X[~t], c["kf"]]) if k else X[~t], np.r_[y[~t], c["ky"]] if k else y[~t]).predict_proba(X[t])[:, 1]
M = new().fit(np.vstack([X, c["kf"]]), np.r_[y, c["ky"]]); print("training rows", len(y) + len(c["ky"]), "gone", int(y.sum() + c["ky"].sum())); save_scorer(M, name); a = population(); e = s[["id", "label", "y", "p"]].merge(a, on="id")
report(e, a, "p", (.5, .7, .9), "whole coast, held out by area"); report(e[e.bend], a[a.bend], "p", (.5, .7, .9), "Big Bend, held out by area")
hs, hy = M.predict_proba(c["hf"])[:, 1], c["hy"]; ref = load_scorer("new").predict_proba(c["hf"])[:, 1]; print("Horseshoe Beach, never trained on:", {t: f"{(hs[hy == 1] > t).sum()} of {(hy == 1).sum()} gone found, {(hs[hy == 0] > t).sum()} of {(hy == 0).sum()} standing flagged" for t in (.5, .7)}); print("largest difference to scorers/new.npz there:", float(np.abs(hs - ref).max()))
