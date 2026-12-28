"""Optional: can the older NAIP photo tell "building there before" from "bare before"? A small scorer on before and after features, held out by area,
against the photos read by eye (column naip in labels.csv: B building, N no building, U cannot tell). Needs before_naip.py and features.py first."""
import numpy as np, pandas as pd, pyarrow.parquet as pq
from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components; from scipy.spatial import cKDTree
from sklearn.pipeline import make_pipeline; from sklearn.preprocessing import StandardScaler; from sklearn.linear_model import LogisticRegression
from est import *; from coast import save_scorer
new = lambda: make_pipeline(StandardScaler(), LogisticRegression(C=.01, class_weight="balanced", max_iter=5000)); z = np.load(D + "data/before_labelled.npz"); w = np.load(D + "data/before_labelled_feat.npz"); assert int(w["n"]) == len(z["id"]) and (w["id"] == z["id"]).all(); X = w["feat"].astype(np.float32)
lab = L.table(); s = pd.DataFrame(dict(id=z["id"], label=z["label"], lon=z["lon"], lat=z["lat"])); s["eye"] = s.id.map(lab[lab.set != "sample4"].drop_duplicates("id").set_index("id").naip).fillna(""); b = pq.read_table(D + "data/b.parquet", columns=["i", "id"]).to_pandas(); s = s.merge(b, on="id"); F = features(s.i); A = np.stack([F[i] for i in s.i]); ya = s.label.isin(["D", "E"]).astype(int).values
q = cKDTree(np.c_[(s.lon + 83.59) * 96500, (s.lat - 29.83) * 110900]).query_pairs(1000, output_type="ndarray"); area = connected_components(coo_matrix((np.ones(len(q)), q.T), (len(s),) * 2), directed=False)[1]
y = np.where(s.eye == "N", 1, np.where((s.eye == "B") | ((s.eye == "") & (s.label == "S")), 0, -1)); p = np.zeros(len(s))      # standing buildings nobody looked at count as "building there"
for v in np.unique(area): h = area == v; m = ~h & (y >= 0); p[h] = new().fit(np.vstack([X[m], A[~h]]), np.r_[y[m], ya[~h]]).predict_proba(X[h])[:, 1]
c = np.where(p < .2, "building", np.where(p >= .8, "bare", "cannot tell")); m = (s.label != "S").values; print("gone ones: read by eye (rows) against the scorer\n", pd.crosstab(s.eye[m], c[m]).to_string()); print("standing ones called bare:", int(((s.label == "S").values & (c == "bare")).sum()), "of", int((s.label == "S").sum()))
m = y >= 0; save_scorer(new().fit(np.vstack([X[m], A]), np.r_[y[m], ya]), "before_naip")
