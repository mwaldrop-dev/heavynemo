"""The whole fetch, in rounds; starts again where it stopped. crops3/: one file per tile and round, plus m*.npz for joined squares.
Round by round, each building still open tries its next flight with a likely whole picture. At the end the rest get the earliest
flight in which the outline itself is covered (partial), or stay unscored. A row with fin=1 (whole) or 2 (partial) is ready to score."""
import os, sys, time, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, pyarrow.parquet as pq, shapely
from concurrent.futures import ThreadPoolExecutor, as_completed
from coast import *; import ranges as R
CD = os.environ.get("COAST_CROPS3", D + "crops3/"); os.makedirs(CD, exist_ok=True); clock = lambda: time.clock_gettime(time.CLOCK_MONOTONIC_RAW); WK = int(os.environ.get("COAST_FETCH_THREADS", "40"))
T = pd.read_parquet(D + "data/tiles2.parquet"); fl = np.sort(T.flight.unique()); p = pd.read_parquet(D + "data/pairs.parquet"); b = pq.read_table(D + "data/b.parquet", columns=["lon", "lat"]).to_pandas(); lo, la = b.lon.values, b.lat.values
if len(sys.argv) > 1: p = p[p.t.isin(p[p.f < int(sys.argv[1])].t.unique()[:int(sys.argv[2])])]   # test: a few tiles
G = p.groupby(["i", "f"]).agg(cov=("cov", "first"), multi=("multi", "first")).reset_index(); G["tested"] = False; G["whole"] = False
name = lambda r, k: CD + f"r{r}_{k}.npz"; t0, n0 = clock(), net_bytes(); log = lambda *a: print(f"[{clock() - t0:.0f} s, {(net_bytes() - n0) / 1e9:.2f} GB]", *a, flush=True)
def save(f, **k): np.savez(f + ".part.npz", **k); os.replace(f + ".part.npz", f)
def one(r, k, i, multi):
    if os.path.exists(name(r, k)): z = np.load(name(r, k)); return k, z["i"], z["ok"]
    q = T.iloc[k]
    for go in range(4):
        try:
            px, al = R.read_part(q.key, int(q.bytes), (q.west, q.south, q.east, q.north), lo[i], la[i], None if q.lev == -9 else int(q.lev)); ok = al.reshape(len(i), -1).mean(1)
            save(name(r, k), i=i, t=np.full(len(i), k), ok=ok, px=px, al=np.packbits(al.reshape(len(i), -1), axis=1), fin=((ok >= .999) & ~multi).astype(np.int8)); return k, i, ok
        except Exception as e: err = e; time.sleep(3 + 10 * go)
    raise RuntimeError(f"{q.key}: {err}")
def join(rows):
    """rows of (file, position) for one square, best tile first -> joined picture and cover"""
    px = np.zeros((3, 128, 128), np.uint8); al = np.zeros((128, 128), bool)
    for z, j in rows: a = np.unpackbits(z["al"][j]).reshape(128, 128).astype(bool) & ~al; px[:, a] = z["px"][j][:, a]; al |= a
    return px, al
def run(r, sel, keep):
    """fetch the pairs of the chosen (building, flight) groups; returns the cover of every group. keep: also return pictures"""
    q = p.merge(sel[["i", "f"]], on=["i", "f"]); jobs = [(k, g.i.values, g.multi.values) for k, g in q.groupby("t")]; got = {}
    with ThreadPoolExecutor(WK) as ex:
        fs = [ex.submit(one, r, *j) for j in jobs]
        for n, x in enumerate(as_completed(fs), 1):
            try: k, i, ok = x.result(); got[k] = (i, ok)
            except Exception as e: open(D + "data/fetch3_failed.txt", "a").write(str(e)[:300] + "\n"); log("FAILED", str(e)[:150])
            if n % 200 == 0 or n == len(fs): log(f"round {r}: {n}/{len(fs)} tiles, {sum(len(v[0]) for v in got.values())} squares")
    c = pd.concat([pd.DataFrame(dict(i=i, t=k, ok=ok, j=np.arange(len(i)))) for k, (i, ok) in got.items()]) if got else pd.DataFrame(dict(i=[], t=[], ok=[], j=[]))
    return q.merge(c, on=["i", "t"]).sort_values(["i", "f", "m"], ascending=[True, True, False])
def merged(r, c, kind, want):
    """join the groups in c, keep those that pass `want`, write them for scoring"""
    Z, out = {}, []
    for t, g in c.groupby("t"):                              # only the rows needed, or this would hold whole tiles in memory
        z = np.load(name(r, t)); j = g.j.values.astype(int); px, al = z["px"][j], z["al"][j]; Z.update({(t, v): dict(px=px[n:n + 1], al=al[n:n + 1]) for n, v in enumerate(j)})
    for (i, f), g in c.groupby(["i", "f"], sort=True):
        rows = [(Z[(t, int(j))], 0) for t, j in zip(g.t, g.j)]
        px, al = join(rows)
        if want(i, al): out.append((i, g.t.iloc[0], al.mean(), px))
    for a in range(0, len(out), 2000):
        o = out[a:a + 2000]; save(CD + f"m{r}_{kind}_{a // 2000}.npz", i=np.array([x[0] for x in o]), t=np.array([x[1] for x in o]), ok=np.array([x[2] for x in o]), px=np.stack([x[3] for x in o]), fin=np.full(len(o), kind, np.int8))
    return np.array([x[0] for x in out], np.int64)
done = np.zeros(len(b), np.int8); count = {}
for r in range(20):
    o = G[~G.tested & (G["cov"] > .9) & (done[G.i] == 0)].drop_duplicates("i")
    if not len(o): break
    c = run(r, o, False); w = c[~c.multi & (c.ok >= .999)].i.values; done[w] = 1; mm = merged(r, c[c.multi], 1, lambda i, al: al.mean() >= .999) if c.multi.any() else []; done[mm] = 1
    G.loc[o.index, "tested"] = True; count[f"round {r}"] = dict(tried=len(o), whole=len(w) + len(mm), joined=len(mm)); log(count[f"round {r}"])
rest = G[(done[G.i] == 0) & (G["cov"] > .02)]; hd = np.unique(rest.i.values); log("trying the outline for", len(hd), "buildings in", len(rest), "photos")
if len(rest):
    c = run(90, rest, True); deg = dict(zip(hd.tolist(), shapely.from_wkb(pq.read_table(D + "data/b.parquet", columns=["deg"])["deg"].take(hd).to_numpy()))); e = (np.arange(128) + .5) / 128 * 40 - 20; gx, gy = [v.ravel() for v in np.meshgrid(e, -e)]
    def outline(i, al):
        if done[i]: return False
        s = shapely.contains_xy(deg[i], lo[i] + gx / MX(la[i]), la[i] + gy / MY)
        if s.any() and al.ravel()[s].mean() >= .999: done[i] = 2; return True
        return False
    merged(90, c, 2, outline)
r = dict(whole=int((done == 1).sum()), partial=int((done == 2).sum()), touched_by_a_tile=int(p.i.nunique()), rounds=count, seconds=round(clock() - t0, 1), received_mb=round((net_bytes() - n0) / 1e6), asked_mb=round(R.count[0] / 1e6), threads=WK); r["not_scored"] = r["touched_by_a_tile"] - r["whole"] - r["partial"]
np.save(D + "data/done.npy", done); log(r); json.dump(r, open(CD + "DONE.json", "w"), indent=1)
