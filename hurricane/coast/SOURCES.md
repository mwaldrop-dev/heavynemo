# Sources, versions and licences

Nothing in this table is copied into this folder, except Overture ids, points and areas in `labels/` and `reference/`.

| What | Exact version | Where | Licence |
|---|---|---|---|
| Photos after Helene | flights 20240927a to 20241002c, folder `2024_Hurricane_Helene/`, natural colour | https://noaa-eri-pds.s3.amazonaws.com/index.html (NOAA Emergency Response Imagery) | US government work, public domain; credit NOAA |
| Photos before Helene | flights 20240808a, 20240807a and 20240812a, folder `2024_Hurricane_Debby/` | same bucket | same |
| Older photos (optional) | NAIP, collection `naip`, years 2023, 2022, 2021 | https://planetarycomputer.microsoft.com/dataset/naip | US government work (USDA), public domain |
| Building outlines, roads | Overture Maps release 2026-12-16.0, `buildings/building` and `transportation/segment`, box -85.8, 26.88 to -82.3, 30.22 | `s3://overturemaps-us-west-2/release/2026-12-16.0/`, https://docs.overturemaps.org | ODbL 1.0 for both themes |
| Clay v1.5 weights | revision `70200ebcccdf67bf2a0cb9984c77ddee26c10ed2`, `v1.5/clay-v1.5.ckpt`, 5,158,764,629 bytes, SHA-256 `21432069250b9b3f9a65ffd0071c5ad56b793247285ab0604edf7f531d4798d0` | https://huggingface.co/made-with-clay/Clay | Apache 2.0 |
| Clay model code | commit `f14e698f3c237cabf8d28dec669a362d66625381` | https://github.com/Clay-foundation/model | Apache 2.0 |
| cuGeo (optional) | commit `d0a34a048af674127f75e24915722771f4b40e98` | https://github.com/NVIDIA/cuGeo | Apache 2.0 |
| Python packages | `requirements.txt` | PyPI, download.pytorch.org | each its own |

Credit for the outlines and roads: © OpenStreetMap contributors, Overture Maps Foundation; Microsoft; Esri Community Maps contributors. The list in `reference/big-bend-gone-after-helene.csv` takes its ids, points and areas from Overture, so ODbL applies to it when it is shared.

Release dates and links can move: Overture removes old releases from its bucket after a while. With a later release some ids change, and labels whose ids are gone drop out.

The scripts, labels and scorers were made in this project, which has no licence of its own yet.
