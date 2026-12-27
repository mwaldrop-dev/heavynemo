"""Check the "Data sources" view: the counts against HeavyDB and the files, and that page, file and DATA-SOURCES.md agree.

Usage: check_sources.py [PORT]
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

import pyarrow.parquet as pq

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from tiles import connect                                # noqa: E402

PORT, bad = sys.argv[1] if len(sys.argv) > 1 else "8770", 0


def get(p):
    return urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}").read().decode("utf-8")


def ok(name, test):
    global bad
    bad += not test
    print(f"  {'ok ' if test else 'BAD'} {name}")


def md_text():
    return (HERE.parent / "DATA-SOURCES.md").read_text(encoding="utf-8")


s = json.loads(get("/sources"))
by = {d["name"]: d for d in s["data"]}
db, big = connect("imagery"), connect("heavyai")
n = lambda d, t: f"{d.scalar(f'SELECT COUNT(*) FROM {t}'):,}"
ok("squares", f"into {n(db, 'demo_tiles')} squares" in by["Satellite picture"]["Used"])
ok("buildings used", by["Building outlines"]["Used"].startswith(n(db, "demo_buildings") + " ") and n(big, "b9634452") in by["Building outlines"]["Used"])
ok("neighborhoods", by["Neighborhood outlines"]["Used"].startswith(n(big, "z9634452") + " "))
ok("land use shares", any(n(db, "demo_known") in a for a, _ in s["made"]))
for name, f in (("Land use outlines", "land_use"), ("Infrastructure (test only)", "infrastructure")):
    c = f"{pq.ParquetFile(HERE.parent / 'use-cases' / 'overture' / f'{f}.parquet').metadata.num_rows:,}"
    ok(f"{f} rows", by[name]["Downloaded"].startswith(c + " ") and f"all {c} rows" in by[name]["Where the rows come from"])
split = [int(x.replace(",", "")) for x in re.findall(r"\): ([\d,]+)", by["Building outlines"]["Where the rows come from"])]
ok("buildings by source add up", len(split) == 3 and sum(split) == big.scalar("SELECT COUNT(*) FROM b9634452"))
ok("nothing left as a maybe", "may be included" not in md_text() and "If included" not in md_text())
ok("every source is complete", all(d.get(k) for d in s["data"] for k in ("Publisher", "Dataset", "Date", "Area", "Downloaded", "Used", "Used for", "License", "Credit", "link")))
md = md_text()
ok("DATA-SOURCES.md says the same", all(str(v) in md for d in [*s["data"], s["model"]] for v in d.values()) and all(x in md for r in [*s["made"], *s["software"]] for x in r) and all(x in md for x in s["notes"]))
page = get("/")
ok("credits beside the map", all(x in page for x in ("Contains modified Copernicus Sentinel data 2026", "OpenStreetMap contributors, Overture Maps Foundation, Microsoft, Esri Community Maps contributors (ODbL, CC BY 4.0)")))
ok("lead message and its limits", all(x in page for x in ("Use the parts you need. Bring your own database.", "only database we have tried", "developer preview", "needs integration work", "Not used in this demo.")))
f, a, sp = json.loads((HERE / "facts.json").read_text(encoding="utf-8")), json.loads(get("/about")), json.loads((HERE / "speed-facts.json").read_text())["runs"]
r = [v["plain"] / v["cugeo"] for v in sp.values()]
big1 = sp["buffer-9634452"]
ok("measured numbers in the parts view", all(x in page for x in (f"in {big1['cugeo']:.1f} s.", f"took {int(big1['plain'] // 60)} min {int(big1['plain'] % 60)} s", f"{min(r):.1f} to {max(r):.1f} times", f"{a['tiles']:,} squares in {a['embed_s']} s", f"those {a['embed_s']} s")))
ok("links to NVIDIA, with the notice beside them", page.count("Independent prototype. Not made or endorsed by NVIDIA. HeavyDB, cuGeo and GeoNeMo are NVIDIA open-source projects.") == 2 and all(f'href="https://{x}' in page for x in ("developer.nvidia.com/blog/nvidia-space-computing-platform-expands-computing-in-orbit-and-accelerates-geospatial-agents/", "blogs.nvidia.com/blog/geonemo-open-toolkit/", "www.nvidia.com/en-us/edge-computing/space-computing/", "github.com/NVIDIA/geonemo", "github.com/NVIDIA/cugeo")))
ok("companies only in the attributed line", "In NVIDIA's December 2026 posts, Esri is co-engineering accelerated geospatial and GeoAI systems with NVIDIA, and Planet and Wherobots are exploring GeoNeMo. None of them is involved in this demo." in page and page.count("Planet") == page.count("Wherobots") == 1 and page.count("Esri") == 2)
ok("no promise we cannot keep", not re.search(r"plug.and.play|drop.in|any database|all databases|for free", page, re.I))
code = page + "".join(get("/" + f) for f in ("how.js", "cases.js", "speed.js", "sources.js", "theme.css", "how.css", "cases.css", "speed.css"))
ok("nothing loaded from elsewhere", not re.search(r"""(src=|url\(|fetch\(|@import)\s*["'`]?(https?:)?//""", code))
ok("no bridge records", "bridge" not in json.dumps(s).lower() and "bridge" not in md.lower())
db.close(), big.close()
print("all good" if not bad else f"{bad} BAD")
sys.exit(bool(bad))
