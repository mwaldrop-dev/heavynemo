# Which buildings are gone? Aerial photos after Hurricane Helene

Three files with the places of single buildings (`labels/labels.csv`, `labels/leads-read.csv`, `reference/big-bend-gone-after-helene.csv`) are held back while this repository is public.

This folder looks at every building of 40 m2 or more on Florida's Gulf coast that NOAA photographed in the days after Hurricane Helene (landfall 26 September 2024). An image model turns a 40 m square around each building into 1,024 numbers. A small scorer, trained on labels made by eye, turns those numbers into a score from 0 to 1 for "no building stands here now". For the Big Bend, photos of August 2024 show whether the building stood there seven weeks earlier.

**A high score is a lead to check in the photos. It is not a damage finding, and the number of high scores is not a damage count.**

## Run it

Linux, Python 3.12, an NVIDIA GPU, 32 GB of memory (it ran with 47 GB; less was not tried), about 45 GB of free disk and a fast connection (it downloads about 90 GB). No accounts or keys are needed.

```bash
./setup.sh            # Python environment, the Clay model (5.2 GB, checked by its SHA-256)
./run.sh all          # or single steps, in the order below
```

If the scripts are not executable after copying, use `bash setup.sh` and `bash run.sh all`. All paths, GPU limits and pauses are in `settings.env`. The defaults are meant for an L4 with 24 GB, but **it has not been run on an L4**. In a container, give `/dev/shm` a few GB (`--shm-size=8g`): the photo reader uses it.

For a quick trial of the first six steps with only 3 photo tiles:

```bash
COAST_DATA=$PWD/small COAST_RESULTS=$PWD/small/out CLAY_CKPT=$PWD/work/clay/clay-v1.5.ckpt COAST_SMALL="1 3" ./run.sh tiles maps geometry towns plan photos
```

| Step | What it does | Time here |
|---|---|---|
| `tiles` | lists NOAA's photo tiles and reads their headers | minutes |
| `maps` | Overture buildings and roads for the coast box; keeps buildings of 40 m2 or more | minutes |
| `geometry` | which building is in which tile, and its nearest named road, with GEOS on the CPU and, if `CUGEO_PYTHON` is set, with cuGeo on the GPU, and compares the two | seconds, see below |
| `towns` | trains the first scorer on Keaton Beach, tests it on Horseshoe Beach | about a minute |
| `plan` | picks the earliest flight with a whole picture of each building | minutes |
| `photos` | fetches only the needed blocks of each photo and scores them side by side; goes on where it stopped | fetch 31 min, scoring 131 min with pauses |
| `results` | `out/scores.parquet`, `out/summary.csv`, sheets of sample pictures, `features.parquet` | minutes |
| `train` | makes the second scorer again from the labels and prints how good it is | a minute or two |
| `august` | August 2024 photos for the Big Bend, and their 1,024 numbers | 69 s to fetch 1.75 GB; the numbers took over 30 min on the CPU |
| `change` | ranks "there in August, gone after" | a minute or two |
| `naip` (optional) | an earlier attempt with NAIP photos of 2021 to 2023, replaced by `august` | 74 s to fetch |

cuGeo is optional. The project's `scripts/cugeo/` folder builds it. cuGeo takes 75% of the free GPU memory unless it is given a limit; `geo_gpu.py` always gives it one (`COAST_CUGEO_GB`).

The saved image numbers (`features.parquet`, 1.2 GB) are not in this folder. The steps up to `results` make them again.

Tested so far, on the CPU with a new environment: `tiles` to `photos` from nothing with 2 photo tiles (41 buildings, scores within .0005 of the full run), and `results`, `train` and `change` on the full run's saved numbers (same `summary.csv`, same scorers, same 608 and 321 leads). Not tested in this form: any step on a GPU, the cuGeo step, `august` and `naip`; they are the scripts of the full run with only paths and settings changed.

## What is in here

| Path | What |
|---|---|
| `scripts/` | the steps above; `coast.py` holds the shared parts and the settings |
| `labels/labels.csv` | 1,013 rows judged by eye: Overture id, set, label, what the August and the older NAIP photo show, and whether the row is for testing only |
| `labels/leads-read.csv` | the 505 listed buildings that were read by eye at the end. For checking only, not for training |
| `scorers/*.npz` | the scorers as plain numbers: `old_keaton` (Keaton Beach only), `new` (Keaton Beach and two samples from the whole coast), `state_both_dates` (for the August comparison) |
| `reference/summary.csv`, `timings.json` | what the full run gave here |
| `reference/big-bend-gone-after-helene.csv` | 271 outlines read by eye as standing in August 2024 and gone, wrecked or moved after |

Labels: E empty ground, D wreckage or bare slab, `gone` = E or D not told apart, S standing, U cannot tell. August and NAIP columns: B a building stands there, N none, U cannot tell. In `leads-read.csv`: G gone, slab or wreck; M whole building moved off its spot; D badly damaged but there; B nothing there in August either; V vehicle, dock or shade; S standing; U cannot tell.

**The labels were made by an AI assistant looking at the photos, not by damage assessors, and nobody checked them on the ground.**

## What was measured (28 December 2026)

Hardware: RTX 5000 Ada laptop GPU with 16 GB, limited to 8.8 GB, with a 60 s pause after every 105 s of work; Core Ultra 7 165H with 22 threads. Single runs vary.

| | |
|---|---|
| Buildings touched by a photo tile | 727,311 |
| Scored | 603,638: 600,951 from a whole picture, 2,687 from a partial one |
| Downloaded | 85.8 GB instead of whole tiles, in 31 min |
| Scoring | 123 to 126 buildings a second of model time, under 4 GB of GPU memory. On the CPU: 2.9 a second (one thread count, 300 buildings) |
| 1.8 million buildings against the photo tiles | cuGeo 0.029 s, GEOS on 18 processes 0.319 s; same pairs |
| Nearest named road within 250 m | cuGeo 3.9 s, GEOS on 20 processes 4.5 s |

The two geometry times cover upload, work and download, but not reading the files.

How good the scores are. Ranges are 5 to 95%.

- **Horseshoe Beach, never trained on:** the `new` scorer finds 20 of 24 gone buildings at 0.5 and flags none of 92 standing ones.
- **Big Bend, after photos only, third sample** (never trained on): above 0.7, 91% of the flagged ones were gone, and 64% of the gone ones were flagged. "Gone" here includes ground that was already bare before the storm.
- **Rest of the coast:** not good enough to use. Most flagged places there were already bare before the storm. The `train` step prints figures for the whole coast for your own checks; do not quote them.
- **August comparison, held out by area:** at 0.3 precision .46 (.28 to .69) and recall .72 (about .50 to .94). The recall rests on 14 changed buildings, 11 of them found, and could be lower still: none of the 62 judged buildings that the first scorer put under .15 had gone, but at the 95% limit for that group the recall would be multiplied by .64.

One label (id starting `b14309d1`) was changed from D to U after its effect on the recall was known. Give the recall both ways: `AS_D=b14309d1 ./run.sh train` counts it as D. That run saves over the scorer `new_again` in the work folder.

### The Big Bend list, read by eye

The August comparison listed 608 buildings at 0.3. All of them have now been read by eye.

- Of the 505 read last, 112 could not be judged. Of the 393 clear ones, 180 were gone, wrecked or moved: 139 of 193 above 0.6 (.72) and 41 of 200 between 0.3 and 0.6 (.20). Another 36 were badly damaged but still there; those are not on the list.
- Together with the ones judged earlier, and after taking out one double and five that did not hold on a second look, 271 outlines are on the list. One of them was below 0.3 and is known only because it was in a sample.
- They are outlines, not homes: the median is 111 m2, and 34 are under 60 m2, many of them sheds, carports and boathouses.
- **It is not a total.** The list misses changed buildings: those the rule did not rank high, those that could not be judged, buildings under 40 m2, and places without a whole picture in both months.

## Limits

- Never give the number of high scores as a number of damaged buildings, and give no damage count or recall for the whole coast.
- Report "cannot be judged" (too dark, flat or cloudy) as its own group. It is not "standing".
- The model sees roofs from above. Flooding, and damage under a roof that is still there, does not show.
- Horseshoe Beach and sample 4 are for testing only. Do not train on them or choose a cut on them.
- The August photos were taken after Hurricane Debby and seven weeks before Helene. The comparison says "gone between early August and the flight after Helene".
- Overture's outlines can be old, shifted or drawn twice.
- The list gives the places of private property. Use it with care.

Sources, versions and licences: `SOURCES.md`.
