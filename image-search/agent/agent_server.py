"""Read-only tools for an AI agent: satellite look-alikes in HeavyDB, over MCP on standard input and output.

Uses the demo page's own search (demo/engine.py) through a login that can only SELECT. Needs the demo HeavyDB on port 6294,
which start-demo.ps1 starts; this program never starts or stops a server. The only thing it writes is a Markdown file in
agent/findings, and only when asked for a finding.
"""
import json
import os
import re
import sys
import threading
import time
from pathlib import Path
from typing import Annotated, Any, Literal

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "demo")]
from mcp.server import MCPServer                         # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError    # noqa: E402
from mcp.types import ToolAnnotations                    # noqa: E402
from pydantic import Field                               # noqa: E402

from engine import Engine, my_turn                       # noqa: E402
from make_login import PASSFILE                          # noqa: E402
from sqlcheck import check                               # noqa: E402
from tiles import HeavyDB                                # noqa: E402

SCENES = Path("/opt/geonemo-search/data/scenes")
MAX_COUNT, MAX_METRES, MAX_ROWS, SECONDS, MAX_CELL, MAX_TEXT = 50, 2000, 200, 20, 200, 40_000
QUALITY = ("Matches share a broad look and are not always the same kind of place. In a test with 40 known sites, the top 50 held 46% "
           "of the other sites of the same kind and the top 15 held 24%, so some matches are wrong and obvious places are missed.")
AREA = "One Sentinel-2 scene around New York City and northern New Jersey (tile 18TWL, 2026-11-20). Nothing outside it is searched."
TABLES = {
    "demo_tiles": "Image squares, 1.28 km wide, overlapping by half. footprint is in UTM zone 18N metres (EPSG:32618); "
                  "fingerprint is 1,024 numbers of length 1, so DOT_PRODUCT of two gives their likeness.",
    "demo_tile_cells": "The 640 m grid cells each square covers. Join to demo_buildings on cell.",
    "demo_buildings": "Overture buildings in and just around the scene. g is the outline in EPSG:32618, area is in square "
                      "metres, cell is the grid cell of the building's centre. No names or types.",
    "demo_use_cases": "One averaged fingerprint per planners' question: 0 quarries, 1 industrial areas, 2 farmland, 3 golf courses.",
    "demo_known": "For every question and square: known is 2 if Overture outlines of that kind cover at least 1% of the square and 0 if not, covered is "
                  "the share, main_use is the land use the map lists most there. The map is incomplete, so 0 is only a lead to check.",
    "image_tiles": "The first version's squares, without overlap. Kept for comparison; the other tools do not use it.",
}
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)
DOWN = "The demo HeavyDB is not answering on port 6294. Ask the person to run demo\\start-demo.ps1, then try again."

server = MCPServer("image-search", instructions=(
    "Finds places in one satellite scene that look like a chosen place, and counts buildings in and around them. " + AREA + " " + QUALITY
    + " Say so when you report results. Start with list_example_spots or give a longitude and latitude."))
state, starting = {}, threading.Lock()

Lon = Annotated[float | None, Field(description="Longitude in degrees, west is negative", ge=-180, le=180)]
Lat = Annotated[float | None, Field(description="Latitude in degrees", ge=-90, le=90)]
Tile = Annotated[int | None, Field(description="Tile id from another tool, instead of longitude and latitude", ge=0)]
Metres = Annotated[float, Field(description="Distance around the matches in metres", ge=1, le=MAX_METRES)]


def login(gpu=False):
    who = json.loads(PASSFILE.read_text())
    os.environ["HEAVY_PASSWORD"] = who["password"]       # how the shared client takes a password
    try:
        h = HeavyDB(port=6294, db="imagery", user=who["user"])
    finally:
        del os.environ["HEAVY_PASSWORD"]
    h.set_device(gpu)
    return h


def safe():
    return next(iter(sorted(SCENES.glob("*.SAFE"))))


def engine():
    with starting:
        if "engine" not in state:
            try:
                state["engine"] = Engine(str(safe()), login)
            except Exception as e:
                raise ToolError(DOWN if "TTransport" in type(e).__name__ or "not answering" in str(e) else str(e)[:300]) from e
        return state["engine"]


def chosen_tile(e, lon, lat, tile_id):
    if tile_id is not None:
        if lon is not None or lat is not None:
            raise ToolError("Give either tile_id, or longitude and latitude, not both.")
        if tile_id >= len(e.row):
            raise ToolError(f"tile_id must be from 0 to {len(e.row) - 1}.")
        return tile_id
    if lon is None or lat is None:
        raise ToolError("Give a longitude and a latitude, or a tile_id.")
    i = e.tile_near(lon, lat)
    if i is None:
        raise ToolError("There is no satellite image at that spot. " + AREA)
    return i


def look(lon, lat, tile_id, count, metres):
    e = engine()
    i = chosen_tile(e, lon, lat, tile_id)
    try:
        return e.search(i, count, metres)
    except RuntimeError as err:
        raise ToolError(DOWN if "not answering" in str(err) else str(err)) from err


def short(d):
    return {"tile_id": d["tile"], "lon": d["lon"], "lat": d["lat"]}


def answer(d):
    return {"chosen": short(d["chosen"]), "square_km": d["size"] / 100,
            "matches": [{"rank": n, **short(m), "likeness": m["similarity"], "buildings": m["buildings"], "footprint_m2": m["footprint_m2"]}
                        for n, m in enumerate(d["matches"], 1)],
            "query_ms": {s["name"]: s["ms"] for s in d["steps"]}, "limitation": QUALITY}


@server.tool(annotations=READ)
def list_example_spots() -> dict[str, Any]:
    """List named example places with their tile id and position, and the area that can be searched."""
    e = engine()
    return {"area": AREA, "examples": [{"name": x["name"], **short(e.spot(x["tile"]))} for x in e.examples]}


@server.tool(annotations=READ)
def find_lookalikes(lon: Lon = None, lat: Lat = None, tile_id: Tile = None,
                    count: Annotated[int, Field(description="How many matches", ge=1, le=MAX_COUNT)] = 15) -> dict[str, Any]:
    """Find the places that look most like a chosen place, best first. Matches never overlap the chosen place or each other.
    Each match has the number and total footprint of the buildings whose centre is in it."""
    return answer(look(lon, lat, tile_id, count, None))


@server.tool(annotations=READ)
def count_buildings_near_lookalikes(lon: Lon = None, lat: Lat = None, tile_id: Tile = None, metres: Metres = 500,
                                    count: Annotated[int, Field(description="How many matches to use", ge=1, le=MAX_COUNT)] = MAX_COUNT) -> dict[str, Any]:
    """Find the look-alikes of a place, then count the buildings inside them and the buildings touching or within a distance
    of them. The second number includes the first, and each building counts once even if it is near several matches."""
    d = look(lon, lat, tile_id, count, metres)
    a = answer(d)
    return {"chosen": a["chosen"], "matches_used": len(a["matches"]), "square_km": a["square_km"], "metres": metres,
            "buildings_inside": d["inside"], "buildings_inside_or_within_distance": d["nearby"],
            "five_best_matches": a["matches"][:5], "query_ms": a["query_ms"], "limitation": QUALITY}


@server.tool(annotations=READ)
def find_places_for_question(question: Annotated[Literal["quarry", "industrial", "farmland", "golf"], Field(description="Which kind of place to look for")],
                             count: Annotated[int, Field(description="How many places; 25 is what was tested", ge=1, le=MAX_COUNT)] = 25) -> dict[str, Any]:
    """A planner's review list: the places that look most like ten known quarries, industrial areas, farmland or golf courses,
    with the buildings inside and within 500 m, and whether the public Overture map lists that kind there. The places are leads to
    check, not findings: "not on this map" never means unpermitted or a violation. Other kinds
    (overpasses, landfills, solar farms, cemeteries and more) were tested and are not found well, so do not use this for them."""
    e = engine()
    k = next((n for n, c in enumerate(e.cases) if c["key"] == question), None)
    if k is None:
        raise ToolError("The planners' questions have not been prepared on this computer.")
    try:
        d = e.search_case(k, count)
    except RuntimeError as err:
        raise ToolError(DOWN if "not answering" in str(err) else str(err)) from err
    c = d["case"]
    out = {"question": c["question"], "square_km": d["size"] / 100,
           "places": [{"rank": n, **short(m), "likeness": m["similarity"], "map_check": "on the map" if m["known"] else "not on this map: check", "name_on_map": m["site"],
                       "share_covered_by_outlines": round(m["covered"], 3), "map_mostly_lists": m["main"], "buildings_inside": m["buildings"],
                       "buildings_inside_or_within_500_m": m["near"]} for n, m in enumerate(d["matches"], 1)],
           "all_places": {"buildings_inside": d["inside"], "buildings_inside_or_within_500_m": d["nearby"]}}
    return {**out, "query_ms": {s["name"]: s["ms"] for s in d["steps"]},
            "limitation": f"Leads to check, not findings. In a test on places it had not been shown, {c['hits'][0]:.0%} of the 25 closest squares held a known "
                          f"{c['one']} on average ({c['hits'][1]:.0%} to {c['hits'][2]:.0%} over 20 tries); random squares {c['random']:.1%}. The list and the map come from "
                          "Overture Maps, a public and incomplete map, not an agency's land use record."}


@server.tool(annotations=READ)
def list_tables() -> dict[str, Any]:
    """List the tables that run_query can read, with what they hold and their number of rows."""
    return {"tables": [{"name": t, "rows": select(f"SELECT COUNT(*) FROM {t}")["rows"][0][0], "about": about} for t, about in TABLES.items()]}


@server.tool(annotations=READ)
def describe_table(name: Literal["demo_tiles", "demo_tile_cells", "demo_buildings", "demo_use_cases", "demo_known", "image_tiles"]) -> dict[str, Any]:
    """List the columns and column types of one table."""
    try:
        h = login()
        d = h.client.get_table_details(h.session, name)
        h.close()
    except Exception as e:
        raise ToolError(problem(e)) from e
    from heavydb.common.ttypes import TDatumType
    return {"name": name, "about": TABLES[name], "columns": [
        {"name": c.col_name, "type": TDatumType._VALUES_TO_NAMES[c.col_type.type] + ("[]" if c.col_type.is_array else "")} for c in d.row_desc]}


def problem(e):
    if isinstance(e, RuntimeError):
        return str(e)
    if "TTransport" in type(e).__name__ or isinstance(e, OSError):
        return DOWN
    return "HeavyDB refused the query: " + str(getattr(e, "error_msg", e))[:300]


def select(sql):
    """Run one checked SELECT with the session set to the CPU. After SECONDS it is cancelled in HeavyDB.

    The working thread holds the turn until HeavyDB has really ended the query, also if this call gives up first."""
    try:
        h = login()
    except Exception as e:
        raise ToolError(problem(e)) from e
    got, late, began = {}, threading.Event(), threading.Event()

    def work():
        try:
            with my_turn(h):
                began.set()
                try:                                     # caught here: HeavyDB's errors cannot pass through a `with`
                    got["result"] = h.client.sql_execute(h.session, sql, True, "", MAX_ROWS + 1, -1)
                except Exception as e:
                    got["error"] = e
        except Exception as e:
            got["error"] = e
        finally:
            began.set()

    t = threading.Thread(target=work, daemon=True)
    t.start()
    began.wait()                                         # waiting for a turn does not count
    start = time.perf_counter()
    t.join(SECONDS)
    while t.is_alive() and time.perf_counter() - start < SECONDS + 10:
        late.set()
        try:                                             # ask again until it lands: a query still being planned ignores it
            other = login()
            other.client.interrupt(h.session, other.session)
            other.close()
        except Exception:
            pass
        t.join(1)
    ms = 1000 * (time.perf_counter() - start)
    if t.is_alive():
        raise ToolError(f"The query passed {SECONDS} seconds and HeavyDB has not stopped it yet. Do not repeat it.")
    try:
        h.close()
    except Exception:
        pass
    if late.is_set():
        raise ToolError(f"Stopped: the query took longer than {SECONDS} seconds.")
    if "error" in got:
        raise ToolError(problem(got["error"])) from got["error"]
    rs = got["result"].row_set
    names, cols = [c.col_name for c in rs.row_desc], []
    for c in rs.columns:
        d = c.data
        if d.arr_col:
            v = [f"(array of {len(x.nulls)} values)" for x in d.arr_col]
        else:
            v = d.int_col or d.real_col or [s if len(s) <= MAX_CELL else s[:MAX_CELL] + "... (cut)" for s in d.str_col or []]
        cols.append([None if null else x for x, null in zip(v, c.nulls)])
    out, total = [], 0
    for r in list(zip(*cols))[:MAX_ROWS]:
        total += len(json.dumps(r))
        if total > MAX_TEXT:
            break
        out.append(list(r))
    return {"columns": names, "rows": out, "more_rows_left_out": len(cols[0]) > len(out) if cols else False, "ms": round(ms)}


@server.tool(annotations=READ)
def run_query(sql: Annotated[str, Field(description="One HeavyDB SELECT, without comments, hints or table functions")]) -> dict[str, Any]:
    """Run one read-only SELECT on the tables from list_tables. At most 200 rows come back, and a query is stopped after 20
    seconds. Long text such as outlines is cut and arrays are only counted. Prefer the other tools for look-alikes."""
    try:
        sql = check(sql)
    except ValueError as e:
        raise ToolError(f"Not run. {e}") from e
    return select(sql)


@server.tool(annotations=WRITE)
def write_finding(place_name: Annotated[str, Field(description="Name of the chosen place, for the title", min_length=2, max_length=80)],
                  lon: Lon = None, lat: Lat = None, tile_id: Tile = None, metres: Metres = 500,
                  count: Annotated[int, Field(ge=1, le=MAX_COUNT)] = MAX_COUNT) -> dict[str, Any]:
    """Save a look-alike search as a local Markdown file in GeoNeMo's knowledge format. The search is run again, so every number
    in the file comes from HeavyDB. The file is only saved on this computer; it is not sent to any GeoNeMo server."""
    from finding import build

    if not re.fullmatch(r"[^\W_][\w ,.'()&-]*", place_name.strip()):
        raise ToolError("place_name may hold only letters, digits, spaces and , . ' ( ) & -")
    d = look(lon, lat, tile_id, count, metres)
    e = engine()
    try:
        name, text = build(d, place_name.strip(), metres, e, safe().name, QUALITY, AREA)
    except ValueError as err:
        raise ToolError(f"GeoNeMo's format check refused the finding: {err}") from err
    folder = HERE / "findings"
    folder.mkdir(exist_ok=True)
    with open(folder / f"{name}.md", "x", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return {"file": f"image-search/agent/findings/{name}.md", "artifact_id": name, "checked_with": "GeoNeMo client library, ArtifactDraft.render",
            "sent_to_a_server": False, "buildings_inside": d["inside"], "buildings_inside_or_within_distance": d["nearby"]}


if __name__ == "__main__":
    server.run()
