"""Turn one look-alike search into Markdown in GeoNeMo's knowledge format, checked by GeoNeMo's own client library."""
import re
from datetime import UTC, datetime

from geonemo.client import ArtifactDraft, EvidenceRef, Measure, Source

from tiles import PIXEL, boxes, to_lonlat


def build(d, place, metres, e, scene, quality, area):
    """(artifact id, Markdown). Raises ValueError if GeoNeMo's rules refuse it."""
    taken = datetime.strptime(re.search(r"_(\d{8}T\d{6})_", scene)[1], "%Y%m%dT%H%M%S").replace(tzinfo=UTC)
    when = taken.isoformat().replace("+00:00", "Z")
    change = to_lonlat(e.epsg)

    def square(m):
        x0, y0, x1, y1 = boxes(m["row"], m["col"], d["size"], e.ulx, e.uly)
        return [[[round(float(v), 6) for v in change.transform(x, y)] for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))]]

    n, c, km = len(d["matches"]), d["chosen"], d["size"] * PIXEL / 1000
    inside, near = d["inside"], d["nearby"]
    top = ["", "| Rank | Tile | Latitude, longitude | Likeness | Buildings |", "|---|---|---|---|---|"] + [
        f"| {i} | {m['tile']} | {m['lat']}, {m['lon']} | {m['similarity']:.2f} | {m['buildings']:,} |" for i, m in enumerate(d["matches"][:15], 1)]
    first = f"The {n} squares that look most like {place} hold {inside['buildings']:,} buildings, and {near['buildings']:,} are inside or within {metres:g} m."
    draft = ArtifactDraft(
        kind="inference", title=f"Places that look like {place}", summary=first,
        source=Source(name="image-search-agent-tools", version="0.1"), confidence=0.5,
        finding="\n".join([
            first, "",
            f"The chosen square is {km:g} km wide, centred at {c['lat']}, {c['lon']} (tile {c['tile']}). Likeness is the dot product of Clay v1.5 image "
            "fingerprints, ranked in HeavyDB. Building outlines are from Overture Maps, and each building counts once.", "",
            f"The {min(n, 15)} closest:", *top]),
        evidence=[EvidenceRef(uri=f"copernicus://sentinel-2/{scene}", role="satellite scene"),
                  EvidenceRef(uri=f"heavydb://imagery/demo_tiles/{c['tile']}", role="chosen tile")]
        + [EvidenceRef(uri=f"heavydb://imagery/demo_tiles/{m['tile']}", role=f"match {i}") for i, m in enumerate(d["matches"], 1)],
        limitations=[quality, area, "The buildings and the image are not from the same day.",
                     "The heavydb:// links name rows in a local demo database and open nowhere else.",
                     "The confidence value of 0.5 is a rough judgement, not a measured probability."],
        project_id="image-search-demo", valid_time={"from": when, "to": when},
        geometry={"type": "MultiPolygon", "coordinates": [square(m) for m in d["matches"]]}, place_names=[place],
        measures={"matches": Measure(n, method="likeness rank, overlaps removed"),
                  "buildings_inside": Measure(inside["buildings"], method="building centre in a matched square"),
                  "footprint_inside": Measure(inside["footprint_m2"], "m2"),
                  "buildings_within_distance": Measure(near["buildings"], method=f"outline touches or is within {metres:g} m of a matched square"),
                  "footprint_within_distance": Measure(near["footprint_m2"], "m2"), "distance": Measure(metres, "m")},
        tags=["satellite", "look-alike", "buildings"])
    return draft.artifact_id, draft.render()
