"""Write sources.json (the page's "Data sources" view) and ../DATA-SOURCES.md. Counts come from the files and from HeavyDB, not from memory.

Usage: sources.py SAFE_DIR CLAY_CHECKPOINT OVERTURE_REGION_DIR   (HeavyDB on port 6294 must be running)
Entered by hand: the building and division counts by source (MAIN, ESRI_NAMES), licenses, credits and links (checked on the publishers' pages on 26 December 2026), download hosts, and the sizes in FETCHED.
"""
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import shapely

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from tiles import connect, rows                          # noqa: E402

CHECKED = "26 December 2026"
RELEASE = "2026-12-16.0"
FETCHED = "716 MB in 18 files"                           # printed by GeoNeMo's fetch-scenes.py
CLAY_SHA = "21432069250b9b3f9a65ffd0071c5ad56b793247285ab0604edf7f531d4798d0"   # recorded in GeoNeMo's third-party-provenance.md
OSM = "© OpenStreetMap contributors, Overture Maps Foundation"
ODBL = "Open Database License (ODbL)"
HOST = "Overture's public storage, s3://overturemaps-us-west-2"

safe, clay, region = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
use = HERE.parent / "use-cases"
n, mb = lambda v: f"{v:,}", lambda p: f"{p.stat().st_size / 1e6:,.0f} MB"

meta = (safe / "MTD_MSIL2A.xml").read_text()
tag = lambda k: re.search(rf"<{k}[^>]*>([^<]*)", meta)[1]
bands = sorted({re.search(r"_(B\w\w)_", p.name)[1] for p in safe.rglob("IMG_DATA/*/*.jp2")})
assert len(bands) == 10 and tag("PRODUCT_URI") == safe.name

h = hashlib.sha256()
with open(clay, "rb") as f:
    while b := f.read(1 << 24):
        h.update(b)
assert h.hexdigest() == CLAY_SHA, "the checkpoint is not the one GeoNeMo records"


def inside(path):
    """The rows' own record of where they came from."""
    c = collections.Counter()
    for s in pq.read_table(path, columns=["sources"])["sources"].to_pylist():
        c[" + ".join(sorted({f"{x['dataset']} ({x['license']})" for x in s}))] += 1
    return c


def told(c):
    return "; ".join(f"{k}: {'all ' if len(c) == 1 else ''}{n(v)} rows" for k, v in c.most_common()) + ". Counted in the rows' own \"sources\" column."


build, div = region / "buildings.parquet", region / "divisions.parquet"
land, infra = use / "overture" / "land_use.parquet", use / "overture" / "infrastructure.parquet"
count = lambda p: pq.ParquetFile(p).metadata.num_rows
for p in (build, div):
    assert "sources" not in pq.ParquetFile(p).schema_arrow.names
known = json.loads((use / "known_sites.json").read_text(encoding="utf-8"))
ids = {i for p in (land, infra) for i in pq.read_table(p, columns=["id"])["id"].to_pylist()}
areas = int(np.isin(shapely.get_type_id(shapely.from_wkb(pq.read_table(land, columns=["geometry"])["geometry"].to_numpy(zero_copy_only=False))), (3, 6)).sum())   # as in use-cases/outlines.py
named = [s for s in known if s["id"]]
assert all(s["id"] in ids for s in named)

db, big = connect("imagery"), connect("heavyai")
rowcount = {t: db.scalar(f"SELECT COUNT(*) FROM {t}") for t in ("demo_tiles", "demo_buildings", "demo_use_cases", "demo_known")}
west, east, south, north = (c[0] for c in rows(db.sql("SELECT MIN(lon), MAX(lon), MIN(lat), MAX(lat) FROM demo_tiles")))
zones, all_buildings = big.scalar("SELECT COUNT(*) FROM z9634452"), big.scalar("SELECT COUNT(*) FROM b9634452")
assert all_buildings == count(build)
db.close(), big.close()

WIDE = "75.6 to 71.8° W, 38.9 to 42.1° N: about Philadelphia to Hartford"
NEAR = "75.05 to 73.65° W, 40.50 to 41.60° N: around the satellite picture"
# Counted by dataset in Overture's public storage on 26 December 2026, for the same release and box; our download did not keep the "sources" column.
MAIN = {"OpenStreetMap (ODbL-1.0)": 6_307_523, "Microsoft ML Buildings (ODbL-1.0)": 2_887_674, "Esri Community Maps (CC-BY-4.0)": 439_255}
ESRI_NAMES = 9                                           # division areas with some name translations from Esri Community Maps
assert sum(MAIN.values()) == count(build)
APART = "Counted in Overture's public storage for the same release and area, with the same total as our file, because our download did not keep the \"sources\" column."
B_FROM = "Main source of each building: " + "; ".join(f"{k}: {n(v)}" for k, v in MAIN.items()) + ". " + APART + " Overture's height values, which have further sources, were not kept here."
D_FROM = f"OpenStreetMap (ODbL-1.0): main source of all {n(count(div))} rows. {ESRI_NAMES} of them also carry some name translations from Esri Community Maps (CC-BY-4.0); names are not shown here. " + APART
data = [
    {"name": "Satellite picture", "Publisher": "European Union, Copernicus programme (Sentinel-2 satellites)", "Dataset": f"Sentinel-2 Level-2A, one scene: {safe.name}",
     "Date": f"Taken 20 November 2026, {tag('PRODUCT_START_TIME')[11:16]} UTC by {tag('SPACECRAFT_NAME')}; processing baseline {tag('PROCESSING_BASELINE')}",
     "Area": f"Tile 18TWL. Our squares have their centers from {-west:.2f} to {-east:.2f}° W and {south:.2f} to {north:.2f}° N",
     "Downloaded": f"{FETCHED}, from the public Sentinel-2 archive on Google Cloud Storage (gcp-public-data-sentinel-2)",
     "Used": f"All ten bands we downloaded ({', '.join(bands)}), cut into {n(rowcount['demo_tiles'])} squares", "Used for": "The picture on the page, and the fingerprints that are compared",
     "License": "Copernicus Sentinel data licence: free to copy, share and adapt with credit; no warranty", "Credit": "Contains modified Copernicus Sentinel data 2026", "link": "https://ads.atmosphere.copernicus.eu/licences/ec-sentinel"},
    {"name": "Building outlines", "Publisher": "Overture Maps Foundation", "Dataset": "Overture Maps, buildings theme, type building", "Date": f"Release {RELEASE}", "Area": WIDE,
     "Downloaded": f"{n(count(build))} rows, {mb(build)}, from {HOST}", "Used": f"{n(rowcount['demo_buildings'])} buildings in and around the picture for the searches; all {n(all_buildings)} for the speed test",
     "Used for": "Counting buildings inside and within 500 m of the matches, and the speed test",
     "Where the rows come from": B_FROM,
     "License": ODBL + "; the Esri Community Maps rows CC BY 4.0", "Credit": f"{OSM}. Microsoft buildings: Licensed by Microsoft under the Open Database License. Esri Community Maps contributors", "link": "https://docs.overturemaps.org/attribution"},
    {"name": "Land use outlines", "Publisher": "Overture Maps Foundation", "Dataset": "Overture Maps, base theme, type land_use", "Date": f"Release {RELEASE}", "Area": NEAR,
     "Downloaded": f"{n(count(land))} rows, {mb(land)}, from {HOST}", "Used": f"The {n(areas)} rows that are areas, not lines or points, to work out how much of each of the {n(rowcount['demo_tiles'])} squares each kind covers",
     "Used for": "\"On the map\" or \"Not on this map: check\", the site names in the review lists, and the known sites of all four questions", "Where the rows come from": told(inside(land)),
     "License": ODBL, "Credit": f"{OSM}. Available under the Open Database License.", "link": "https://docs.overturemaps.org/attribution"},
    {"name": "Neighborhood outlines", "Publisher": "Overture Maps Foundation", "Dataset": "Overture Maps, divisions theme, type division_area", "Date": f"Release {RELEASE}", "Area": WIDE,
     "Downloaded": f"{n(count(div))} rows, {div.stat().st_size / 1e6:.1f} MB, from {HOST}", "Used": f"{n(zones)} neighborhood shapes at the largest size, fewer at the smaller ones", "Used for": "Only the speed test's second job, cutting buildings to neighborhoods. Names are not shown",
     "Where the rows come from": D_FROM,
     "License": ODBL, "Credit": f"{OSM}. Esri Community Maps contributors", "link": "https://docs.overturemaps.org/attribution"},
    {"name": "Infrastructure (test only)", "Publisher": "Overture Maps Foundation", "Dataset": "Overture Maps, base theme, type infrastructure", "Date": f"Release {RELEASE}", "Area": NEAR,
     "Downloaded": f"{n(count(infra))} rows, {mb(infra)}, from {HOST}", "Used": "Known airports, power plants, storage tanks and highway junctions",
     "Used for": "Only the test that chose the four questions. These kinds were left out, and the demo does not read this file", "Where the rows come from": told(inside(infra)),
     "License": ODBL, "Credit": f"{OSM}. Available under the Open Database License.", "link": "https://docs.overturemaps.org/attribution"},
]
made = [
    ["Background picture", "from the satellite scene's red, green and blue bands"],
    [f"{n(rowcount['demo_tiles'])} fingerprints of 1,024 numbers", "from the satellite scene, with the Clay model; then adjusted by our own code"],
    [f"{rowcount['demo_use_cases']} averaged fingerprints", "one per question, each from ten known sites' squares"],
    [f"Land use share of every square ({n(rowcount['demo_known'])} rows)", "from the land use outlines; made from ODbL data"],
    [f"List of {n(len(known))} known sites of 13 kinds", f"from the land use and infrastructure outlines; made from ODbL data. {n(len(named))} are single map entries, {n(len(known) - len(named))} are groups of tanks or junctions that we worked out"],
    ["6 example spots and 40 test places", "names and positions typed in by us"],
]
assert len({s["kind"] for s in known}) == 13
model = {"name": "Clay v1.5", "Publisher": "Clay project", "Used for": "Turning each square into 1,024 numbers, once, beforehand. It does not run on a click", "File": f"clay-v1.5.ckpt, {clay.stat().st_size / 1e9:.2f} GB, from Hugging Face",
         "Checked": "Our file's SHA-256 is the one GeoNeMo records for this version, 21432069…98d0", "License": "Apache 2.0, code and trained weights", "link": "https://huggingface.co/made-with-clay/Clay"}
software = [["HeavyDB", "Apache 2.0, © NVIDIA CORPORATION & AFFILIATES", "https://github.com/heavyai/heavydb"], ["cuGeo", "Apache 2.0, © NVIDIA CORPORATION & AFFILIATES", "https://github.com/NVIDIA/cuGeo"],
            ["GeoNeMo", "Apache 2.0, © NVIDIA CORPORATION & AFFILIATES", "https://github.com/NVIDIA/GeoNeMo"], ["cuGeo functions in HeavyDB", "build on public pull request 1115 by mflaxman10, with local changes", "https://github.com/heavyai/heavydb/pull/1115"]]
notes = [f"Licenses and credits were checked on the publishers' pages on {CHECKED}. This is not legal advice.",
         "Anyone who shares data made from the Open Database License sources should read that license's own terms: opendatacommons.org/licenses/odbl.",
         "The page loads nothing from the internet: no map tiles, no web fonts, no place name service."]
S = {"data": data, "made": made, "model": model, "software": software, "notes": notes}
(HERE / "sources.json").write_text(json.dumps(S, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def table(d):
    return "\n".join(["| | |", "|---|---|"] + [f"| {k} | {v} |" for k, v in d.items() if k not in ("name", "link")] + [f"| Publisher's page | {d['link']} |"])


md = ["# Data sources", "", "Made by `demo/sources.py` from the files and the database; the demo's \"Data sources\" view shows the same list.", "", *[f"- {x}" for x in notes], "", "## Data", ""]
for d in data:
    md += [f"### {d['name']}", "", table(d), ""]
md += ["## Made by us from these", "", "| What | From |", "|---|---|", *[f"| {a} | {b} |" for a, b in made], "", "## Model", "", f"### {model['name']}", "", table(model), "", "## Software", "",
       "| Name | License or credit | Page |", "|---|---|---|", *[f"| {a} | {b} | {c} |" for a, b, c in software], ""]
(HERE.parent / "DATA-SOURCES.md").write_text("\n".join(md), encoding="utf-8")
print("sources.json and DATA-SOURCES.md written:", len(data), "data sets")
