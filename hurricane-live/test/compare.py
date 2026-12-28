"""Claude's calls of saved runs beside the labels made earlier. compare.py SHEET.jpg RUN [RUN...]   SHEET: the photo pairs where call and label differ, and those without a label."""
import sys, json, pandas as pd; from PIL import Image, ImageDraw
D = "/opt/hurricane-live"; L = "/mnt/c/HeavyNemo Project/coast-damage/handoff/labels/"
a = pd.read_csv(L + "labels.csv", keep_default_na=False).set_index("id"); r = pd.read_csv(L + "leads-read.csv", keep_default_na=False).set_index("id")
# what the checker should answer for each label: a vehicle, dock or shade, or nothing there in August, is "unclear" in its instructions
want = dict(G="gone", M="gone", gone="gone", E="gone", D="standing", S="standing", B="unclear", V="unclear", U="unclear"); rows = []; tot = {}
for run in sys.argv[2:]:
    E = json.load(open(f"{D}/runs/{run}.json")); key = run.split("-")[-1]; T = json.load(open(f"{D}/towns/{key}/town.json")); S = {i: v for e in E if e["t"] == "scores" for i, *v in e["items"]}; q = next(e for e in E if e["t"] == "queue")["items"]
    C = {e["i"]: e for e in E if e["t"] == "check"}; one = lambda t: next((e for e in E if e["t"] == t), {}); print(f"\n== {run}")
    for i in q:
        b = T["b"][i]; c = C.get(i); src, lab, w = "none", "", None
        if b["id"] in r.index: src, lab = "leads-read", r.label[b["id"]]; w = want[lab]
        elif b["id"] in a.index:
            x = a.loc[b["id"]]; src, lab = "labels/" + x.set + (" trained" if str(x.test_only) == "0" else ""), f"{x.label}/{x.august}"; w = {"S": "standing", "U": "unclear"}.get(x.label, "gone" if x.august == "B" else "unclear")
        v = "FAILED" if not c else "no label" if w is None else "agree" if w == c["call"] else "DIFFERS"; tot[v] = tot.get(v, 0) + 1
        print(f"{i+1:4d} {b['id'][:8]} rank {S[i][2]:.2f} | Claude {c and c['call']} {c and c['seconds']} s | label {lab or '-'} ({src}) | {v} | {c and c['why']}")
        if v != "agree": rows.append((key, i, b, c and c["call"], lab))
    ck = [e["seconds"] for e in C.values()]; g = one("gpu")
    print(f"checks {min(ck)} to {max(ck)} s, mean {sum(ck)/len(ck):.1f} | step {one('checked').get('seconds')} s | brief {one('brief').get('seconds')} s | refused {[e['why'] for e in E if e['t']=='brief_refused']} | whole {one('done').get('seconds')} s | {g.get('max_mib')} MiB {g.get('max_c')} C clean {g.get('clean')}")
    print("brief:", one("brief").get("text") or one("brief_failed").get("why"))
print("\ntotal", tot)
if rows:
    W = Image.new("RGB", (4 * 330, (len(rows) + 1) // 2 * 355), "white"); d = ImageDraw.Draw(W)
    for k, (key, i, b, c, lab) in enumerate(rows):
        x, y = k % 2 * 660, k // 2 * 355; d.text((x + 4, y + 2), f"{key} building {i+1}  Claude: {c}  label: {lab or 'none'}", fill="black")
        for j, s in enumerate("ab"):
            im = Image.open(f"{D}/towns/{key}/sq/{i}-{s}.jpg").resize((325, 325), Image.LANCZOS); ImageDraw.Draw(im).line([tuple(325 / 40 * float(v) for v in p.split(",")) for p in b["q"].split()], fill=(255, 225, 77)); W.paste(im, (x + j * 330, y + 18))
    W.save(sys.argv[1])