"""The Overture land use outlines and the bridge records, ready for use. Data: overture/, bridges/ (see SOURCES.md)."""
import json
import math
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import pyproj
import shapely

HERE = Path(__file__).resolve().parent
LEAST = 0.01                                             # an outline counts from 1% of a square (1.6 hectares)
AGREE = 100.0                                            # metres a bridge's two recorded positions may be apart
# What counts as the same kind on the map: (subtype, class), None = every class.
KINDS = {"quarry": [("resource_extraction", "quarry")], "industrial": [("developed", "industrial"), ("developed", "works")],
         "farmland": [("agriculture", None), ("horticulture", "orchard"), ("horticulture", "vineyard"), ("horticulture", "plant_nursery")],
         "golf_course": [("golf", None)]}


def land_use(epsg):
    """(subtype, class, name, shapes in metres) of every land use area."""
    t = pq.read_table(HERE / "overture" / "land_use.parquet")
    g = shapely.from_wkb(t["geometry"].to_numpy(zero_copy_only=False))
    area = np.isin(shapely.get_type_id(g), (3, 6))
    tr = pyproj.Transformer.from_crs(4326, epsg, always_xy=True)
    g = shapely.make_valid(shapely.transform(g[area], lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1]))))
    col = lambda v: np.array(v, dtype=object)[area]      # noqa: E731
    return col(t["subtype"].to_pylist()), col(t["class"].to_pylist()), col([(n or {}).get("primary") or "" for n in t["names"].to_pylist()]), g


def of_kind(kind, sub, cls):
    m = np.zeros(len(sub), bool)
    for s, c in KINDS[kind]:
        m |= (sub == s) & ((cls == c) if c else True)
    return m


def coverage(squares, shapes):
    """Share of each square covered by the shapes together, and for each square the index of the shape covering most (-1: none)."""
    q, s = shapely.STRtree(shapes).query(squares, predicate="intersects")
    part = shapely.intersection(squares[q], shapes[s])
    a, share, best = shapely.area(part), np.zeros(len(squares)), np.full(len(squares), -1)
    o = np.lexsort((-a, q))
    first = o[np.r_[True, q[o][1:] != q[o][:-1]]] if len(o) else o
    best[q[first]] = s[first]
    for i, ps in zip(q[first], np.split(part[o], np.flatnonzero(np.diff(q[o])) + 1)) if len(o) else ():
        share[i] = shapely.area(ps[0] if len(ps) == 1 else shapely.union_all(ps))
    return share / shapely.area(squares), best


def own_position(b):
    """Latitude and longitude from the record's own degrees, minutes and seconds (items 16 and 17), or None."""
    out = []
    for text, n in ((b["LAT_016"], 8), (b["LONG_017"], 9)):
        s = str(text or "").strip().zfill(n)
        if not s.isdigit() or int(s) == 0 or int(s[n - 6:n - 4]) > 59 or int(s[n - 4:]) >= 6000:
            return None
        out.append(int(s[:n - 6]) + int(s[n - 6:n - 4]) / 60 + int(s[n - 4:]) / 360000)
    return out[0], -out[1]


def bridges(epsg):
    """The bridges whose two positions agree, as a list of dicts with x and y in metres, and how many were left out."""
    rows = json.loads((HERE / "bridges" / "bridges.json").read_text())
    tr, keep = pyproj.Transformer.from_crs(4326, epsg, always_xy=True), []
    for b in rows:
        own, d = own_position(b), str(b["DATE_OF_INSPECT_090"] or "").strip().zfill(4)
        if own is None:
            continue
        x, y = tr.transform(b["LONGDD"], b["LATDD"])
        u, v = tr.transform(own[1], own[0])
        if math.hypot(x - u, y - v) > AGREE:
            continue
        ok = d.isdigit() and 1 <= int(d[:2]) <= 12 and int(d[2:]) <= 25          # MMYY; the data is of June 2025
        keep.append({"x": x, "y": y, "state": b["STATE_CODE_001"], "number": b["STRUCTURE_NUMBER_008"].strip(), "carries": (b["FACILITY_CARRIED_007"] or "").strip(" '"),
                     "crosses": (b["FEATURES_DESC_006A"] or "").strip(" '"), "condition": b["BRIDGE_CONDITION"], "built": b["YEAR_BUILT_027"] or 0,
                     "inspected": 2000 * 100 + int(d[2:]) * 100 + int(d[:2]) if ok else 0, "traffic": b["ADT_029"] or 0})
    return keep, len(rows) - len(keep), len(rows)
