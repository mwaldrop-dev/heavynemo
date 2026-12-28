"""Do cuGeo and GEOS give the same answers?"""
import numpy as np
D = __import__("coast").D + "data/"; L = lambda n: [v for v in np.load(D + n).values()]
a, b = L("cpu_tiles.npz"), L("gpu_tiles.npz"); k = lambda x: x[0].astype(np.int64) * 10_000_000 + x[1]
print("tiles: GEOS", len(a[0]), "cuGeo", len(b[0]), "only GEOS", len(np.setdiff1d(k(a), k(b))), "only cuGeo", len(np.setdiff1d(k(b), k(a))))
a, b = L("cpu_roads.npz"), L("gpu_roads.npz")               # GEOS keeps every tie, cuGeo's SQL gives one road per building
print("roads: GEOS pairs with ties", len(a[0]), "cuGeo", len(b[0]), "; cuGeo's pick is one of GEOS's nearest", np.isin(k(b), k(a)).sum())
u, i = np.unique(a[0], return_index=True); da = a[2][i]; c, i, j = np.intersect1d(u, b[0], return_indices=True)
print("buildings with a road within 250 m: GEOS", len(u), "cuGeo", len(b[0]), "both", len(c), "; largest distance difference m", np.abs(da[i] - b[2][j]).max())
