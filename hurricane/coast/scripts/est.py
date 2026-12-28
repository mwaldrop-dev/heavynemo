"""Shared: the judged samples, the buildings they stand for, and weighted precision and recall with ranges.
Every sample was random inside flight x Big Bend x group of the first scorer, so weight = buildings in that cell / judged ones in it.
Cells nobody judged are spread over the judged ones of the same Big Bend side and group."""
import glob, numpy as np, pandas as pd, pyarrow.parquet as pq, labels as L
from scipy.stats import beta
from coast import D, RES
G = lambda v: np.where(v > .5, "HIGH", np.where(v >= .15, "MIDDLE", "LOW")); BEND = (-84.1, -83.0, 29.1, 30.1); HARD = "b14309d1"
near_horseshoe = lambda lon, lat: np.hypot((lon + 83.286) * 97000, (lat - 29.44) * 110900) < 4000
def population():
    a = pd.read_parquet(RES + "scores.parquet", columns=["id", "lon", "lat", "flight", "picture", "score_old_keaton", "score_new"]); a = a[(a.picture == "whole") & ~near_horseshoe(a.lon, a.lat)].copy()
    a["group"] = G(a.score_old_keaton); a["bend"] = a.lon.between(*BEND[:2]) & a.lat.between(*BEND[2:]); return a
def samples(a, sets=("sample1", "sample2", "sample3")):
    s = L.table(); return s[s.set.isin(sets)].merge(a, on="id")
def weigh(s, a):
    s = s.copy(); n = s.groupby(["flight", "bend", "group"]).id.transform("size"); N = a.groupby(["flight", "bend", "group"]).size(); has = set(map(tuple, s[["flight", "bend", "group"]].values)); rest = N[[i not in has for i in N.index]].groupby(level=[1, 2]).sum()
    s["w"] = [N[(f, b, g)] for f, b, g in zip(s.flight, s.bend, s.group)] / n; nb = s.groupby(["bend", "group"]).id.transform("size"); s["w"] += [rest.get((b, g), 0) for b, g in zip(s.bend, s.group)] / nb; return s
def report(s, a, col, ths=(.5, .7), name="", R=2000):
    """s: judged without U, with y and the score in col; a: population of the same region. Brackets: 5 to 95% of R resamples"""
    s = weigh(s, a).reset_index(drop=True); y, w, p = s.y.values, s.w.values, s[col].values; c = s.flight + s.bend.astype(str) + s.group; ix = [np.flatnonzero((c == v).values) for v in c.unique()]; r = np.random.default_rng(0); B = [np.concatenate([r.choice(v, len(v)) for v in ix]) for _ in range(R)]
    print(f"{name}: judged {len(s)}, gone {y.sum()}")
    for t in ths:
        f = p > t; e = lambda v: ((f[v] * y[v] * w[v]).sum() / max((f[v] * w[v]).sum(), 1e-9), (f[v] * y[v] * w[v]).sum() / max((y[v] * w[v]).sum(), 1e-9)); A = e(np.arange(len(s))); lo, hi = np.percentile([e(v) for v in B], [5, 95], axis=0)
        print(f"  >{t}: precision {A[0]:.2f} ({lo[0]:.2f}-{hi[0]:.2f}) recall {A[1]:.2f} ({lo[1]:.2f}-{hi[1]:.2f}) | in the sample: flagged {f.sum()}, right {(f & (y == 1)).sum()} of {y.sum()}")
    l = s[s.group == "LOW"]
    if len(l): n, k = len(l), int(l.y.sum()); up = beta.ppf(.95, k + 1, n - k); W = w[y == 1].sum(); wl = l.w[l.y == 1].sum(); print(f"  group under .15: {k} gone of {n} judged, 95% upper limit {up:.1%}; at that limit every recall is multiplied by {W / (W - wl + max(up * (a.group == 'LOW').sum(), wl)):.2f}")
def features(ids_i):
    F = {}; want = list(set(ids_i))
    for p in sorted(glob.glob(D + "scores3/s*.npz")):
        z = np.load(p); h = np.flatnonzero(np.isin(z["i"], want))
        if len(h): X = z["feat"]; F.update({int(z["i"][q]): X[q].astype(np.float32) for q in h})
    return F
