# Satellite image search: GeoNeMo fingerprints in HeavyDB

Goal: pick a spot in New York, have HeavyDB rank the image tiles that look like it, and join them to the buildings.
Status 2026-12-26: works end to end on one scene, with a local demo page, a cuGeo 500 m buffer and read-only tools for an AI agent.

## The demo page

Start (opens the browser when ready, about 12 seconds; leave the window open):

    powershell -ExecutionPolicy Bypass -File "C:\HeavyNemo Project\image-search\demo\start-demo.ps1"

Stop:

    powershell -ExecutionPolicy Bypass -File "C:\HeavyNemo Project\image-search\demo\stop-demo.ps1"

The page is http://127.0.0.1:8770, for this computer only. Pick an example or click the picture (`demo-screenshot.jpg` shows the first, light version;
`dark-demo-screenshots.jpg` the current one).
Starting also starts the demo HeavyDB on port 6294, unless one is already running there; stopping stops only what was started. Closing the start window
stops them too (tested 2026-12-26; before that it could leave HeavyDB running).
The demo adds about 3.2 to 3.5 GB of GPU memory (5.5 to 5.8 GB in all, of which 2.3 GB is other programs), and up to 4.7 GB (7.0 GB in all)
when an agent asks for 2,000 m. Do not run it together with `04-embed.sh`, `09-embed-variants.sh` or another HeavyDB.

GPU memory safety (`demo/gpu-room.sh`), because this laptop hung at 12.5 GB:
- the start script refuses to start HeavyDB when other programs already use more than 4,000 MiB;
- while it runs, a watcher ends our HeavyDB if all programs together pass 8,000 MiB, and says so in the start window;
- cuGeo may hold 2 GB instead of 4 GB. Speed and results did not change.

These apply when our script starts HeavyDB, not when one is already running on port 6294.

The bigger-hardware kit moves folders with `TURN_LOCK` (lock file), `HEAVY_LOG` (server log, for `check_demo.py`) and `SCENE_DIR` (scene metadata),
and sets `GPU_MOST_MIB` (where `measure_speed.py` cancels a test) and `GPU` (which card).
Leave them unset here. The page and the agent tools must get the same `TURN_LOCK`, or they no longer take turns.

| Step in one click | Time | Check on the 6 examples |
|---|---|---|
| Rank 28,524 tiles by likeness, on the GPU | 32 to 86 ms | same as NumPy, 6 of 6 |
| Count buildings in the 50 matches | 29 to 51 ms | same as GEOS for 5; Midtown is 1 building off out of 55,827 |
| Buildings touching or within 500 m, each counted once (cuGeo) | 0.47 to 1.0 s | the same buildings as GEOS, 6 of 6 |

The first search after a start can take up to about 0.8 s. The Midtown difference: HeavyDB and GEOS place the centre of 2 of 896,080
buildings differently, by up to 10 m, so one falls in another square. Why was not traced.
The 500 m circle corners are drawn with 8 segments per quarter, in both cuGeo and the check.

### Questions for planners

Four buttons ask for quarries, industrial areas, farmland or golf courses. Each runs the same search as a click, but against the average of ten known
examples, stored as one row in `demo_use_cases` so that HeavyDB still ranks on the GPU. The answer is a review list of 25 squares: picture, buildings inside
and within 500 m, "On the map" or "Not on this map: check", and a CSV file. They are leads to check, not findings.

**Test 1, the one that chose the kinds.** Share of the 25 closest squares that held a known site the search had not been shown, mean of 20 random splits
(lowest to highest):

| Kind | One example | Ten examples | Random squares | One look by eye at 25: right, wrong, can't tell |
|---|---|---|---|---|
| Quarries | 16% | 41% (24 to 56%) | under 1% | 21, 2, 2 |
| Industrial areas | 19% | 37% (28 to 48%), ten largest | 1% | 21, 1, 3 |
| Farmland | 22% | 34% (20 to 52%), ten largest | 3% | 25, 0, 0 |
| Golf courses | 31% | 66% (40 to 80%) | 1% | 25, 0, 0 |

- The method was written down first: `use-cases/method.md`. All 15 kinds: `use-cases/results.json`. The looks by eye: `use-cases/judged.md`, `use-cases/sheets`.
- **An exception:** industrial areas (29%) and farmland (21%) missed the 33% bar with ten random examples. They were added with the ten largest examples after
  the numbers were seen. That variant was planned, but was not the rule.
- The site list is incomplete, so the shares run low. "Right" by eye includes listed sites; it is one look by the AI assistant, not a measured accuracy.
- Left out: cemeteries, landfills, solar farms, rail yards, marinas, tank farms, airports, power plants, retail, very large buildings (the building table answers
  that), and interchanges, whose matches were dense city blocks. The picture search does not find overpasses.

**Test 2, added later, with land use outlines instead of points** (`use-cases/test_outlines.py`, `results-outlines.json`). A square counts when outlines of the
kind cover at least 1% of it, so small sites count too. It chose nothing and can't be compared with test 1:

| Kind | Closest 25 | Random squares |
|---|---|---|
| Quarries | 64% (44 to 76%) | 1% |
| Industrial areas | 85% (72 to 96%) | 10% |
| Farmland | 93% (84 to 100%) | 24% |
| Golf courses | 91% (68 to 100%) | 6% |

**"On the map" or "Not on this map: check"** uses the same 1% line and Overture's outlines (release 2026-12-16.0). Overture is a public map and incomplete, not an
agency's record. In the four lists on the page only 6 of 100 squares are not on the map: 5 quarries and 1 industrial area. By eye 3 of the 6 are clearly
right, 2 are wrong and 1 can't be told. Golf courses and farmland give no such leads, because the map already has them. An agency would load its own
parcels or zoning outlines instead, in `use-cases/outlines.py`.

**Kept but not used: bridges.** For part of 2026-12-26 the page also listed bridges near the found places. Mike asked to take that out, because it confused the
story. Nothing in the demo or the agent tools reads these any more: the records in `use-cases/bridges`, `use-cases/overture/infrastructure.parquet`, the table
`demo_bridges` in database `imagery`, `use-cases/fetch_bridges.py`, and `bridges()` in `use-cases/outlines.py`. The notes are in `use-cases/SOURCES.md`.

Sources, dates and licences: `use-cases/SOURCES.md`.

Set up after `10-prepare-demo.sh`, in this order: `use-cases/fetch.sh` (downloads 39 MB), `use-cases/run-test.sh`,
`use-cases/test_outlines.py STORE BIG.npy OUT.json`, then `demo/prepare_use_cases.py STORE BIG.npy`. The last one makes `demo_use_cases` and `demo_known`
and changes no other table. `demo/check_cases.py STORE 1 PORT` checks every number against NumPy, GEOS and the outlines.
The agent tool is `find_places_for_question`.

### How it works, step by step

A button on the page opens a 17-step explanation beside the map: an overview, the preparation, the last click with its real values, and an
example of the agent tools. Back, Next, Play through, the numbers, or the arrow keys move between steps; Esc closes it.

What the trace of the code showed, and the view therefore says:
- A click reads no more than the buildings near the matches, out of 3,309,954 kept beforehand from 9,634,452 in the wider region.
- HeavyDB returns its best 1,000 squares; our Python code drops overlaps. HeavyDB removes repeated buildings; our code counts and sums them.
- The buildings inside the matches are counted by a plain HeavyDB join, without cuGeo.
- HeavyDB compiles the ranking and that join for the GPU. The cuGeo functions are called on HeavyDB's CPU side and work on the GPU.
- In the 500 m step cuGeo's own GPU time was 43 to 465 ms of 0.47 to 1.3 s; the rest is mostly HeavyDB reading and handing over buildings.
- Decoding, cutting and Clay were only timed together: 234.8 s for the 28,524 squares.

The extra queries run only while the view is open, one per step, take the same turns as every other query, and are not in the click's time.
cuGeo's time is read from HeavyDB's log (`HEAVY_LOG`); without the log the view says it is not available.
`demo/check_how.py STORE 1 PORT` checks every number against NumPy, GEOS, separate SQL and the log: all passed on 7 spots, 2026-12-26. Up to 42 of
about 113,000 map dots differ, because HeavyDB and GEOS place the centre of a few buildings differently.

For the bigger-hardware kit: take the whole `demo`, `agent` and `use-cases` folders. New since the kit was made: `cases.js`, `cases.css`, `check_cases.py`,
`prepare_use_cases.py`, `use-cases.json`, `how.js`, `how.css`, `facts.json`, `facts.py`,
`check_how.py`, `theme.css`, `speed.py`, `speed.js`, `speed.css`, `speed-facts.json`, `measure_speed.py`, `check_speed.py`. Make `facts.json`
(`facts.py`) and `speed-facts.json` (`measure_speed.py`) again on that machine; the ones here hold this laptop's times. `DEMO_PORT` changes the page's port.

### Speed test, with and without cuGeo

A second button compares HeavyDB with cuGeo against HeavyDB alone on the same job: draw 10 m around every building, or cut the buildings to
neighborhood outlines, for 100,000 to 9.6 million buildings. It runs live, one side after the other, checks that the results agree, and draws both
results over each other for one part of lower Manhattan. It only reads database `heavyai`. It is based on `scripts/heavydb-cugeo/demo`, which is unchanged.

Measured 2026-12-26 through the page, one timed run each; times vary between runs (the 9.6 million buffer also ran at 13.9 s against 1 min 50 s):

| Job | Buildings | With cuGeo | HeavyDB alone | Faster | GPU peak, all programs |
|---|---|---|---|---|---|
| 10 m around | 100,000 | 0.12 s | 0.62 s | 5.0 times | 5,960 MiB |
| 10 m around | 1 million | 1.25 s | 8.68 s | 6.9 times | 7,002 MiB |
| 10 m around | 4 million | 5.70 s | 37.8 s | 6.6 times | 7,004 MiB |
| 10 m around | 9.6 million | 15.2 s | 111 s | 7.3 times | 7,004 MiB |
| Cut to outlines | 100,000 | 0.15 s | 0.55 s | 3.6 times | 5,952 MiB |
| Cut to outlines | 1 million | 0.66 s | 2.20 s | 3.3 times | 6,270 MiB |
| Cut to outlines | 4 million | 1.18 s | 2.57 s | 2.2 times | 6,214 MiB |
| Cut to outlines | 9.6 million | 3.23 s | 22.5 s | 7.0 times | 6,622 MiB |

How it is kept fair: same buildings, distance and output; HeavyDB alone may use all 22 processor threads and reads a copy of the table in about 50
pieces for that; HeavyDB's own part runs on the CPU on both sides; tables are read into memory, and both queries run once on 100,000
buildings, before the clock starts. cuGeo always goes first.

- The test holds the shared turn. Map clicks and agent tools are told at once that a speed test is running.
- Cancel stops the query in HeavyDB: about 0.4 s for HeavyDB alone. With cuGeo it first finishes the step it is on: up to about 7 s seen with 9.6 million buildings.
- The 9.6 million size needs about 27 GB of ordinary memory. A size is refused when too little is free, and after the two largest HeavyDB
  releases it. Before that was added, memory ran out during other checks and Linux ended HeavyDB (2026-12-26).
- `demo/check_speed.py PORT` tests messages, cancelling and refusals; `demo/measure_speed.py PORT` runs all eight and rewrites `speed-facts.json`,
  which the page uses to announce the wait.

### Lead message and "Pick your parts"

The page opens with "Use the parts you need. Bring your own database." The button below it lists the parts this demo uses, the parts it leaves out, and where a
developer could put in their own. The lists were checked against what the build calls on 2026-12-26: HeavyDB loads cuGeo's CUDA SDK (`libcugeo_geometry_cuda.so`),
the image pipeline imports cuGeo raster and proj, and the agent tools import GeoNeMo's client library. If a part is added or dropped, change the `parts` section of `demo/page.html`.
It speaks to a developer choosing parts for their own product. Keep the limits beside it: it takes integration work, and HeavyDB is the only database tried.
Name companies only as data or software credits, and in the one line about NVIDIA's December 2026 posts (https://blogs.nvidia.com/blog/geonemo-open-toolkit/ and
https://developer.nvidia.com/blog/nvidia-space-computing-platform-expands-computing-in-orbit-and-accelerates-geospatial-agents/).
The second post also has NVIDIA's own speed figure for cuGeo; it is left out, because its queries, hardware and baseline differ from ours.

### Data sources

`DATA-SOURCES.md` and the page's "Data sources" view hold the same list: publisher, release, area, amounts, licenses and credits. `demo/sources.py` makes both, reading the
counts from the files and HeavyDB; the licenses, credits and the split of the buildings by source were entered by hand (checked 2026-12-26). `demo/check_sources.py PORT` checks them.

### Colors

`demo/theme.css` holds every color. Dark only, with NVIDIA's green #76b900 for the main buttons, cuGeo and GPU work. No logo is used. Text contrast is at least 7 to 1.
The four component colors and the map outlines were checked for color blindness; names or a key always come with them.

### Going back

`before-parts-2026-12-26` holds the `demo`, `agent` and `use-cases` folders and this README as they were before the lead message, "Pick your parts" and "Data sources".
To go back, stop the demo and swap those in.

`with-bridges-2026-12-26` holds the `demo`, `agent` and `use-cases` folders and the README with the bridge list. To go back to it, stop the demo and swap those in. Its agent
tools also need `GRANT SELECT ON TABLE demo_bridges TO imagery_reader` in database `imagery`; the page does not.

`before-questions-2026-12-26` holds the `demo` and `agent` folders, `use-cases` and this README as they were before the questions for planners. To go back, stop
the demo and swap those folders in. The extra tables can stay; the older version does not use them.

`demo-before-dark` is the light version with "How it works"; `demo-before-how-it-works` is the first version. To go back, stop the demo, rename
`demo` to something else and rename one of these to `demo`.

`10-prepare-demo.sh` fills the demo tables. `demo/check_demo.py STORE 1` repeats the checks above while the demo is running.

## The explainer video

`video/satellite-search-explainer.mp4` shows the demo to people who can't run it. How it was made and how to change it: `video/README.md`.

## The agent tools

A small MCP server (`agent/agent_server.py`) lets an agent such as Claude Code ask the same questions as the page, with the same code
(`demo/engine.py`). It talks over standard input and output, and needs the demo HeavyDB: start the demo first.

Connect Claude Code: copy `agent/mcp.json` to `C:\HeavyNemo Project\.mcp.json` and start a new session in that folder. It asks once whether to
trust the server. Or for one session, with a signed-in `claude` command:

    claude --mcp-config "C:\HeavyNemo Project\image-search\agent\mcp.json"

Other MCP programs take the same
command and arguments. Then ask, for example: "Where else looks like Port Newark, and how many buildings are within 500 m?"

| Tool | What it does |
|---|---|
| `list_example_spots` | the six example places |
| `find_lookalikes` | up to 50 matches of a longitude and latitude, or of a tile id |
| `count_buildings_near_lookalikes` | buildings in the matches, and in or within up to 2,000 m of them |
| `find_places_for_question` | a planner's review list: quarries, industrial areas, farmland or golf courses |
| `list_tables`, `describe_table` | the six tables that can be read |
| `run_query` | one SELECT: at most 200 rows, cancelled after 20 seconds |
| `write_finding` | saves a search as Markdown in GeoNeMo's knowledge format, in `agent/findings`. The search is run again, so the numbers come from HeavyDB and not from the agent. GeoNeMo's own client library checks the file. Nothing is sent: no GeoNeMo server is running |

**What keeps it read-only.** The tools use their own HeavyDB login, `imagery_reader`, which may only SELECT from six tables in `imagery` and
cannot open `heavyai`. HeavyDB itself refuses its INSERT, UPDATE, DELETE, TRUNCATE, DROP, ALTER, CREATE, COPY FROM, GRANT and double statements.
Three things the login does **not** stop, so only the check in `sqlcheck.py` does:
- table functions, some of which read files (`tf_load_point_cloud`) or write them (`tf_export_ov_*`). This server may read any folder;
- `COPY (SELECT ...) TO 'name.csv'`, which writes into HeavyDB's own export folder;
- changing its own password.

`run_query` therefore refuses all table functions, comments, hints, backslashes and anything that is not one SELECT. That also blocks the form
that crashes HeavyDB. The login's password is in a file in WSL that only root can read; `agent/make_login.py` makes a new one.

**One query at a time.** The page and all agent programs share a lock (`my_turn` in `demo/engine.py`), because GPU memory adds up. A program that
dies loses the lock, and the next one first cancels the query it left in HeavyDB. Test scripts that query HeavyDB directly do not take part.

**Test results, 2026-12-26** (HeavyDB build with the join fix): all passed.
- The answers equal the page's on the six examples, called through a real MCP client.
- Distances of 1, 100, 1,000 and 2,000 m give the same buildings as GEOS.
- With the page, two agent programs and a 20 second query all at once, HeavyDB never worked on two queries together. The free-form query ran on the
  CPU, was cancelled after 20 seconds, and a killed program's query was cancelled by the next search. Peak 6,884 MiB; highest of all tests 6,978 MiB.
- An earlier test saw 11,305 MiB. The cause was a second HeavyDB, from the bigger-hardware kit's install test, busy with cuGeo in the same minute. It
  ran in a private network, so a check of port 6294 could not see it. The same overlap of our own programs without it, without the lock and with the
  old 4 GB cap, reached 6,978 MiB.
- Not done: a trial in Claude Code itself. It connected to the tools, but the command line on this laptop is not signed in.

Set up once: `11-agent-env.sh`, then `agent/make_login.py`. Test: `bash agent/with-server.sh bash agent/test-all.sh`.

### Adding these tools to GeoNeMo's own MCP server

Not built. GeoNeMo's guide (`docs/extend/mcp-tool-family.md`) expects tools to call a GeoNeMo service, not a database:
1. a pack with web routes for the searches, which would hold `engine.py` and the HeavyDB login;
2. a typed client for those routes, built on `ServiceAreaClient`;
3. a tool module with `ORDER`, `TOOL_NAMES`, `attach` and `register`, where every tool first calls `context.require_tool`;
4. its name in `DEFAULT_FAMILIES`, and the tool names in the `allowed_tools` of each agent that may use them;
5. the tools added by hand to `contracts/mcp/tools-v1.json`, and offline tests with a fake client.

The tool descriptions and limits here can be reused in step 3. `write_finding` would go: GeoNeMo already has `gkb_publish`, which needs a running
knowledge base. `run_query` fits badly, since GeoNeMo's tools take typed input and not SQL.

## Sharpening the matches

40 known sites of 7 kinds, fixed before scoring (`sites-fixed-before-scoring.json`). Share of the other sites of the same kind found:

| Version | in top 15 | in top 50 | median rank |
|---|---|---|---|
| First version (1.28 km tiles, plain grid) | 22% | 36% | 152 |
| **Used in the demo**: tiles overlap by half, scene average and strongest common pattern removed | 24% | 46% | 63 |
| 640 m tiles, best to worst setting | 12 to 14% | 22 to 29% | 130 to 206 |

The top 50 gain is likely real (resampled 90% range +4 to +15 points); the top 15 gain is within noise (-4 to +8). Stadiums got worse
(6 to 0 of 20 in the top 15). The setting was chosen on these same sites, so expect a little less elsewhere.
`variants-side-by-side.png` shows the difference.

## Results of the first version (RTX 5000 Ada laptop, scene of 2026-11-20)

| Step | Result |
|---|---|
| Fingerprint 36 tiles / the whole scene (7,139 tiles) | 27 s / 67 s, including loading the model; peak GPU memory 6.8 / 6.7 GB over all processes, 2.3 GB of it other programs |
| Load into HeavyDB | 1.1 s |
| Top 50, HeavyDB against exact NumPy | same tiles, same order, 5 of 5 spots; scores within 2e-7 |
| Search time, median | array literal 43 to 52 ms, always on the CPU; tile's own fingerprint 20 ms on the CPU (one-row subquery) and 20 ms on the GPU (loop join hint) |
| Search plus join to 9,634,452 buildings, median of 5 | 0.42 s CPU, 0.25 s GPU (first run 0.9 and 1.8 s). Port Newark top 50: 20,717 buildings, 11.28 km2. Counts and areas match NumPy for all 50 tiles |

Look of the matches (`matches-*.png`): the broad kind of place is right, the exact kind often is not.
- Port Newark: all industrial or waterfront; about 4 of 15 clearly show container yards. Others are piers beside dense housing.
- Container docks: numbers 1 and 2 are the Elizabeth and Bayonne terminals; then bridges, apartments and piers by the water.
- Newark airport: 6 of 15 are airports (JFK, Stewart and Newark itself); the rest are warehouses and highways.
- `known_places.py`: from the container docks the five other container terminals rank 1, 2, 5, 16 and 53 of 7,138. LaGuardia ranks 368
  from Newark airport, so the search does miss places a person would expect.
- 86 tiles are missing because the scene has no image there, including the middle of JFK.

## What is where

| Item | Place |
|---|---|
| Everything large | WSL `Ubuntu-24.04`, `/opt/geonemo-search` (delete that folder to remove it all) |
| GeoNeMo d7d7f93, cuGeo d0a34a0 | `src/` there, separate from `/opt/cugeo` |
| Pipeline environment | `pipeline/.venv` there |
| Scene | `data/scenes`: Sentinel-2 tile 18TWL, 2026-11-20, 0.0% cloud, 716 MB |
| Clay v1.5 model | `cache/huggingface` there, checksum checked |
| CUDA 13.4 toolkit | borrowed read-only from `/opt/cugeo/build/env`; removing that breaks this environment |

## Scripts, in order

| Script | Purpose |
|---|---|
| `01-get-source.sh`, `02-build-env.sh`, `get-clay.sh` | the install (8.5 minutes for the build) |
| `check_env.py` | imports the environment and opens the scene's ten bands, no GPU |
| `03-test-offline.sh` | tests the loader, checker and match list on 1,000 made-up tiles, no GPU and no server |
| `04-embed.sh small`, then `full` | **uses the GPU**: fingerprints, then a picture of the 15 closest tiles to Port Newark. |
| `load_tiles.py STORE imagery` | creates database `imagery` on port 6294 and fills `image_tiles`. |
| `check_search.py STORE imagery [--gpu]` | HeavyDB's top 50 against an exact NumPy ranking, with times. |
| `05-load-and-check.sh` | loads the newest full run and checks the search, server on 6294 needed |
| `06-join.sh TILE` | search plus building join, CPU and GPU, checked, reports CPU fallbacks |
| `07-other-spots.sh NAME LAT LON` | match picture for another spot |
| `08-demo-env.sh` | small Python environment for scoring and the page |
| `09-embed-variants.sh` | **uses the GPU**: fingerprints for the smaller and overlapping tiles |
| `score.py`, `compare_variants.py` | the sharpening table and its picture |
| `11-agent-env.sh` | Python environment for the agent tools |
| `10-prepare-demo.sh` | fills `demo_tiles`, `demo_tile_cells` and `demo_buildings` in database `imagery` |

## Worth knowing

- **Joining a table to a subquery that removes duplicates from a cuGeo table function crashed the PR 1115 HeavyDB build**
  (`RelAlgOptimizer.cpp:1004 Check failed`), with DISTINCT or with GROUP BY and no count. The query is in `crash-query.sql`. The demo
  returns only building ids and adds up the areas itself.
- A `LIMIT` of 2,500 on the ranking made HeavyDB ask for a 12 GB buffer; 1,000 is fine.
- **HeavyDB runs `DOT_PRODUCT(column, {literal})` on the CPU even in GPU mode**, without telling the client. The log says
  `use of undefined value '@array_dot_product_ArrayExpr_double_Chunk_float'`. Compare with a stored fingerprint through a join with
  the hint `loop_join_inner_table_max_num_rows(1000000), allow_loop_join` instead (`join_buildings.py`). Cause not traced further.
- The stock pipeline decodes the whole scene even for a small box. By calculation its conversion step would peak near
  8.5 GB of GPU memory. `embed.py` converts in strips instead, caps CuPy at 3 GB and PyTorch at 2.5 GB, and ends the run if
  the whole GPU passes 8 GB. GeoNeMo's source is unchanged. `04-embed.sh small` compares the two conversions first.
- HeavyDB's Arrow loader refuses arrays ("Arrow array appends not yet supported"), so the loader uses
  `load_table_binary_columnar`.
- Tile boxes are in UTM 18N metres, like the `parcels_ny*` tables, so they can be joined and buffered directly.
