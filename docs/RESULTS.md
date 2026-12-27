# Results

All on one laptop: RTX 5000 Ada Laptop 16 GB, Core Ultra 7 165H (22 threads), WSL2 with 47 GB, December 2026. Buildings are from Overture Maps
2026-12-16.0, New York metro. Nothing has been measured on a bigger GPU yet.

## cuGeo inside HeavyDB, against HeavyDB alone

Whole query, one timed run each through the demo page on 2026-12-26, cuGeo limited to 2 GB. HeavyDB alone reads a table in about 50 pieces, so it can use
every CPU thread. Both sides give the same results.

| Buildings | 10 m around: with cuGeo | HeavyDB alone | Faster | Cut to outlines: with cuGeo | HeavyDB alone | Faster |
|---|---|---|---|---|---|---|
| 100,000 | 0.12 s | 0.62 s | 5.0x | 0.15 s | 0.55 s | 3.6x |
| 1 million | 1.25 s | 8.68 s | 6.9x | 0.66 s | 2.20 s | 3.3x |
| 4 million | 5.70 s | 37.8 s | 6.6x | 1.18 s | 2.57 s | 2.2x |
| 9.6 million | 15.2 s | 111 s | 7.3x | 3.23 s | 22.5 s | 7.0x |

- **Runs vary.** The largest buffer has taken 13.9 to 27.9 s with cuGeo and 110 to 115 s without. The slowest was the kit's run on 2026-12-27 (27.9 against 113.2 s,
  4.1x). Just after it the GPU reported that it was slowing itself for heat and power, which probably explains it. All eight sizes gave matching results.
- At 10,000 buildings our first prototype's buffer was slower than plain HeavyDB (0.12 against 0.07 s). Small jobs do not gain.
- With 4 GB, a separate benchmark ran the largest buffer in 10.9 s and the clip in about 2.5 s.

## Where the time goes at 9.6 million buildings

Seconds, 4 GB limit, counting results: buffer 6.3 on the GPU, 1.5 copying, 2.0 on HeavyDB's CPU side. Clip 0.6, 0.1 and 1.9. So a faster GPU helps
buffering, and hardly helps clipping until shapes stay on the GPU. More than 8 CPU cores or bigger batches did not help.

## The image search

| Step | Time | Check |
|---|---|---|
| Rank 28,524 squares by likeness, on the GPU | 32 to 86 ms | same as NumPy |
| Count buildings in the 50 matches | 29 to 51 ms | same as GEOS, except 1 of 55,827 in Midtown (cause not known) |
| Buildings within 500 m, with cuGeo | 0.47 to 1.3 s, of which cuGeo 43 to 465 ms | same buildings as GEOS |
| Make the fingerprints, once | 234.8 s for 28,524 squares | |

**Quality.** Share of the 25 closest squares that held a known site the search had not been shown: golf courses 66%, quarries 41%, industrial areas 37%,
farmland 34%; random squares 1 to 3%. Industrial areas and farmland missed the 33% bar set beforehand, and passed only with the ten largest examples, chosen
after the first numbers were seen. The site list is incomplete, so the shares run low. Of 100 listed places only 6 were not on the public map, and by eye 3 of
those were right. So it suits checking an agency's own records, not discovery. Details: `image-search/README.md`.

## cuGeo as a separate service

An earlier setup, where data was exported from HeavyDB to cuGeo. Calculation only, 9.6 million buildings: buffer 14x, clip 32x, union 5x, hull 118x and points
in areas 378x faster than HeavyDB, and 1.1x to 8x faster than GEOS run directly on all CPU cores. The export took 66 s, so one query lost more than it gained,
while six on the same data took about 82 s against 254 s. Details: `reports/1-benchmark-2026-12-25.md`.

## Withdrawn or not comparable

- "3 to 5 times faster end to end" and "25 times" from the first small tests: HeavyDB was using one CPU core. Do not quote them.
- NVIDIA's "up to 17x" for cuGeo is on other queries, hardware and a different baseline.
