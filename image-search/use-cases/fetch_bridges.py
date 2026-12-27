"""National Bridge Inventory records inside the scene, from the US DOT's public layer. Usage: fetch_bridges.py OUT_DIR"""
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

URL = "https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/NTAD_National_Bridge_Inventory/FeatureServer/0"
BOX = "-75.0,40.56,-73.72,41.54"


def get(path, **q):
    with urllib.request.urlopen(f"{URL}{path}?{urllib.parse.urlencode({**q, 'f': 'json'})}", timeout=60) as r:
        d = json.load(r)
    if "error" in d:
        raise SystemExit(d["error"])
    return d


out, area = Path(sys.argv[1]), dict(where="1=1", geometry=BOX, geometryType="esriGeometryEnvelope", inSR=4326, spatialRel="esriSpatialRelIntersects")
about = get("")
want = get("/query", **area, returnCountOnly="true")["count"]
key, rows = about["objectIdField"], []
while len(rows) < want:
    d = get("/query", **area, outFields="*", outSR=4326, orderByFields=key, resultOffset=len(rows), resultRecordCount=2000)["features"]
    if not d:
        break
    rows += [{**x["attributes"], "map_x": (x.get("geometry") or {}).get("x"), "map_y": (x.get("geometry") or {}).get("y")} for x in d]
if len(rows) != want or len({r[key] for r in rows}) != want:
    raise SystemExit(f"{len(rows)} of {want} rows")
(out / "bridges.json").write_text(json.dumps(rows))
(out / "layer.json").write_text(json.dumps({k: about.get(k) for k in ("name", "description", "copyrightText", "editingInfo", "fields")}, indent=1))
print(f"{want:,} bridges, {(out / 'bridges.json').stat().st_size / 1e6:.1f} MB; fields: {len(rows[0])}")
