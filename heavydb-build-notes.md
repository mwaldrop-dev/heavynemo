# HeavyDB CUDA build on dellGPU

Built and tested 2026-12-24 in WSL2, directly in Ubuntu (no Docker). HeavyDB source is unmodified.

## Versions

| Item | Version |
|---|---|
| HeavyDB | 10.1.0dev, commit `e8a053102ff6ea283a0f9e52219486b401270c78` |
| GPU, Windows driver | RTX 5000 Ada Laptop 16 GB (compute capability 8.9), 621.47 |
| WSL, distro | WSL 3.0.5.0, kernel 6.18.58.1, Ubuntu 22.04.5 (WSL version 2) |
| CUDA toolkit | 12.9.2 package (`nvcc` 12.9.86), no Linux display driver |
| Compiler, Java | gcc 11.4.0, OpenJDK 21 |
| Main dependencies | LLVM 14.0.6, Arrow 18.1.0, GDAL 3.10.3, GEOS 3.11.1, Thrift 0.25.0, Boost 1.86 |

`%USERPROFILE%\.wslconfig` was created with `memory=48GB` and `swap=16GB`.

## Locations (inside Ubuntu)

- `/opt/heavydb-build/heavydb`: source
- `/opt/heavydb-build/build`: build output, `bin/heavydb`, `bin/heavysql`
- `/opt/heavydb-build/data`: database (test tables `t_small`, `pts`, `zones`, `lines`, `mp`)
- `/opt/heavydb-build/logs`, `cache`, `work`: logs, downloaded sources, dependency build folders
- `/usr/local/mapd-deps`: dependencies

Disk use: 25 GB and 5.6 GB. `/opt/heavydb-build/work` can be deleted to free space.

## Run it

Start the server and leave the window open:

```powershell
wsl -d Ubuntu-22.04 -u root bash /opt/heavydb-build/run-server.sh
```

SQL prompt, in a second window (it asks for the password):

```powershell
wsl -d Ubuntu-22.04 -u root --cd /opt/heavydb-build/build -- ./bin/heavysql -u admin heavyai
```

- User `admin` has HeavyDB's published default password. Change it before the server is exposed to anyone.
- WSL shuts Ubuntu down, and the server with it, when nothing is attached to it.
- HeavyDB has no option to listen on localhost only. It listens on all interfaces *inside* WSL. WSL uses NAT
  networking here, so other machines cannot reach it by default. That changes with mirrored networking or a port proxy.

## Build steps

Scripts are in `scripts/`, with copies in `/opt/heavydb-build`. Run them as root in WSL.

1. Packages: NVIDIA's `wsl-ubuntu` apt repository (`cuda-keyring_1.1-1_all.deb`), then
   `apt install cuda-toolkit-12-9=12.9.2-1`; HeavyDB's own Ubuntu package list
   (`install_required_ubuntu_packages` in `scripts/common-functions.sh`); `gcc-11`/`g++-11` as default.
2. `build-deps.sh`: 33 dependencies, 48 minutes. Uses the upstream functions, versions and flags for `--static`.
   It resumes at a failed component and runs independent parts in parallel (about 20 jobs).
3. `build-heavydb.sh`: configure and compile, 11.5 minutes with 14 jobs. Flags:
   `-DCMAKE_BUILD_TYPE=Release -DENABLE_CUDA=ON -DPREFER_STATIC_LIBS=ON -DENABLE_ONLY_ONE_ARCH=ON
   -DENABLE_TESTS=OFF -DMAPD_IMMERSE_DOWNLOAD=OFF -DHEAVYIQ_DOWNLOAD=OFF`
4. `native-gpu-runtime.sh`: see below. Run it again after any rebuild that regenerates the GPU runtime files.
5. `test-heavydb.sh`, then `test-geo-coverage.sh`.

## Fixes and deviations

**Slow first run of each GPU query (21 s, now 0.1 to 0.2 s).** Upstream compiles `cuda_mapd_rt.fatbin` and
`CudaTableFunctions.a` to portable PTX only, so the driver recompiled the whole GPU runtime for every new query.
The script rebuilds both files with native code for this GPU as well. It needs `--maxrregcount=64`: HeavyDB's JIT
asks for 1024 threads per block, and without the cap a geo query aborted the server (CUDA error 300, "max regcount
of 64"). The originals are in `build/QueryEngine/ptx-only/`. To undo, copy them back and restart the server.

**Immerse and HeavyIQ downloads are off.** Both default to on and fetch prebuilt files from `builds.mapd.com`,
which timed out.

**Windows PATH is removed in the scripts.** WSL appends it, and its spaces can break builds.

## Test results

CPU fallback was turned off for the tests, so a query that could not run on the GPU would have failed.

- 1,000,000 grid points: ST_Contains gave 40000 and 10000 as expected. ST_Distance < 1 gave 31408 (expected 31397 to 31417).
- 18 further queries (aggregates, joins, ST_Contains, ST_Intersects, ST_DWithin, ST_Distance, geography distance,
  ST_Transform, ST_Area, ST_Length): same answers on GPU and CPU.
- GPU use confirmed three ways: `EXPLAIN` shows "IR for the GPU", the log shows `launchGpuCode`, and the server holds
  about 2.3 GB of GPU memory.
- On this small data set the CPU was usually as fast or faster. This was a correctness test, not a benchmark.
- `generate_series` only runs in CPU mode (`\cpu` in heavysql).

HeavyDB's own unit tests were not built or run.

## Immerse (web UI)

Built from public source (Apache 2.0), not from `builds.mapd.com`. Both checkouts are unmodified.

| Item | Version |
|---|---|
| Immerse | 9.0.0, github.com/heavyai/immerse, commit `b4c51afe02df1dc245d6d3bec3975097a4af4b23` |
| Web server | github.com/heavyai/webserver, commit `4a82bc4d1873ddc5d7490d0451eba9fbb4b74ec4` |
| Node, npm | 24.11.0, 11.6.1 (in `/opt/heavydb-build/tools`, not system-wide) |
| Go | 1.27.5 (same place) |

Locations in `/opt/heavydb-build`: `immerse`, `webserver` (sources), `frontend/frontend-prod` (unpacked UI),
`webserver/build/Linux-x86_64/heavy_web_server`.

### Run

Start HeavyDB and Immerse together, then open http://localhost:6273. Leave the window open:

```powershell
wsl -d Ubuntu-22.04 -u root bash /opt/heavydb-build/run-all.sh
```

It skips whichever server is already running, and Ctrl+C stops only what it started. Output goes to
`/opt/heavydb-build/logs/heavydb-run.log` and `web-run.log`.

**Mapbox token:** put it in `C:\HeavyNemo Project\immerse-web.conf`, then restart the web server. No rebuild.

**Sign-in:** without a `servers.json`, the web server sends the default `admin` login to every browser, so Immerse
signs in by itself and anyone who can open port 6273 is an administrator. Windows listens for it on localhost only.

### Build

`build-immerse.sh [immerse|webserver|all]` follows `dev-tools/scripts/build-component.sh` in the HeavyDB source, minus
Docker. It expects the two checkouts, and the Node and Go archives in `/opt/heavydb-build/dl` (both matched their
published SHA-256). It needs `rsync` and `zip`. Then unzip `immerse/packages/*.zip` into `frontend`.
Together the builds took about 5 minutes.

### Test results (browser, 2026-12-24)

- The page loads, signs in and lists tables. Table, bar (Combo) and pie charts showed correct values from `t_small`.
- Geo chart, point map (marked Beta): drew a 5% sample (50,000 points) of `pts`. The browser draws it, so it needs no
  Vulkan. Without a Mapbox token the points appear on a blank background.
- A dashboard saved and was listed after a reload ("Smoke test", still there).
- Choropleth opened but was not completed. Line map, number, gauge, bubble, box plot, heat and text were not tried.
- Harmless console errors at load: 401 on `/session/validate` (not signed in yet) and 400 on `/configuration/db`
  (no saved settings for this database).

## Vulkan: not available in this WSL

- No `nvidia_icd.json` in any folder that `scripts/nvidia-graphics-env.sh` searches; `/etc/vulkan/icd.d` is empty.
- `vulkaninfo --summary` lists no device: `vkCreateInstance failed with ERROR_INCOMPATIBLE_DRIVER`.
- NVIDIA's WSL driver files (`/usr/lib/wsl/lib`) include CUDA, OptiX and video, but no Vulkan driver.
- Ubuntu 22.04's `mesa-vulkan-drivers` has a software renderer (lavapipe) but no Dozen (Vulkan over Direct3D 12).
  It was not installed.

So HeavyDB's server-side rendering (`-DENABLE_RENDERING=ON`) has no NVIDIA Vulkan driver to use here. It would
probably need native Linux on this or another NVIDIA machine. HeavyDB was not rebuilt with rendering.
