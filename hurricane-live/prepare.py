"""Collect what the live demo needs for each town, from files already on this laptop. CPU only; run once (live.sh does it when the folder is missing).
Reads coast-damage (never writes there). Writes /opt/hurricane-live/towns/KEY/: town.json, squares.npz, map-a.jpg, map-b.jpg (a = August, b = after)
and sq/N-a.jpg, sq/N-b.jpg. No saved score is copied: the page must get its scores from the live run."""
import os, sys, json, glob, shutil
import numpy as np, pandas as pd, pyarrow.parquet as pq, pyarrow.compute as pc, shapely
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

C = "/opt/coast-damage/data/"; CROPS = "/opt/coast-damage/crops3/"; COAST = os.environ.get("HL_COAST", "/mnt/c/HeavyNemo Project/coast-damage")
OUT = os.environ.get("HL_DATA", "/opt/hurricane-live") + "/towns"; NOAA = "https://noaa-eri-pds.s3.amazonaws.com/"
MY = 110900.0; MX = lambda lat: 111320 * np.cos(np.radians(lat))
# A town here is every building within this distance of this point. The points are ours, not official boundaries.
TOWNS = [("keaton", "Keaton Beach", 29.8180, -83.5880, 1500), ("horseshoe", "Horseshoe Beach", 29.4408, -83.2876, 1000), ("steinhatchee", "Steinhatchee", 29.6713, -83.3876, 800),
         ("suwannee", "Suwannee", 29.3289, -83.1462, 800), ("cedarkey", "Cedar Key", 29.1386, -83.0351, 1000), ("dekle", "Dekle Beach", 29.8497, -83.6193, 1000)]
day = lambda f: f"{f[:4]}-{f[4:6]}-{f[6:8]}"
far = lambda q, la, lo: np.hypot((q.lat - la) * MY, (q.lon - lo) * MX(la))

a = pd.read_parquet(C + "aug.parquet"); a = a[a.aug == "whole"].reset_index(drop=True)              # whole, readable picture in both months
z = np.load(C + "aug.npz"); assert (z["id"] == a.id.values).all(); AUG = z["px"]
b = pq.read_table(C + "b.parquet", columns=["i", "id", "lon", "lat", "area", "deg"], filters=[("lat", ">", 29.0), ("lat", "<", 30.0), ("lon", ">", -83.8), ("lon", "<", -82.9)]).to_pandas()
a = a.merge(b[["i", "id", "deg"]], on="id", how="left"); assert a.i.notna().all() and (z["id"] == a.id.values).all()
pick = [np.flatnonzero(far(a, la, lo) < r) for _, _, la, lo, r in TOWNS]; want = set(a.i.values[np.concatenate(pick)].tolist()); after = {}

def read(f):
    w = np.load(f); i = w["i"]; k = np.flatnonzero((w["fin"] > 0) & np.isin(i, list(want)))
    if len(k):
        px = w["px"]
        for j in k: after[int(i[j])] = px[j]
with ThreadPoolExecutor(8) as ex: list(ex.map(read, sorted(glob.glob(CROPS + "[rm]*.npz"))))
assert set(after) == want, len(want - set(after))

lab = pd.read_csv(COAST + "/handoff/labels/labels.csv"); t4 = set(lab[lab.set == "sample4"].id)
used = lab[~lab.set.isin(["sample4", "horseshoe"]) & ~lab.id.isin(t4) & ((lab.label != "U") | lab.august.isin(["B", "N"]))].drop_duplicates("id")     # the rows change.py trains on
s = pq.read_table(C + "segment.parquet", columns=["subtype", "class", "name", "bbox", "wkb"]); bb = s["bbox"].combine_chunks(); x0, y0 = bb.field("xmin").to_numpy(), bb.field("ymin").to_numpy()

os.makedirs(OUT, exist_ok=True); index = []
for (key, name, la, lo, r), k in zip(TOWNS, pick):
    k = k[np.argsort(a.lon.values[k])]; T = a.iloc[k].reset_index(drop=True); n = len(T);          # west to east: aug.parquet is sorted by old scores
    d = f"{OUT}/{key}"; tmp = d + ".new"; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp + "/sq")
    pa_ = AUG[k]; pb = np.stack([after[int(i)] for i in T.i]); X = lambda q: (q - lo) * MX(la); Y = lambda q: (la - q) * MY
    g = shapely.from_wkb(T.deg.values); ext = [float(X(T.lon.min()) - 60), float(Y(T.lat.max()) - 60), float(X(T.lon.max()) + 60), float(Y(T.lat.min()) + 60)]
    def pts(q, cx=0.0, cy=0.0, w=MX(la)): q = max(shapely.get_parts(q), key=lambda v: v.area); return " ".join(f"{(p[0] - lo) * w - cx:.1f},{(la - p[1]) * MY - cy:.1f}" for p in np.asarray(q.exterior.coords))
    B = []
    for j, t in enumerate(T.itertuples()):
        near = " ".join(f"{(p[0] - t.lon) * MX(t.lat) + 20:.1f},{(t.lat - p[1]) * MY + 20:.1f}" for p in np.asarray(max(shapely.get_parts(g[j]), key=lambda v: v.area).exterior.coords))      # in the 40 m square
        B.append(dict(id=t.id, x=round(float(X(t.lon)), 1), y=round(float(Y(t.lat)), 1), road=t.road if isinstance(t.road, str) and t.road else None, area=round(t.area_m2), p=pts(g[j]), q=near, lon=t.lon, lat=t.lat,
                      a=day(t.aug_flight), b=day(t.flight), ua=f"{NOAA}2024_Hurricane_Debby/{t.aug_flight}_RGB/{t.aug_tile}", ub=f"{NOAA}2024_Hurricane_Helene/{t.flight}_RGB/{t.tile}"))
    pm = max(.4, max(ext[2] - ext[0], ext[3] - ext[1]) / 5000); W, H = int((ext[2] - ext[0]) / pm), int((ext[3] - ext[1]) / pm); q = round(40 / pm)
    for tag, px in (("a", pa_), ("b", pb)):
        im = Image.new("RGB", (W, H), (27, 36, 34))
        for j in range(n):
            t = Image.fromarray(px[j].transpose(1, 2, 0)); im.paste(t.resize((q, q), Image.LANCZOS), (round((B[j]["x"] - 20 - ext[0]) / pm), round((B[j]["y"] - 20 - ext[1]) / pm)))
            t.save(f"{tmp}/sq/{j}-{tag}.jpg", quality=90)
        im.save(f"{tmp}/map-{tag}.jpg", quality=84)
    m = np.flatnonzero((np.abs(x0 - lo) < .04) & (np.abs(y0 - la) < .04)); R = []
    for t in s.take(m).to_pylist():
        if t["subtype"] != "road": continue
        c = shapely.clip_by_rect(shapely.from_wkb(t["wkb"]), lo + ext[0] / MX(la), la - ext[3] / MY, lo + ext[2] / MX(la), la - ext[1] / MY)
        for l in shapely.get_parts(c):
            if l.geom_type == "LineString" and l.length: R.append("M" + "L".join(f"{X(p[0]):.0f} {Y(p[1]):.0f}" for p in shapely.get_coordinates(l)))
    on = int((far(b, la, lo) < r).sum()); L = int(T.id.isin(used.id).sum())
    json.dump(dict(key=key, name=name, lat=la, lon=lo, radius=r, n=n, on_map=on, labels=L, ext=[round(v, 1) for v in ext], roads=R, b=B), open(tmp + "/town.json", "w"), separators=(",", ":"))
    np.savez(tmp + "/squares.npz", august=pa_, after=pb, lon=T.lon.values, lat=T.lat.values, deg=np.array(T.deg.tolist(), dtype=object))
    shutil.rmtree(d, ignore_errors=True); os.rename(tmp, d); index.append(dict(key=key, name=name, n=n, on_map=on, labels=L, lat=la, lon=lo, radius=r, days=sorted({v["b"] for v in B}), august=sorted({v["a"] for v in B})))
    print(name, n, "of", on, "| labels used in training", L, "| roads", len(R), "| map", W, H, "| after", T.flight.value_counts().to_dict(), flush=True)
json.dump(index, open(OUT + "/index.json", "w"), indent=1)
