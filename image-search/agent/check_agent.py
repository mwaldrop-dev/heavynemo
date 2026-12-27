"""Call every tool through a real MCP client (a separate process, over standard input and output) and compare the answers
with the demo page's for the six example spots. HeavyDB must be running on 6294 and the page on 8770.

Usage: check_agent.py [slow]     slow = only the 20 second limit (the page is not needed)
"""
import asyncio
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

from geonemo.client import KnowledgeArtifact
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent
bad = []


def ok(name, good, note=""):
    print(f"{'ok   ' if good else 'WRONG'} {name} {note}", flush=True)
    if not good:
        bad.append(name)


def page(path):
    return json.load(urllib.request.urlopen(f"http://127.0.0.1:{os.environ.get('DEMO_PORT') or 8770}" + path, timeout=60))


async def main(slow):
    program = StdioServerParameters(command=sys.executable, args=[str(HERE / "agent_server.py")])
    async with stdio_client(program) as (r, w), ClientSession(r, w) as s:
        await s.initialize()

        async def call(tool, **a):
            x = await s.call_tool(tool, a)
            text = "".join(c.text for c in x.content)
            return (not x.is_error), (json.loads(text) if not x.is_error else text)

        async def refused(what, tool, words="", **a):
            good, d = await call(tool, **a)
            ok(f"refused: {what}", not good and words in d, "" if good else d[:110].replace("\n", " "))

        if slow:
            t = time.time()
            await refused("a query over 20 seconds", "run_query", "Stopped", sql="SELECT COUNT(*) FROM demo_buildings a JOIN demo_buildings b "
                          "ON a.cell = b.cell WHERE ST_Distance(a.g, b.g) < 1")
            print(f"      came back after {time.time() - t:.1f} s")
            good, d = await call("run_query", sql="SELECT COUNT(*) FROM demo_tiles")
            ok("the next query works", good and d["rows"] == [[28524]])
            return
        tools = {t.name: t for t in (await s.list_tools()).tools}
        ok("tools", len(tools) == 8, " ".join(tools))
        ok("read-only marks", all(t.annotations.read_only_hint == (n != "write_finding") for n, t in tools.items()))
        _, d = await call("list_example_spots")
        spots = page("/start")["examples"]
        ok("example spots", [(x["name"], x["tile_id"]) for x in d["examples"]] == [(x["name"], x["tile"]) for x in spots], f"{len(spots)}")
        for x in d["examples"]:
            p = page(f"/search?tile={x['tile_id']}")
            _, a = await call("count_buildings_near_lookalikes", tile_id=x["tile_id"])
            _, f = await call("find_lookalikes", lon=x["lon"], lat=x["lat"], count=50)
            same = ([(m["tile_id"], m["likeness"], m["buildings"]) for m in f["matches"]]
                    == [(m["tile"], m["similarity"], m["buildings"]) for m in p["matches"]])
            ok(x["name"], same and a["buildings_inside"] == p["inside"] and a["buildings_inside_or_within_distance"] == p["nearby"],
               f"50 matches, {a['buildings_inside']['buildings']:,} inside, {a['buildings_inside_or_within_distance']['buildings']:,} within 500 m")
        for n, c in enumerate(page("/start")["cases"]):
            p = page(f"/case?case={n}")
            good, a = await call("find_places_for_question", question=c["key"])
            same = good and ([(m["tile_id"], m["likeness"], m["buildings_inside"], m["buildings_inside_or_within_500_m"], m["name_on_map"]) for m in a["places"]]
                             == [(m["tile"], m["similarity"], m["buildings"], m["near"], m["site"]) for m in p["matches"]])
            ok(f"question: {c['name']}", same and a["all_places"] == {"buildings_inside": p["inside"], "buildings_inside_or_within_500_m": p["nearby"]}
               and [m["map_check"] == "on the map" for m in a["places"]] == [m["known"] == 2 for m in p["matches"]]
               and "bridge" not in json.dumps({**a, "places": [{**m, "name_on_map": ""} for m in a["places"]]}).lower(), f"{len(a['places'])} places" if good else a[:200])
        good, a = await call("find_places_for_question", question="golf", count=50)
        ok("50 places", good and len(a["places"]) == 50)
        await refused("an unknown question", "find_places_for_question", question="landfill")
        _, t = await call("list_tables")
        ok("list_tables", [(x["name"], x["rows"]) for x in t["tables"]]
           == [("demo_tiles", 28524), ("demo_tile_cells", 114096), ("demo_buildings", 3309954), ("demo_use_cases", 4), ("demo_known", 114096), ("image_tiles", 7139)])
        for x in t["tables"]:
            good, c = await call("describe_table", name=x["name"])
            ok(f"describe {x['name']}", good and len(c["columns"]) > 1, ", ".join(f"{k['name']} {k['type']}" for k in c["columns"])[:150])
        good, d = await call("run_query", sql="SELECT cell, COUNT(*) AS n FROM demo_buildings GROUP BY cell ORDER BY n DESC LIMIT 3")
        ok("run_query", good and len(d["rows"]) == 3, str(d))
        good, d = await call("run_query", sql="SELECT id, g FROM demo_buildings WHERE id < 100000")
        ok("row cap", good and len(d["rows"]) <= 200 and d["more_rows_left_out"], f"{len(d['rows'])} rows" if good else d[:140])
        good, d = await call("run_query", sql="SELECT fingerprint, chip_row FROM demo_tiles WHERE tile_id = 1")
        ok("arrays are only counted", good and d["rows"][0][0] == "(array of 1024 values)", str(d)[:150])
        for name, sql in [("INSERT", "INSERT INTO demo_tile_cells VALUES (0, 0)"), ("UPDATE", "UPDATE demo_tiles SET lon = 0 WHERE tile_id = -1"),
                          ("DROP", "DROP TABLE agent_scratch"), ("COPY", "COPY (SELECT 1) TO 'x.csv'"), ("CREATE", "CREATE TABLE x AS SELECT 1 AS a"),
                          ("two statements", "SELECT 1; SELECT 2"), ("file-reading function", "SELECT * FROM TABLE(tf_load_point_cloud(path => '/x.las'))"),
                          ("own password", "ALTER USER imagery_reader (password = 'x')")]:
            await refused(name, "run_query", "Not run.", sql=sql)
        crash = (HERE.parent / "crash-query.sql").read_text()
        await refused("the query that crashed HeavyDB", "run_query", "Not run.", sql=crash)
        await refused("the same, shorter", "run_query", "TABLE is not accepted", sql="SELECT COUNT(*) FROM demo_buildings b JOIN (SELECT DISTINCT "
                      "right_id FROM TABLE(tf_cugeo_st_intersection_join(CURSOR(SELECT id, g FROM demo_buildings), CURSOR(SELECT id, g FROM "
                      "demo_buildings)))) n ON b.id = n.right_id")
        good, d = await call("run_query", sql="SELECT COUNT(*) FROM demo_buildings b JOIN (SELECT DISTINCT cell FROM demo_tile_cells) c ON b.cell = c.cell")
        ok("the same shape on plain tables works", good and d["rows"][0][0] > 0, str(d)[:120])
        await refused("a column that does not exist", "run_query", "nothing_here", sql="SELECT nothing_here FROM demo_tiles")
        await refused("table in heavyai", "run_query", "not allowed", sql="SELECT COUNT(*) FROM heavyai.b9634452")
        await refused("outside the scene", "find_lookalikes", "no satellite image", lon=2.35, lat=48.85)
        await refused("no place", "find_lookalikes", "Give a longitude")
        await refused("51 matches", "find_lookalikes", tile_id=1, count=51)
        await refused("3 km", "count_buildings_near_lookalikes", tile_id=1, metres=3000)
        await refused("NaN metres", "count_buildings_near_lookalikes", tile_id=1, metres="nan")
        await refused("tile out of range", "find_lookalikes", "from 0 to", tile_id=99999)
        await refused("SQL as tile", "find_lookalikes", tile_id="1 OR 1=1")
        await refused("unknown table", "describe_table", name="heavyai_us_states")
        await refused("name with a line break", "write_finding", "place_name", place_name="Port\n# Newark", tile_id=1)
        good, d = await call("write_finding", place_name="Port Newark docks", tile_id=spots[0]["tile"])
        ok("write_finding", good, str(d))
        if good:
            f = HERE / "findings" / (d["artifact_id"] + ".md")
            text = f.read_text(encoding="utf-8")
            k = KnowledgeArtifact.parse(text)
            ok("GeoNeMo reads the file back", k.artifact_id == d["artifact_id"] and k.markdown == text and len(k.metadata["evidence"]) == 52)
            f.unlink()                                   # only the file this test just made


asyncio.run(main("slow" in sys.argv))
print("wrong:", bad or "none")
raise SystemExit(bool(bad))
