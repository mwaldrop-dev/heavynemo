# Downloaded data

Both downloaded 2026-12-26, after Mike approved them. **The demo uses only `overture/land_use.parquet`.** `bridges/` and `overture/infrastructure.parquet` are kept but
unused since Mike asked to take the bridges out the same day.

| Folder | What | Source | Date of the data | Licence |
|---|---|---|---|---|
| `overture/` | `land_use.parquet` (129,390 rows, 39 MB), `infrastructure.parquet` (851,920 rows, 50 MB), for 75.05 to 73.65 W, 40.50 to 41.60 N | Overture Maps public storage, `s3://overturemaps-us-west-2`, theme base | release 2026-12-16.0 | ODbL: (c) OpenStreetMap contributors, Overture Maps Foundation |
| `bridges/` | `bridges.json` (6,251 bridges, 22 MB, 130 fields), `layer.json` (the layer's own description) | US DOT / BTS, NTAD National Bridge Inventory: https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/NTAD_National_Bridge_Inventory/FeatureServer/0 | as of June 20, 2025 | US government work, free to use |

FHWA may have newer yearly files; its pages gave a server error on 2026-12-26.

## Bridge positions

Every record holds two positions: the layer's (`LATDD`, `LONGDD`) and the record's own (`LAT_016`, `LONG_017`). They are more than 100 m apart for 669 of the
6,251, some by tens of km (record 0102151 is in Atlantic County but drawn in Jersey City), and 4 more can't be read. These 673 are left out, so the bridge list
is not complete. Of the 5,578 kept, 86% have an OpenStreetMap bridge within 60 m; moved 500 m aside, 8% do.
Bridges the layer wrongly places outside this area were never downloaded, so they are missing too.
