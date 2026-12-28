"""Press Start for one town through the page's own address, follow the run to its end, and print the times and how close the live scores are
to the coast run's saved ones. run_town.py TOWN [again]   ("again": also press Start a second time during the run, which must be refused)"""
import sys, json, time, urllib.request, urllib.error, numpy as np, pandas as pd
U = "http://127.0.0.1:8780"; key = sys.argv[1]
def get(p, d=None):
    r = urllib.request.Request(U + p, json.dumps(d).encode() if d is not None else None, {"Content-Type": "application/json"})
    try: return urllib.request.urlopen(r, timeout=60).status, json.load(urllib.request.urlopen(r, timeout=60)) if d is None else None
    except urllib.error.HTTPError as e: return e.code, json.load(e)
def post(p, d):
    try: q = urllib.request.urlopen(urllib.request.Request(U + p, json.dumps(d).encode(), {"Content-Type": "application/json"}), timeout=60); return q.status, json.load(q)
    except urllib.error.HTTPError as e: return e.code, json.load(e)
c, d = post("/api/start", dict(town=key)); assert c == 200, d; run = d["run"]
if "again" in sys.argv: print("second Start during the run:", *post("/api/start", dict(town=key)))
E, n = [], 0
while True:
    c, d = get(f"/api/events?run={run}&since={n}"); E += d["events"]; n = d["next"]
    if d["over"] and not d["events"]: break
one = lambda t: next((e for e in E if e["t"] == t), None); S = {i: v for e in E if e["t"] == "scores" for i, *v in e["items"]}
T = get("/api/town/" + key)[1]; s = pd.read_parquet("/mnt/c/HeavyNemo Project/coast-damage/results/change.parquet").set_index("id"); w = s.loc[[b["id"] for b in T["b"]]]
L = np.array([S[i] for i in range(T["n"])]); V = w[["pa", "pb", "product"]].values; D = np.abs(L - V)
sc, fi, q, g = one("scored"), one("filed_all"), one("queue"), one("gpu")
print(json.dumps(dict(run=run, buildings=T["n"], first_dots_s=one("scores")["s"], batches=sum(e["t"] == "scores" for e in E), score_s=sc["seconds"], read_s=sc["read"], per_s=round(T["n"] / sc["seconds"], 1), file_s=fi["seconds"], filed=fi["n"], file_failed=fi["failed"], read_back_s=one("counts")["seconds"],
    listed=q["listed"], for_a_person_or_checked=len(q["items"]), connected=q["connected"], checks=[(e["call"], e["seconds"]) for e in E if e["t"] == "check"], check_failed=[e["why"] for e in E if e["t"] == "check_failed"][:3], total=one("counts")["total"], brief=(one("brief") or one("brief_skipped") or one("brief_failed")), whole_s=one("done")["seconds"], ok=one("done")["ok"], gpu=g)))
print("against the saved scores: largest difference after %.4f, August %.4f, rank %.4f; mean rank difference %.5f; other side of .3: %d of %d" % (*D.max(0), D[:, 2].mean(), ((L[:, 2] > .3) != (V[:, 2] > .3)).sum(), len(L)))
