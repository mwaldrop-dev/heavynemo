# Results

Measured on two machines in December 2026: an RTX PRO 6000 on AWS (next section) and the laptop, for everything after it.

## RTX PRO 6000 on AWS, 2026-12-27

RTX PRO 6000 Blackwell Server Edition 96 GB, Xeon Platinum 8559C, 32 threads (matches a `g7e.8xlarge`), driver 620.70.10. Whole query with area sums,
`kit/bench.sh`, median, batches of 250,000. The laptop's times are the kit's saved ones, made with a 4 GB limit.

| Job, buildings | AWS: with cuGeo | HeavyDB alone | cuGeo gain | Laptop: with cuGeo | HeavyDB alone | cuGeo gain | AWS vs laptop, with cuGeo | AWS vs laptop, alone |
|---|---|---|---|---|---|---|---|---|
| 10 m around, 100,000 | 0.06 s | 0.36 s | 6.1x | 0.14 s | 0.66 s | 4.7x | 2.4x | 1.8x |
| 10 m around, 1,000,000 | 0.46 s | 3.65 s | 7.9x | 1.04 s | 8.95 s | 8.6x | 2.3x | 2.5x |
| 10 m around, 9,634,452 | 5.62 s | 47.52 s | 8.5x | 10.94 s | 110.88 s | 10.1x | 1.9x | 2.3x |
| Cut to outlines, 100,000 | 0.05 s | 0.40 s | 8.4x | 0.08 s | 0.65 s | 8.0x | 1.7x | 1.6x |
| Cut to outlines, 1,000,000 | 0.25 s | 1.34 s | 5.4x | 0.43 s | 2.46 s | 5.7x | 1.7x | 1.8x |
| Cut to outlines, 9,634,452 | 1.82 s | 12.90 s | 7.1x | 2.94 s | 23.67 s | 8.1x | 1.6x | 1.8x |

- **Results agree** with the laptop's for every query (total areas within 1 part in 10 trillion).
- **The server helps plain HeavyDB at least as much** at full size, because its CPU is faster too. So cuGeo's lead at 9.6 million is a little smaller than on the laptop.
- **cuGeo's own GPU work is about 3.2 times faster** when buffering (1.95 against 6.30 s) and 2.9 times when clipping (0.11 against 0.32 s).
- **The rest is now the limit.** At 9.6 million, HeavyDB's CPU side takes about 2.8 of the 5.6 s when buffering and 1.5 of the 1.8 s when clipping. Copies take 0.9 and 0.1 s.
- **Bigger batches do not help:** 250,000, 1 million and 4 million rows took 5.6, 5.5 and 5.6 s to buffer, with a GPU peak of 9, 17 and 49 GB.
- The demo page's speed test, one run each at 9.6 million: 5.9 against 47.2 s (8.0x) and 1.8 against 12.6 s (6.8x).
- **Checks:** the owner ran `check.sh` there and reports that every line said OK. Its output was not saved, and neither were the times of the image search itself.

Raw files: `results-aws-2026-12-27/`.

## The laptop

Everything below: RTX 5000 Ada Laptop 16 GB, Core Ultra 7 165H (22 threads), WSL2 with 47 GB, December 2026. Buildings are from Overture Maps
2026-12-16.0, New York metro.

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
