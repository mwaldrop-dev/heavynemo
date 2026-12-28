"""Result files: scores.parquet, features.parquet, summary.csv, contact sheets. Two scores from 0 to 1 for "no building there now":
score_old_keaton (trained on Keaton Beach only) and score_new (retrained with labels from the whole coast). Neither is a damage figure."""
import os, sys, glob, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, pyarrow as pa, pyarrow.parquet as pq, shapely
from PIL import Image, ImageDraw
from coast import *
def roads():
    """nearest named road: cuGeo's answer if that step ran, else GEOS's (one road per building where several are equally near)"""
    f = D + "data/gpu_roads.npz"; r = [v for v in np.load(f if os.path.exists(f) else D + "data/cpu_roads.npz").values()]; k = np.r_[True, r[0][1:] != r[0][:-1]]; return [v[k] for v in r]
PART = os.environ.get("COAST_PARTIAL") == "1"
if PART: RES += "partial/"; os.makedirs(RES, exist_ok=True)
F = sorted(glob.glob(D + "scores3/s*.npz")); T = pd.read_parquet(D + "data/tiles2.parquet"); Z = [np.load(f) for f in F]; s = pd.DataFrame({k: np.concatenate([z[k] for z in Z]) for k in ("i", "t", "ok", "fin", "score")}); assert s.i.is_unique
M = load_scorer("new"); s["new"] = np.concatenate([M.predict_proba(z["feat"].astype(np.float32))[:, 1].astype(np.float32) for z in Z]); assert np.isfinite(s.new).all() and np.isfinite(s.score).all()
b = pq.read_table(D + "data/b.parquet", columns=["i", "id", "lon", "lat", "area"]).to_pandas(); r = roads(); nm = pq.read_table(D + "data/r.parquet", columns=["name"])["name"].to_numpy()
p = pd.read_parquet(D + "data/pairs.parquet", columns=["i"]).i.unique(); a = b[b.i.isin(p)].merge(pd.DataFrame(dict(i=r[0], road=nm[r[1]], road_m=r[2])), on="i", how="left").merge(s, on="i", how="left")
h = a.t.notna(); ti = a.t.fillna(0).astype(int).values; a["flight"] = np.where(h, T.flight.values[ti], None); a["tile"] = np.where(h, [os.path.basename(k) for k in T.key.values[ti]], None); a["pixel_m"] = np.where(h, T.px.values[ti], np.nan)
a["picture"] = a.fin.map({1: "whole", 2: "partial"}).fillna("none"); fd = np.load(D + "data/done.npy")[a.i.values]; wait = (fd > 0) & a.t.isna().values; assert PART or not wait.any(), f"{wait.sum()} buildings with a picture have no score yet"; a.loc[wait, "picture"] = "not scored yet"; see = pd.read_parquet(D + "data/seeing.parquet", columns=["i", "mid", "contrast"]); assert see.i.is_unique; a = a.merge(see, on="i", how="left"); wh = a.picture == "whole"; assert a.contrast[wh].notna().all(); a.loc[wh & ((a.contrast < 15) | (a.mid < 30)), "picture"] = "cannot be judged"; a = a.rename(columns={"ok": "cover", "area": "area_m2"}); a["cannot_be_judged"] = a.picture == "cannot be judged"; pq.write_table(pa.Table.from_pandas(a.rename(columns=dict(score="score_old_keaton", new="score_new", mid="brightness"))[["id", "lon", "lat", "flight", "tile", "pixel_m", "picture", "cannot_be_judged", "cover", "road", "road_m", "score_old_keaton", "score_new", "area_m2", "brightness", "contrast"]], preserve_index=False), RES + "scores.parquet", compression="zstd")
if not PART:
  w = pq.ParquetWriter(D + "features.parquet", pa.schema([("id", pa.string()), ("feature", pa.list_(pa.float16(), 1024))]), compression="zstd"); ids = b.id.values
  for f in F: z = np.load(f); w.write_table(pa.table({"id": pa.array(ids[z["i"]], pa.string()), "feature": pa.FixedSizeListArray.from_arrays(pa.array(z["feat"].ravel(), pa.float16()), 1024)}, schema=w.schema))
  w.close(); bad = sum(int((~np.isfinite(np.load(f)["feat"])).sum()) for f in F); print("features", round(os.path.getsize(D + "features.parquet") / 1e9, 2), "GB, values not finite:", bad)
q = a[a.picture.isin(["whole", "partial"])].copy(); q["gone"] = q.new > .5; q["old_hi"] = q.score > .5; q["cell_lon"] = (np.floor(q.lon / .05) * .05).round(2); q["cell_lat"] = (np.floor(q.lat / .05) * .05).round(2); W = q[q.picture == "whole"]
if PART: print("pictures", a.picture.value_counts().to_dict(), "\nscored whole by flight", W.flight.value_counts().sort_index().to_dict())
else:
  x = [g.groupby(k).agg(buildings=("i", "size"), share_old_score_above_half=("old_hi", "mean"), share_new_score_above_half=("gone", "mean")).round(4).reset_index().assign(level=l) for l, k, g in (("flight", ["flight", "picture"], q), ("cell 0.05 deg", ["cell_lon", "cell_lat"], W))]
  u = a[a.picture == "cannot be judged"]; o = pd.concat(x + [u.groupby("flight").size().rename("buildings").reset_index().assign(level="flight", picture="cannot be judged")]).sort_values(["level", "flight", "picture"], ascending=[False, True, True], kind="stable")
  o[["level", "flight", "picture", "cell_lon", "cell_lat", "buildings", "share_old_score_above_half", "share_new_score_above_half"]].to_csv(RES + "summary.csv", index=False)
  print("pictures", a.picture.value_counts().to_dict(), "| cannot be judged, share of those above .5: old", round(float((u.score > .5).sum() / ((u.score > .5).sum() + W.old_hi.sum())), 4), "new", round(float((u.new > .5).sum() / ((u.new > .5).sum() + W.gone.sum())), 4)); print(o[o.level == "flight"].drop(columns=["level", "cell_lon", "cell_lat"]).to_string(index=False))
# contact sheets: 200 random of each kind, whole pictures, as even over the flights as their numbers allow
idx = {}; need = {}; pick = {}
for kind, y in (("flagged", W[W.gone]), ("unflagged", W[~W.gone])):
    y = y.sample(frac=1, random_state=0); y["rank"] = y.groupby("flight").cumcount(); pick[kind] = y.sort_values(["rank", "flight"]).head(200).sort_values(["flight", "lat"])
want = set(pd.concat(pick.values()).i); px = {}
for f in sorted(glob.glob(D + "crops3/[rm]*.npz")):
    z = np.load(f); i = z["i"]; k = np.flatnonzero((z["fin"] == 1) & np.isin(i, list(want)))
    if len(k): P = z["px"]; px.update({int(i[j]): P[j] for j in k})
    if len(px) == len(want): break
deg = pq.read_table(D + "data/b.parquet", columns=["deg"])["deg"]
for kind, y in pick.items():
    for part in range(2):
        im = Image.new("RGB", (10 * 200, 10 * 226), "#111111"); dr = ImageDraw.Draw(im)
        for n, u in enumerate(y.iloc[part * 100:part * 100 + 100].itertuples()):
            X, Y = n % 10 * 200, n // 10 * 226; im.paste(Image.fromarray(px[u.i].transpose(1, 2, 0)).resize((196, 196), Image.LANCZOS), (X + 2, Y + 2)); g = shapely.from_wkb(deg[int(u.i)].as_py())
            for poly in shapely.get_parts(g):
                c = shapely.get_coordinates(poly.exterior); dr.line([(X + 2 + 98 + (v - u.lon) * MX(u.lat) * 4.9, Y + 2 + 98 - (e - u.lat) * MY * 4.9) for v, e in c], fill="#ffd400", width=1)
            dr.text((X + 4, Y + 200), f"{u.id[:8]}  new {u.new:.2f} old {u.score:.2f}", fill="white"); dr.text((X + 4, Y + 211), f"{u.flight}", fill="#aaaaaa")
        im.save(RES + f"sheet_{kind}_{part + 1}.jpg", quality=88)
if PART: print("sheets", {k: v.flight.value_counts().to_dict() for k, v in pick.items()}); raise SystemExit
print("sheets", {k: v.flight.value_counts().to_dict() for k, v in pick.items()})
