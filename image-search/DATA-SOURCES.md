# Data sources

Made by `demo/sources.py` from the files and the database; the demo's "Data sources" view shows the same list.

- Licenses and credits were checked on the publishers' pages on 26 December 2026. This is not legal advice.
- Anyone who shares data made from the Open Database License sources should read that license's own terms: opendatacommons.org/licenses/odbl.
- The page loads nothing from the internet: no map tiles, no web fonts, no place name service.

## Data

### Satellite picture

| | |
|---|---|
| Publisher | European Union, Copernicus programme (Sentinel-2 satellites) |
| Dataset | Sentinel-2 Level-2A, one scene: S2B_MSIL2A_20261120T155549_N0513_R054_T18TWL_20261120T175858.SAFE |
| Date | Taken 20 November 2026, 15:55 UTC by Sentinel-2B; processing baseline 05.13 |
| Area | Tile 18TWL. Our squares have their centers from 74.99 to 73.70° W and 40.57 to 41.55° N |
| Downloaded | 716 MB in 18 files, from the public Sentinel-2 archive on Google Cloud Storage (gcp-public-data-sentinel-2) |
| Used | All ten bands we downloaded (B02, B03, B04, B05, B06, B07, B08, B11, B12, B8A), cut into 28,524 squares |
| Used for | The picture on the page, and the fingerprints that are compared |
| License | Copernicus Sentinel data licence: free to copy, share and adapt with credit; no warranty |
| Credit | Contains modified Copernicus Sentinel data 2026 |
| Publisher's page | https://ads.atmosphere.copernicus.eu/licences/ec-sentinel |

### Building outlines

| | |
|---|---|
| Publisher | Overture Maps Foundation |
| Dataset | Overture Maps, buildings theme, type building |
| Date | Release 2026-12-16.0 |
| Area | 75.6 to 71.8° W, 38.9 to 42.1° N: about Philadelphia to Hartford |
| Downloaded | 9,634,452 rows, 1,211 MB, from Overture's public storage, s3://overturemaps-us-west-2 |
| Used | 3,309,954 buildings in and around the picture for the searches; all 9,634,452 for the speed test |
| Used for | Counting buildings inside and within 500 m of the matches, and the speed test |
| Where the rows come from | Main source of each building: OpenStreetMap (ODbL-1.0): 6,307,523; Microsoft ML Buildings (ODbL-1.0): 2,887,674; Esri Community Maps (CC-BY-4.0): 439,255. Counted in Overture's public storage for the same release and area, with the same total as our file, because our download did not keep the "sources" column. Overture's height values, which have further sources, were not kept here. |
| License | Open Database License (ODbL); the Esri Community Maps rows CC BY 4.0 |
| Credit | © OpenStreetMap contributors, Overture Maps Foundation. Microsoft buildings: Licensed by Microsoft under the Open Database License. Esri Community Maps contributors |
| Publisher's page | https://docs.overturemaps.org/attribution |

### Land use outlines

| | |
|---|---|
| Publisher | Overture Maps Foundation |
| Dataset | Overture Maps, base theme, type land_use |
| Date | Release 2026-12-16.0 |
| Area | 75.05 to 73.65° W, 40.50 to 41.60° N: around the satellite picture |
| Downloaded | 129,390 rows, 39 MB, from Overture's public storage, s3://overturemaps-us-west-2 |
| Used | The 129,034 rows that are areas, not lines or points, to work out how much of each of the 28,524 squares each kind covers |
| Used for | "On the map" or "Not on this map: check", the site names in the review lists, and the known sites of all four questions |
| Where the rows come from | OpenStreetMap (ODbL-1.0): all 129,390 rows. Counted in the rows' own "sources" column. |
| License | Open Database License (ODbL) |
| Credit | © OpenStreetMap contributors, Overture Maps Foundation. Available under the Open Database License. |
| Publisher's page | https://docs.overturemaps.org/attribution |

### Neighborhood outlines

| | |
|---|---|
| Publisher | Overture Maps Foundation |
| Dataset | Overture Maps, divisions theme, type division_area |
| Date | Release 2026-12-16.0 |
| Area | 75.6 to 71.8° W, 38.9 to 42.1° N: about Philadelphia to Hartford |
| Downloaded | 2,066 rows, 7.5 MB, from Overture's public storage, s3://overturemaps-us-west-2 |
| Used | 578 neighborhood shapes at the largest size, fewer at the smaller ones |
| Used for | Only the speed test's second job, cutting buildings to neighborhoods. Names are not shown |
| Where the rows come from | OpenStreetMap (ODbL-1.0): main source of all 2,066 rows. 9 of them also carry some name translations from Esri Community Maps (CC-BY-4.0); names are not shown here. Counted in Overture's public storage for the same release and area, with the same total as our file, because our download did not keep the "sources" column. |
| License | Open Database License (ODbL) |
| Credit | © OpenStreetMap contributors, Overture Maps Foundation. Esri Community Maps contributors |
| Publisher's page | https://docs.overturemaps.org/attribution |

### Infrastructure (test only)

| | |
|---|---|
| Publisher | Overture Maps Foundation |
| Dataset | Overture Maps, base theme, type infrastructure |
| Date | Release 2026-12-16.0 |
| Area | 75.05 to 73.65° W, 40.50 to 41.60° N: around the satellite picture |
| Downloaded | 851,920 rows, 50 MB, from Overture's public storage, s3://overturemaps-us-west-2 |
| Used | Known airports, power plants, storage tanks and highway junctions |
| Used for | Only the test that chose the four questions. These kinds were left out, and the demo does not read this file |
| Where the rows come from | OpenStreetMap (ODbL-1.0): all 851,920 rows. Counted in the rows' own "sources" column. |
| License | Open Database License (ODbL) |
| Credit | © OpenStreetMap contributors, Overture Maps Foundation. Available under the Open Database License. |
| Publisher's page | https://docs.overturemaps.org/attribution |

## Made by us from these

| What | From |
|---|---|
| Background picture | from the satellite scene's red, green and blue bands |
| 28,524 fingerprints of 1,024 numbers | from the satellite scene, with the Clay model; then adjusted by our own code |
| 4 averaged fingerprints | one per question, each from ten known sites' squares |
| Land use share of every square (114,096 rows) | from the land use outlines; made from ODbL data |
| List of 1,709 known sites of 13 kinds | from the land use and infrastructure outlines; made from ODbL data. 1,230 are single map entries, 479 are groups of tanks or junctions that we worked out |
| 6 example spots and 40 test places | names and positions typed in by us |

## Model

### Clay v1.5

| | |
|---|---|
| Publisher | Clay project |
| Used for | Turning each square into 1,024 numbers, once, beforehand. It does not run on a click |
| File | clay-v1.5.ckpt, 5.16 GB, from Hugging Face |
| Checked | Our file's SHA-256 is the one GeoNeMo records for this version, 21432069…98d0 |
| License | Apache 2.0, code and trained weights |
| Publisher's page | https://huggingface.co/made-with-clay/Clay |

## Software

| Name | License or credit | Page |
|---|---|---|
| HeavyDB | Apache 2.0, © NVIDIA CORPORATION & AFFILIATES | https://github.com/heavyai/heavydb |
| cuGeo | Apache 2.0, © NVIDIA CORPORATION & AFFILIATES | https://github.com/NVIDIA/cuGeo |
| GeoNeMo | Apache 2.0, © NVIDIA CORPORATION & AFFILIATES | https://github.com/NVIDIA/GeoNeMo |
| cuGeo functions in HeavyDB | build on public pull request 1115 by mflaxman10, with local changes | https://github.com/heavyai/heavydb/pull/1115 |
