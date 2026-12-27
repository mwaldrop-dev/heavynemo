# cuGeo beside HeavyDB on dellGPU

Set up and checked 2026-12-25. HeavyDB's install and its Ubuntu 22.04 distro's CUDA setup are unchanged. HeavyDB gained
one database, `cugeo_bench`, with generated test layers and real Overture layers (`*_ny*`).

## What is where

| Item | Value |
|---|---|
| cuGeo | 0.1.0 developer preview, commit `d0a34a048af674127f75e24915722771f4b40e98`, unmodified source |
| Distro | new WSL distro `Ubuntu-24.04` (cuGeo needs glibc 2.38+; HeavyDB's 22.04 has 2.35) |
| CUDA | 13.4, inside cuGeo's own build environment only (`/opt/cugeo/build/env`) |
| Source, build, Python | `/opt/cugeo/src`, `/opt/cugeo/build`, `/opt/cugeo/venv` |
| Scripts | `scripts/cugeo/` in this folder |

cuGeo has no pip or conda package, so it is built from source: about 26 minutes with 6 jobs. To remove everything:
`wsl --unregister Ubuntu-24.04` deletes that distro, and `DROP DATABASE cugeo_bench` removes the test layers.

## Run it

Start HeavyDB (leave the window open):

```powershell
wsl -d Ubuntu-22.04 -u root bash /opt/heavydb-build/run-all.sh
```

Then the checks and the benchmark at 10,000 and 100,000 parcels, about 3 minutes:

```powershell
wsl -d Ubuntu-24.04 -u root bash "/mnt/c/HeavyNemo Project/scripts/cugeo/run-compare.sh"
```

| Script | Purpose |
|---|---|
| `setup-tools.sh`, `build-cugeo.sh`, `setup-python.sh` | the install, in that order. `setup-python.sh` needs `heavy_client/`, generated from HeavyDB's `heavy.thrift` with HeavyDB's own Thrift 0.25.0 |
| `heavy_cugeo.py` | the bridge |
| `make_data.py N` | makes the layers `parcels_N`, `zones_N`, `pts_N` |
| `scale.py N [N ...]`, `geos_baseline.py N` | the benchmark; results go to `results/` |
| `get_overture.py DIR`, `load_overture.py DIR N` | downloads real buildings and areas, and loads the N nearest lower Manhattan (or `all`) |
| `run-overture.sh N [N ...]` | loads if missing, then benchmarks real buildings |
| `slices.py` | the four neighbourhood queries on all 9.6 million, in slices; shortened after it was used and not run since |
| `compare.py N [runs] [query ...]` | the query set and an answer check; not for times |
| `check_cugeo.py`, `check_bridge.py`, `check_contains.py` | correctness checks |
| `test-cugeo.sh build`, `run` | cuGeo's own Python test suite |

## How the two connect

WSL distros share one network, so cuGeo's side reaches HeavyDB at `localhost:6274`.

- To cuGeo: `SELECT id, ST_AsBinary(g)` as Arrow, hex to binary, upload. HeavyDB cannot put geometry columns in Arrow
  results, and `ST_AsBinary` runs on its CPU and returns hex text.
- To HeavyDB: hex WKB through `load_table_binary_arrow`.

Data passes through host memory both ways.

## Benchmark

Report with results up to 1,000,000 parcels: https://claude.ai/artifact/DpAy47WoRqtUrKr54kc7Gy

- `scale.py N` times both engines (`make_data.py N` first). Raw results are in `scripts/cugeo/results/scale_*.json`.
- `geos_baseline.py N` times the same work in plain GEOS on every CPU thread.
- **HeavyDB runs its GEOS functions on one CPU core per table fragment.** With the default fragment size these tables were
  one fragment, so buffer took 7.4 s for 100,000 parcels instead of 0.97 s. `make_data.py` makes split copies (`_f`).
- The first version of these notes compared cuGeo with one-core HeavyDB ("3 to 5 times faster end to end"). That was wrong
  and is withdrawn. `compare.py` and `results/compare_*.json` still use the one-fragment tables: use them for answers only.
- cuGeo needs a memory limit here (`Session(device_memory_limit=...)`). Without one it filled all 16 GB, and Windows paged
  GPU memory, which made it crawl. `scale.py` sets 55% of the GPU's memory and buffers 250,000 parcels at a time.
- Writing 10,000 buffered shapes back to HeavyDB took 1.2 s.

### Real data (Overture Maps 2026-12-16.0, New York metro)

- 9,634,452 buildings and 2,066 areas in `/opt/cugeo/data/overture-2026-12-16-nymetro` (WSL Ubuntu-24.04), 1.2 GB.
  License ODbL: credit OpenStreetMap contributors and Overture Maps Foundation.
- Sizes `ny100000`, `ny1000000`, `ny4000000` and `nyall`, projected to UTM 18N metres. Results are in `results/*_ny*.json`
  and `results/slices_nyall.json`. In `scale_*_nyall.json` the four neighbourhood queries show a memory error; use the slices file.
- **Keep cuGeo at 55% of GPU memory (8.8 GB).** On 2026-12-25 a run at 12.5 GB hung from about 7:17 PM, and Windows then
  recorded GPU driver timeouts (LiveKernelEvent 141 and 117) at 7:19 PM. The laptop was later forced off with the power button.
  The 5:23 PM run with no limit caused timeouts too; runs at 8.8 GB caused none. Tables were intact afterwards.
- With `REUSE_HEAVYDB=1` `scale.py` keeps the HeavyDB times already saved and reruns cuGeo only.

## Point in polygon: HeavyDB leaves out points near an edge

At 10,000 parcels HeavyDB counted 67,662 and cuGeo 67,792. GEOS (Shapely) agrees with cuGeo on every pair. HeavyDB's
`point_in_polygon_winding_number` treats a point as on the edge, so not contained, when its distance from the edge is
under 0.3% of the edge's length (uncompressed coordinates). All 130 missing pairs are under that limit and all 67,662
others are over it. HeavyDB gives the same count on CPU and GPU. Report this next to any timing for this query.

## Checks

- cuGeo's tutorial query: all 100 expected rows match.
- Bridge: 10,000 parcels went to cuGeo, were buffered and written back. Row by row the areas match GEOS to 5e-15.
- cuGeo's Python test suite: 654 tests run, 643 passed, 10 skipped, 1 failed. One more test class could not start. Both
  need test-only libraries that this build leaves out (`build_native.sh --tests`).
- One third of that suite aborted when its classes shared a process ("incompatible pinned-host process envelope"). Run
  one class per process, the same classes finished. The cause was not traced.
- cuGeo's C++ tests were not built or run.

## HeavyDB fork with cuGeo inside (prototype, 2026-12-25)

- WSL Ubuntu-24.04, `/opt/heavydb-cugeo`: `heavydb` (source, local branch `cugeo-buffer`, six commits, not pushed), `build`,
  `bridge`, `data`. Ports 6284/6286/6288/6289. The normal HeavyDB in Ubuntu-22.04 is untouched.
- Scripts in `scripts/heavydb-cugeo/`: `build.sh`, `bridge/build.sh test`, `run-server.sh`, `check_buffer.py`
  (results in `check_buffer.json`). The source change is also saved as `cugeo-buffer.patch`.
- Use: `SELECT SUM(ST_Area(geom)) FROM TABLE(cugeo_buffer(CURSOR(SELECT id, g FROM b100000), 10.0));` Column `id` must be
  INTEGER, and geometry uncompressed POLYGON or MULTIPOLYGON (multipolygons, holes, NULL rows, negative distance and
  an empty input were tested on a few hand-made rows).
- HeavyDB loads `libcugeo_bridge.so` with dlopen; the bridge calls `libcugeo_geometry_cuda.so`. HeavyDB now uses the primary CUDA
  context. cuGeo's GPU memory is capped at 4 GB (`HEAVYDB_CUGEO_DEVICE_BYTES`; the code refuses more than 8.8 GB). A
  300 MB cap was tested: it split the work into two batches and gave the same answer.
- Two HeavyDB crashes fixed in the fork: ST_Area on a table function's polygons, and returning them in GPU mode. Saving
  the function's result with CREATE TABLE AS works since the second fix.
- After editing `ArrayOps.cpp`, delete `build/QueryEngine/cuda_mapd_rt.fatbin` before building; make does not notice.
- HeavyDB wrote every shape out as text and parsed it back, twice, when handing it to a table function. The fork now copies
  the raw coordinates for lines and polygons (`ColumnarResults.cpp`); points still go through text.
- 100,000 buildings, median of 5: ST_Buffer 0.62 s (50 fragments), cugeo_buffer 0.23 s (0.44 s before that change). The
  handover fell from 252 ms to 64 ms; the function now takes 116 ms of a 211 ms run. 10,000: 0.07 s and 0.12 s.
  Areas agree to 1e-5, which is ST_Area's own rounding; the shapes agree to 1e-9. NULL rows and holes checked at 100,002 rows.
- The handover then took one lock per shape: all 41 threads were caught in it (`writeBackCellGeoNestedArray`). Each thread now
  reserves space for 4,096 shapes at a time and copies without the lock (`BulkGeoWriter`), for dense results and for results
  with gaps (scans split into several kernels, as at 9.6 million). At 9.6 million the handover fell from about 11 s to 1 s.
- Final times, 4 GB cap, no GPU faults, ST_Buffer and cugeo_buffer: 100,000 0.66 s and 0.16 s (4.2x); 1 million 9.2 s and
  1.44 s (6.4x); 4 million 47.7 s and 6.1 s (7.9x); all 9,634,452 118.9 s and 18.3 s (6.5x). The two largest ST_Buffer times are
  from the run before this change. In a 9.6 million run the function takes 15 to 16 s: GPU buffer 7 s, copies about 7 s.
- Rerun: `REUSE_TABLES=1 check_buffer.py 1000000` (or 100000, 4000000, 9634452); results in `check_buffer_<rows>.json`.
- ids 116495 and 6754441 differ from ST_Buffer; cuGeo agrees with GEOS on both. For 116495, ST_Buffer fills in a 6 m2 gap
  left by a courtyard. The normal HeavyDB does the same.
- Clipping: `SELECT SUM(ST_Area(geom)) FROM TABLE(cugeo_intersection(CURSOR(SELECT id, g FROM b100000), CURSOR(SELECT id, g
  FROM z100000)));` returns id, other_id, geom for every intersecting pair; geom is NULL where shapes only touch. The side with
  more vertices goes through in batches of 1 million rows, the other stays on the GPU.
- Clip times, 4 GB cap, ST_Intersection and cugeo_intersection: 10,000 0.21 s and 0.09 s (2.3x); 100,000 0.59 s and 0.13 s
  (4.5x); 1 million 2.4 s and 0.32 s (7.4x); 4 million 2.6 s and 0.71 s (3.7x, few buildings match); 9,634,452 22.6 s and
  2.2 s (10.3x). A 1024 x 1024 grid skips buildings clearly outside (before it: 4.3 s, 5.4x at 9.6 million). Same pairs, areas within 0.005 m2. Rerun: `REUSE_TABLES=1 check_clip.py 1000000`; results in `check_clip_<rows>.json`.
- Fault found and fixed: `cuMemcpyHtoD` can return before the data reaches the GPU, and cuGeo reads on its own stream. Without a
  `cuCtxSynchronize` after it, 6 of 57 clip runs returned some shapes empty; 0 of 114 with it (0 of 99 after the grid was added). Wait after any such copy.

## HeavyDB pull request 1115 (tf_cugeo_*), tested 2026-12-26

- WSL Ubuntu-24.04, `/opt/heavydb-cugeo-pr1115`: source branches `pr1115` (unmodified, f6c9f2085) and `pr1115-handover` (plus our
  ColumnarResults and Execute.cpp fixes, local only), `build/bin/heavydb-pr` and `build/bin/heavydb` in the same order, `data` (a copy).
- Scripts and `results.json` in `scripts/heavydb-cugeo/pr1115/`; the fixes as `heavydb-fixes-on-pr1115.patch`. Ports 6294/6296/6298/6299.
- Its GPU limit is `CUGEO_OWNED_DEVICE_BYTES`; the default is 75% of free memory, too much here. `run-server.sh` sets 4 GB.
- Unmodified, returning or chaining polygons in GPU mode aborts the server (`Execute.cpp`, fetchChunks check). Our fix stops it.
- Time it in CPU query mode (`CPU=1`): HeavyDB's own GPU join took 7 s at 10,000 buildings, 0.09 s in CPU mode.
- 100,000 buildings, PR / PR with our fixes / our fork: buffer 0.55 / 0.28 / 0.14 s, clip 3.69 / 1.05 / 0.06 s. At 1 million it runs
  out of the 4 GB cap (no batching). `row_id` does not follow table order in GPU mode.
- Its pair suite against public cuGeo d0a34a0: 466 of 576 right, 110 refused, none wrong. 86 refusals are cuGeo's own limits.

### Our work moved onto the pull request (local branch `pr1115-scale`, 2026-12-26)

- Same folder, `build/bin/heavydb` (`heavydb-fixes` is the build before this, `heavydb-pr` the unmodified one). Whole change as
  `heavydb-scale-on-pr1115.patch`. Not pushed. Logs show batches and times: `grep "cuGeo " data/log/heavydb.INFO`.
- `tf_cugeo_st_buffer_by_id(CURSOR(SELECT id, g ...), 10.0, 8)` returns id, geom.
  `tf_cugeo_st_intersection_join(CURSOR(SELECT id, g ...), CURSOR(SELECT id, g ...))` returns left_id, right_id, geom, dropped_parts.
- Batched: every function that returns polygons, and the measures (area, length, extent and so on). Not batched: distance,
  the predicates, relate, centroid, boundary. Those also still have only `row_id`. `CUGEO_BATCH_ROWS` sets the most rows a batch.
- Count, median, GPU query mode, 4 GB cap: buffer 100,000 0.14 s, 1 million 1.17 s, 9,634,452 13.5 s (39 batches); clip 100,000
  0.07 to 0.11 s, 1 million 0.33 to 0.41 s, 9,634,452 2.5 s. With area sums at 9.6 million: 13.4 s and 2.4 s.
- `check_scale.py ROWS [REPEATS]` checks ids, shapes and pairs against GEOS: all right at 10,000 and 100,000, and for a sample of
  20,000 buildings at 1 million. 60 repeated clips at 100,000 gave one answer. 300 MB cap (32 batches): same sums.
- The PR's suites score as before (pairs 421 + 45 of 576, unary 58 of 85); batches of 3 rows give identical answers.
- Found in the PR: cuGeo writes shells clockwise, for which HeavyDB's ST_Area is negative. Fixed by writing rings backwards.
- Found in the PR: inputs to the clip join arrived unpacked in all our runs, so the executor's packing step did not run. Cause not traced.
- ST_Area on a function's polygons aborted the server here too; our fork's fix is on the branch.

### Demo and scaling estimate (2026-12-26)

- Demo: `scripts\heavydb-cugeo\demo\start-demo.ps1`, then http://localhost:8765. Runs plain HeavyDB and `tf_cugeo_*` in turn on the
  6294 server and draws a few blocks. Warms up both sides first.
- Downloads now go through two 32 MB page-locked blocks: 9,634,452 buffers copy back in 1.2 s, not 3.3 s; whole query 9.8 s, not 12.4 s.
- Every cuGeo function logs one line with its stages: `grep "; ms: marshal" data/log/heavydb.INFO`. Saved in `pr1115\stages.json`, plain HeavyDB by
  core count in `pr1115\plain_cores.json`. At 9.6 million: buffer 6.3 s GPU, 1.5 s copies, 2.0 s CPU; clip 0.6, 0.1 and 1.9 s.
- More than 8 CPU cores, or batches above 250,000 rows, do not make it faster.
- `ST_AsBinary(geom)` on a table function's shapes stops the server (check in `ExtensionsIR.cpp:345`). Select `geom` itself instead.
- Estimates for RTX PRO 6000 and H200: https://claude.ai/artifact/U4UatQBMwd58QJc7MwDixN. Not measured.

### Cleanup and the kit for a bigger GPU (2026-12-26)

- `pr1115-clean` holds the same code as `pr1115-scale` in four commits, plus the join fix below, on top of the pull request: shape hand-over, the fetch fix,
  ST_Area/ST_Perimeter, cuGeo batching/ids/join. Not pushed. GEOS checks, sums and the PR's suites answer as before.
- Kit: `C:\HeavyNemo Project\kit\` (README.md is the guide). `pack.sh`, run as root in Ubuntu-24.04, makes `kit\out\heavydb-cugeo-kit.tar.gz`
  (1.6 GB: built programs, New York data, demo, checks, benchmark). x86-64, Ubuntu 24.04, Ada/Hopper/Blackwell or newer, driver 580+.
- Tested on this laptop only, unpacked in `/opt/kit-test` with the build folders hidden. Not tested: the package downloads (apt, pip),
  another GPU, `bench.sh batches`, a larger area.
- Image search is in the kit too (`image-demo.sh`, `check.sh images`): fingerprints, picture and metadata only, 550 MB before packing.
- Memory guards: the kit's `server.sh` (limits fit the card) and `demo/start-demo.sh` (uses `image-search/demo/gpu-room.sh`: cuGeo 2 GB,
  8,000 MiB in all). With 2 GB, buffer of all buildings takes 13.8 s instead of 10.9 s; peak of the demo 7.0 GB.
- Kit for Blackwell (RTX PRO 6000), 2026-12-26: all GPU code compiles for sm_120, but with a cuGeo built for Ada alone the driver compiles it at
  first use: 16 min 16 s for the first check (tried here with CUDA_FORCE_PTX_JIT=1 and an empty CUDA_CACHE_PATH; answers correct). So the kit
  takes its library from `/opt/cugeo/build-ada-blackwell` (same source, `CUGEO_GEOMETRY_CUDA_ARCHITECTURES=89;120`, 31 min to build). Keep that folder.
  Not run on a Blackwell card yet.
- Kit's image search is now the version with "How it works" and the speed test. `image-demo.sh check` and `speed`; facts.json gets the target's
  loading times from `image_facts.py`, and speed-facts.json is made by `image-demo.sh speed`.
- To add the agent tools to the kit: `agent_server.py`, `check_distances.py`, `check_memory.py` and `make_login.py` in `image-search/agent` still have
  fixed paths, and the tools must share the page's TURN_LOCK.
- Before a GPU test, check 8770/6294, `nvidia-smi` and other `heavydb` processes. A server in a private network does not show in a port check.
- HeavyDB needs these beside its programs: `QueryEngine/*.bc`, `ExtensionFunctions.ast`, `cuda_mapd_rt.fatbin`, `CudaTableFunctions.a`,
  `ThirdParty/{gdal,proj,geo_samples}`, `Catalog/SystemDashboards/DashboardContent`, and GEOS on `LD_LIBRARY_PATH`.
- Fifth commit (d65b73d92): joining a table to SELECT DISTINCT, or GROUP BY without an aggregate, over a table function or UNION ALL stopped the
  server (is_distinct in RelAlgOptimizer.cpp). It is HeavyDB's own bug. The program from before the fix is `build/bin/heavydb-before-join-fix`.
- The New York file has 9,634,452 buildings, which make 9,635,476 polygons. Our "all" is the 9,634,452 nearest polygons, everywhere.

## Next

- A binary export path out of HeavyDB would help the end-to-end time most.
- The C++ tests and the rest of GeoNeMo have not been run.
