# HeavyNeMo

A prototype that runs NVIDIA's cuGeo geometry library inside HeavyDB, and a demo that searches satellite images by likeness with
GeoNeMo fingerprints stored in HeavyDB. It shows what is possible. It is not a product.

**The message:** use the parts of the stack you need, and bring your own database. That takes integration work, and HeavyDB is the only
database tried.

| You want to | Go to |
|---|---|
| Try it on another machine, such as AWS | [kit/README.md](kit/README.md): the prebuilt kit is in this repository's Releases |
| Work on it, as a person or an AI agent | [AGENTS.md](AGENTS.md) first |
| See the speed results and what they leave out | [docs/RESULTS.md](docs/RESULTS.md) |
| Know what is done, decided and still open | [docs/STATUS.md](docs/STATUS.md) |
| Build everything from source | [docs/BUILD.md](docs/BUILD.md) |
| Understand the satellite search demo | [image-search/README.md](image-search/README.md) |
| Understand the hurricane demo | [hurricane/README.md](hurricane/README.md) |
| Understand the live hurricane demo | [hurricane-live/README.md](hurricane-live/README.md) |

![The demo page](image-search/dark-demo-screenshots.jpg)

## Credits and licenses

- HeavyDB, cuGeo and GeoNeMo: Apache 2.0, © NVIDIA CORPORATION & AFFILIATES. The cuGeo functions in HeavyDB build on
  [HeavyDB pull request 1115](https://github.com/heavyai/heavydb/pull/1115) by mflaxman10, with our changes in [heavydb-patches](heavydb-patches/).
- Map data: © OpenStreetMap contributors, Overture Maps Foundation, Microsoft, Esri Community Maps contributors (ODbL, some CC BY 4.0).
- Satellite picture: contains modified Copernicus Sentinel data 2026.
- Hurricane demo: aerial photos from NOAA and USDA NAIP; building outlines © OpenStreetMap contributors, Overture Maps Foundation.
- Every source of the satellite search, with its license: [image-search/DATA-SOURCES.md](image-search/DATA-SOURCES.md). The project itself has no license yet, so
  the owner decides before anyone outside gets a copy.
