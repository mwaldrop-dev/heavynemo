# Guide for agents working on this project

Read this first. It assumes you have no other background. Everything was written by AI agents working for the owner, Mike, in December 2026.

## The goal

Show what is possible when GeoNeMo's parts (cuGeo for geometry, image fingerprints) work inside or beside HeavyDB. It is a prototype and a demo.
The people it speaks to are software developers with geospatial products, cuGeo's developers and HeavyDB's developers.

Core message: **use the parts of the stack you need, and bring your own database.** Say that it takes integration work and that only HeavyDB was tried.
Never write "plug and play" or "any database".

The kit has run on an RTX PRO 6000 on AWS (2026-12-27, `docs/RESULTS.md`). No next step has been chosen. `docs/STATUS.md` lists the open points;
ask Mike before starting one. Keeping shapes on the GPU between HeavyDB and cuGeo is a possible future path, not current work.

## How it fits together

```
Sentinel-2 scene -> GeoNeMo pipeline + Clay model -> 28,524 fingerprints --+
Overture buildings, land use -----------------------------------------------+-> HeavyDB (SQL, port 6294)
                                                                                  |  tf_cugeo_* table functions
                                                                                  +-> cuGeo CUDA library, same process
Demo page (Python server, port 8770) and agent tools (MCP) ---- SQL -----------> HeavyDB
```

- **HeavyDB** is pull request 1115 plus our five patches. It loads `libcugeo_geometry_cuda.so` and calls it from SQL table functions.
- **A click on the demo page** ranks the squares in HeavyDB (`DOT_PRODUCT`), joins the best 50 to buildings, and buffers them by 500 m with cuGeo.
  The Clay model does not run on a click; fingerprints are made once, beforehand.
- **The kit** is all of this prebuilt, with the data, for one Linux machine with an NVIDIA GPU.

Two functions of ours to know:

```sql
SELECT id, geom FROM TABLE(tf_cugeo_st_buffer_by_id(CURSOR(SELECT id, g FROM buildings), 10.0, 8));
SELECT left_id, right_id, geom FROM TABLE(tf_cugeo_st_intersection_join(CURSOR(SELECT id, g FROM buildings), CURSOR(SELECT id, g FROM areas)));
```

## Where things are

| Folder | What |
|---|---|
| `kit/` | makes, fetches and runs the kit. `README.md` is the guide, with the AWS steps |
| `heavydb-patches/` | our five changes to HeavyDB on top of pull request 1115, and the exact versions |
| `image-search/` | the image search: pipeline scripts, `demo/` (the page), `agent/` (MCP tools), `use-cases/` (land use questions), `video/` |
| `scripts/cugeo/` | cuGeo beside HeavyDB: build, data download, benchmark and correctness checks, saved results |
| `scripts/heavydb-cugeo/` | cuGeo inside HeavyDB. `pr1115/` is current; `bridge/`, `cugeo-buffer.patch` and `check_*.py` belong to our first prototype, kept for reference |
| `scripts/*.sh` | the plain HeavyDB and Immerse builds |
| `hurricane/` | the second demo: finding destroyed homes in aerial photos after Hurricane Helene. `README.md` first |
| `hurricane-live/` | the hurricane check run live on the laptop: GPU scoring, GeoNeMo records, Claude's checks and brief. Needs data that is not in git; see its `README.md` |
| `showcase/` | one page that joins both demos, as saved replays. Open `index.html` through a local web server |
| `overview-video/` | source of the short video that introduces both demos. The finished video is in Releases |
| `docs/` | `RESULTS.md`, `STATUS.md`, `BUILD.md`, and `reports/`: dated write-ups, each with a line on what is superseded |
| `cugeo-setup-notes.md`, `heavydb-build-notes.md` | detailed working notes, in date order, with paths on the first machine |

Not in git, because of size or because it can be made again: the kit archive and the video (in Releases), downloaded map data, the satellite scene, the
Clay model and all builds. `docs/BUILD.md` says how to get each.

## Run it

On a new Linux machine: follow `kit/README.md`. On the laptop "dellGPU" where it was built (Windows 11, WSL2 `Ubuntu-24.04`):

```powershell
powershell -ExecutionPolicy Bypass -File "C:\HeavyNemo Project\image-search\demo\start-demo.ps1"
```

Many scripts hold that laptop's paths (`/mnt/c/HeavyNemo Project`, `/opt/heavydb-cugeo-pr1115`, `/opt/geonemo-search`, `/opt/cugeo`). The scripts in the
kit do not: they find their own folder. Elsewhere, start from the kit.

Check your work with the scripts that exist: `kit/check.sh`, `kit/check.sh images`, `image-search/demo/check_*.py`,
`scripts/heavydb-cugeo/pr1115/check_scale.py`. They compare with GEOS or NumPy, not with earlier output.

## Safety rules

1. **Always limit cuGeo's GPU memory.** HeavyDB's limit is `CUGEO_OWNED_DEVICE_BYTES`; left alone it takes 75% of free memory. On dellGPU (16 GB) never
   go above 8.8 GB: a run at 12.5 GB hung the GPU and the laptop had to be forced off. 2 to 4 GB is enough there. The kit sets a limit that fits the card.
2. **One GPU-heavy program and one HeavyDB with cuGeo at a time.** Look first: `nvidia-smi`, ports 6294 and 8770, and other `heavydb` processes. A server in
   a private network does not show in a port check.
3. **Watch ordinary memory too.** The 9.6 million building speed test needs about 29 GB free.
4. **Never open HeavyDB's ports to a network.** It listens on every address with its published default password.
5. **After `cuMemcpyHtoD`, wait before cuGeo reads the data** (`cuCtxSynchronize`). Without that, about 1 in 10 clip runs lost shapes.

## Rules from the owner

- **Do not contact the author of pull request 1115, or post or push to HeavyDB's, cuGeo's or GeoNeMo's repositories,** without asking Mike. More testing
  comes first. cuGeo takes issues, not outside code.
- **Treat this repository as public.** Its GitHub copy has been public at times. Files with the places of single damaged buildings are held back while it is (`hurricane/README.md`).
  Commit no passwords, private remarks or partner plans. Do not send its files or the video to anyone. Sharing is Mike's step.
- **Bridges stay out of the demo.** Records of bridges were added once and removed because they confused the story.
- **Results of the land use questions are "leads to check".** Never "unpermitted", "violations" or "overdue".
- **Name companies only as data or software credits,** or in the one line on the page that is attributed to NVIDIA's public December 2026 posts.
- The page is dark, with NVIDIA green and no logo. Videos tell one simple story, with captions and no voice.
- Ask before renting a machine or spending money.

## Quoting numbers

- Give the date, the hardware and the memory limit with every time. Single runs vary: the largest buffer took 13.9 to 27.9 s on the same laptop, which slows its GPU when hot.
- Compare only with HeavyDB tables split into about 50 fragments. Its geometry functions use one CPU core per fragment, so an unsplit table makes cuGeo look
  far better than it is. Our first figures ("3 to 5 times", "25 times") had that fault and are withdrawn. Do not reuse them.
- Say whether a time is the whole query or cuGeo's part alone.
- For farmland and industrial areas, say that they passed only with the ten largest examples, chosen after the first numbers were seen.

## Traps already found

- `ST_AsBinary(geom)` on a cuGeo function's result stops the HeavyDB server. Select `geom`.
- `DOT_PRODUCT(column, {literal})` runs on the CPU without saying so. Compare with a stored row, through a loop join hint (`image-search/demo/queries.py`).
- A `LIMIT` of 2,500 on the ranking made HeavyDB ask for 12 GB of GPU memory. 1,000 is fine.
- HeavyDB's own GPU join is slow in front of the row by row cuGeo functions. Use `tf_cugeo_st_intersection_join`, or CPU query mode.
- A cuGeo library built for one GPU generation compiles for 16 minutes at its first use on another. Build for the target:
  `CUGEO_GEOMETRY_CUDA_ARCHITECTURES=89;120` covers Ada and Blackwell.
- After editing `ArrayOps.cpp`, delete `build/QueryEngine/cuda_mapd_rt.fatbin` before building HeavyDB; make does not notice the change.
- HeavyDB's fast Arrow import refuses arrays. `image-search/load_tiles.py` uses `load_table_binary_columnar`.
- HeavyDB leaves out points very close to a polygon edge, so its point in polygon counts are up to 0.2% low.

## When you finish something

Update `docs/STATUS.md`, and `docs/RESULTS.md` if you measured. Never commit passwords, tokens, keys, `.pem` files or map tokens. Commit large files to a
release, not to git.
