# Status, decisions and open points

Last updated 2026-12-28.

## Done

- cuGeo runs inside HeavyDB: buffer and clip on all 9.6 million New York metro buildings within 4 GB of GPU memory, checked against GEOS.
- Satellite image search demo: click a place, four land use questions, "How it works", "Pick your parts", "Data sources" and a live speed test.
- Read-only agent tools (MCP server) with their own HeavyDB login.
- A captioned video of 4 min 21 s, with the RTX PRO 6000 speed test added on 2026-12-27. The owner has not said yet whether it is final.
- The kit, with the current demo. All its checks pass in a separate copy on the laptop.
- First run on an RTX PRO 6000, on AWS (2026-12-27): the benchmark, the batch test and the page's speed test. The owner reports that `check.sh` said OK throughout. See `RESULTS.md`.

- Hurricane damage demo for two Florida towns, and a page that joins it with the satellite search (2026-12-28). It includes a checked list of 271 structures gone in the Big Bend area; see `../hurricane/README.md`.
- Live hurricane page on the laptop (2026-12-28, `hurricane-live/`): GPU scoring and GeoNeMo records ran for real in six towns. With Claude's checks and brief, four whole runs took 17 to 32 s (Horseshoe Beach twice, Keaton Beach, Steinhatchee). Times, limits and disagreements with earlier labels are in its README.

## Decisions and why

| Decision | Reason |
|---|---|
| Build in WSL2 on the laptop, without Docker | owner's choice |
| Overture Maps buildings, New York metro | owner's choice; real data at a useful size |
| Build on HeavyDB pull request 1115, not on our own first prototype | it covers 33 functions to our 2 and does not change HeavyDB's GPU setup |
| Batches of 250,000 rows | bigger batches were not faster on the laptop, and small ones fit a small GPU |
| Image search as the demo | search and analysis in one query is a new ability, not another speedup |
| Land use as the use case, with four kinds | quarries, industrial areas, farmland and golf courses passed a test on sites held back; eleven other kinds did not |
| No bridges in the demo | the owner found that they confused the story |
| cuRF, Little Engine, faster raster import, HeavyDB's image detector set aside | see `reports/5-ideas-2026-12-26.md` |

## Not tested

- Any GPU other than the laptop's RTX 5000 Ada and one RTX PRO 6000.
- HeavyDB's own test suite on our version.
- cuGeo's C++ tests.
- Any area other than New York, so nothing yet that needs the bigger card's memory.
- The agent tools with a real agent. They passed with an MCP client.

## On hold

Moving the project to another git server, for other agents to use. The owner put it on hold on 2026-12-28. The kit can already be set up without GitHub (`kit/README.md`).

## Open

This is a list of possibilities, not a work order. Ask the owner before starting any of them.

1. **Possible future path, do not start: keep shapes on the GPU** between HeavyDB and cuGeo. On 2026-12-27 the owner said it may not be necessary yet and that the demo
   helps as it is. It is the largest speed gain left, and the largest change to HeavyDB: on AWS cuGeo's own GPU work is 2.0 of 5.6 s when buffering and 0.2 of 1.8 s when clipping.
2. Try a larger area on the RTX PRO 6000, one that does not fit on the laptop (`kit/README.md`, "A larger area").
3. Overlap the stages (prepare one batch while the GPU works on another), then use several GPUs.
4. Batches for distance, the yes/no relationship tests, centroid and boundary, which still send everything at once.
5. Offer our changes to pull request 1115's author. Only when the owner says so. Open questions for them are in `reports/3-building-on-pr-1115-2026-12-26.md`.
6. Undecided: a HeavyDB connector on cuGeo's side, like its Velox one. That one covers point and polygon joins, area, centroid, distance, bounds, point counts
   and distance-within, but not buffer or clipping (cuGeo d0a34a0).
7. Ideas not tried: change between two dates with its impact, gaps in the map, ships without a signal.
8. Immerse: server-side map rendering does not work in WSL2, which has no NVIDIA Vulkan driver. It may work on native Linux.
9. The agent tools are not in the kit. `cugeo-setup-notes.md` lists what they need.
