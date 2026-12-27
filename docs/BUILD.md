# Build from source

You only need this to change HeavyDB or cuGeo, or for a GPU or processor the kit does not cover. Otherwise use the kit.

Tested once, on x86-64, WSL2 with Ubuntu 24.04. The steps below were put together from the working notes and have not been repeated on a clean machine.

## Versions

| Part | Version |
|---|---|
| HeavyDB | pull request 1115 at `f6c9f20855454b6a3686688271e6442d118ab662`, plus `heavydb-patches/` |
| cuGeo | `d0a34a048af674127f75e24915722771f4b40e98` (0.1.0 developer preview) |
| GeoNeMo | `d7d7f93cc6d8f9fb28ed6e3d832c229bd32e9d81` |
| CUDA | 12.9 for HeavyDB; 13 for cuGeo, inside its own build environment |
| Driver | 580 or newer |
| Compiler for HeavyDB | gcc 11 |

## cuGeo (about 26 minutes)

1. `scripts/cugeo/setup-tools.sh`: tools, and the source in `/opt/cugeo/src`.
2. `scripts/cugeo/build-cugeo.sh`. Set `CUGEO_GEOMETRY_CUDA_ARCHITECTURES` for the target GPU: `89` Ada, `90` Hopper, `120` Blackwell; several with `;`.
   Ada and Blackwell together took 31 minutes.
3. `scripts/cugeo/setup-python.sh`: cuGeo's Python side, needed only for the checks beside HeavyDB.

## HeavyDB with the cuGeo functions

1. HeavyDB's own dependencies: `scripts/build-deps.sh` (about 48 minutes), described in `heavydb-build-notes.md`.
2. The source, in `/opt/heavydb-cugeo-pr1115/heavydb`:

   ```bash
   git clone https://github.com/heavyai/heavydb && cd heavydb
   git fetch origin pull/1115/head && git checkout -b pr1115-clean f6c9f20855454b6a3686688271e6442d118ab662
   git am /path/to/heavydb-patches/*.patch
   ```

   If the pull request has moved on, the commit may no longer be reachable that way. The patches may then need adjusting.
3. `scripts/heavydb-cugeo/pr1115/build.sh`, then `run-server.sh` beside it. That script sets cuGeo's memory limit to 4 GB; keep a limit.
4. Check: `scripts/heavydb-cugeo/pr1115/check_scale.py 100000`.

## Data

| What | How | Size |
|---|---|---|
| Buildings and areas | `scripts/cugeo/get_overture.py DIR [west south east north]`, then `load_overture.py` or `kit/load.py`. Overture removes old releases; update `RELEASE` if it fails | 1.2 GB |
| Land use outlines | `image-search/use-cases/fetch.sh` | 39 MB |
| Satellite scene, Clay model, fingerprints | `image-search/README.md`, "Scripts, in order" | 716 MB, 5.2 GB, 60 MB |

The kit already holds the buildings, the land use outlines and the finished fingerprints, so unpacking it is the quickest way to get them. After unpacking:
`data/*.parquet`, `image-search/use-cases/overture/land_use.parquet` and `data/image-search/`.

## The kit

`kit/pack.sh`, as root on the laptop, collects the builds and data from the `/opt` folders above. It cannot run elsewhere without them.
