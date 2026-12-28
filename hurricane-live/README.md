# Live hurricane check

Pick a Florida town. The laptop's GPU scores photos of its buildings from before and after Hurricane Helene while you watch, GeoNeMo keeps a record of each, Claude checks the uncertain ones, and a brief is written from the records. Local page only: http://127.0.0.1:8780. Built 28 December 2026 on the laptop dellGPU.

## Run it

```powershell
powershell -ExecutionPolicy Bypass -File "C:\HeavyNemo Project\hurricane-live\start-live.ps1"
```

The page opens by itself after a few seconds; Start works when the model is loaded. Leave the window open. To stop, press Ctrl+C there, or:

```powershell
powershell -ExecutionPolicy Bypass -File "C:\HeavyNemo Project\hurricane-live\stop-live.ps1"
```

It does not start while the satellite demo, another HeavyDB or another GPU program runs, or while its ports (8780, 8101, 55432) are taken. It stops only what it started.

### Connect Claude, once

The checker and the brief writer use the Claude command line, which has to be signed in. In an ordinary PowerShell window:

```powershell
powershell -ExecutionPolicy Bypass -File "C:\HeavyNemo Project\hurricane-live\sign-in-claude.ps1"
```

It opens Claude's own sign-in in the browser and then shows the status, which should say `"loggedIn": true`. The page notices within about half a minute. Each run then makes up to 14 Claude calls (12 checks, a brief, and one more try at it) on that account. Until then the page says that Claude is not connected and leaves those buildings for a person.

## What is live and what is not

| Step | Live | Whose |
|---|---|---|
| Photos, building outlines, roads, town lists | no, saved earlier | NOAA, Overture |
| The small scorer's training | no | ours, from labels Claude made by eye |
| Clay on both photos of every building, and the score | yes | Clay is a separate open model, run directly on the NVIDIA GPU |
| Records, their history, the counts by street | yes, written and read back | NVIDIA GeoNeMo's knowledge base |
| Checks and brief | yes, once Claude is signed in | Claude; a script of ours checks the brief's numbers |

No saved score or answer is shown as live, and there are no added delays. cuGeo is not used.

- **Finder:** rank = after score x (1 - August score), as in `coast-damage/handoff/scripts/change.py`. Above 0.3 is listed.
- **Checker:** up to 12 listed buildings, rank nearest 0.5 first, 4 at a time. Claude can open only a folder with the two pictures and is not told the score. Its record confirms or supersedes the finder's, which stays.
- **Brief:** Claude gets only counts by street and the open cases. Every number in the text must match a count in the records. Two tries, then the page shows that it failed. The script checks numbers and street names, not every other word.
- Each run is a GeoNeMo project of its own (`helene-live-DATE-TIME-TOWN`), so earlier runs stay. The page shows only the latest run since the demo was started.

## Towns

Every mapped building of 40 m2 or more within a distance of a point we chose. These are not official town limits.

| Town | Center | Within | Buildings with whole photos in both months | Labeled buildings the scorer learned from |
|---|---|---|---|---|
| Keaton Beach | 29.8180, -83.5880 | 1.5 km | 174 of 174 | 103 |
| Horseshoe Beach | 29.4408, -83.2876 | 1 km | 138 of 138 | 0, held out on purpose |
| Steinhatchee | 29.6713, -83.3876 | 800 m | 428 of 429 | 3 |
| Suwannee | 29.3289, -83.1462 | 800 m | 390 of 390 | 8 |
| Cedar Key | 29.1386, -83.0351 | 1 km | 283 of 300 | 6 |
| Dekle Beach | 29.8497, -83.6193 | 1 km | 19 of 19 | 0 |

## Measured, 28 December 2026

RTX 5000 Ada laptop GPU, 16 GB, this program limited to 4 GB.

**Whole runs with Claude's checks and brief** (12 checks each, 4 at a time, single runs):

| Town | One check | All 12 checks | Brief | Whole run | Highest temperature |
|---|---|---|---|---|---|
| Horseshoe Beach, two runs | 3.0 to 4.8 s | 11.8 and 11.1 s | 3.6 and 2.4 s | 19.0 and 17.0 s | 53.3 C |
| Keaton Beach | 3.4 to 10.6 s | 21.2 s | 4.3 s | 29.6 s | 52.1 C |
| Steinhatchee | 3.1 to 14.3 s | 20.3 s | 3.2 s | 31.5 s | 53.4 C |

All 48 checks came back. All four briefs passed the number check the first time. Highest GPU memory: 2,056 MiB.

**Claude's calls against the labels made earlier** (`test/compare.py`; those labels were also made by Claude by eye, so this is not a check on the ground):

| Town | Same | Different | Seen by eye afterwards |
|---|---|---|---|
| Horseshoe Beach, both runs | 12 of 12 | 0 | the calls were the same in both runs |
| Keaton Beach | 7 of 12 | 5 | buildings 14, 140, 164, 173, 174 |
| Steinhatchee | 9 of 12 | 3 | buildings 16, 188, 400 |

Most differences are buildings that are badly damaged or shifted a few meters, where "gone" and "standing" are hard to tell apart. For 14 and 400 Claude's call fits the photos better than the label; for 16 and 173 the label fits better; 140, 164, 174 and 188 could go either way. Partly standing or shifted buildings are the checker's weak spot.

**Runs without Claude** (single runs):

| Town | Scoring | Buildings a second | Filing in GeoNeMo | Whole run | Listed |
|---|---|---|---|---|---|
| Keaton Beach, two runs | 2.5 and 2.7 s | 70 and 64 | 4.4 and 4.9 s | 5.2 and 5.5 s | 68 both times |
| Horseshoe Beach | 2.0 s | 70 | 5.2 s | 5.8 s | 22 |
| Steinhatchee | 6.1 s | 70 | 14 s | 15 s | 69 |
| Suwannee | 5.5 s | 71 | 12.5 s | 13.6 s | 17 |
| Cedar Key | 4.4 s | 64 | 6.9 s | 7.9 s | 5 |
| Dekle Beach | 0.4 s | 43 | 0.5 s | 2.0 s | 5 |

- Each building is two photos. Filing starts with the first scores and overlaps with the scoring, so the times don't add up.
- Loading the model: 6 to 11 s, once per start. GeoNeMo is up after 3 to 5 s.
- Highest GPU memory, all programs: 2,056 MiB. Highest temperature: 65.7 C. No new GPU driver error.
- Against the coast run's saved scores for the same buildings: no rank differs by more than 0.004. Two of 1,432 buildings fall on the other side of 0.3 (one in Horseshoe Beach, one in Steinhatchee).
- **The checker can't leave its folder** (`test/test_folder.py`, real calls with the demo's own flags): it read a control file in its folder, and was refused a file in the folder beside it by absolute path, `..\`, `../`, a path through its own folder, and WSL's path.
- Also tested: the page opens by itself in the browser, and Ctrl+C, sent to the window by a script, stops everything (while no run was going; Ctrl+C in the middle of a run was not tested).
- Failing checks and refused briefs didn't happen in the real runs. They were tested only with `test/standin.py`, which makes its answers up. Pictures of those tests are in `shots/test-with-standin` and carry a yellow bar.

## Limits

- A listed building is a lead to check, not a damage finding. The photos don't show what caused a loss. Nobody checked on the ground. Never quote the number listed as a damage count.
- Buildings under 40 m2 or without a whole photo in both months are not checked. The list misses some. Partial damage and flooding don't show.
- GPU safety: the start is refused above 600 MiB already in use. The coast run's watcher ends the GPU program above 8.8 GB (all programs) or 85 C, and at a new driver error in Windows' logs, which it reads after each run. A stop leaves `/opt/hurricane-live/coast/GPU_STOP.txt`, and the demo won't start until someone has read and removed it. It rests 60 s after about 105 s of GPU work, and keeps Windows awake while it runs.
- The page asks Google Fonts for its typeface and falls back to Arial without internet. Everything else is local, except the Claude calls, which send the pictures, or the counts and street names, to Claude.

## What another machine needs

This demo has only run on the laptop dellGPU. A fresh copy of the repository is not enough. It also needs:

- **The storm photos and map data**, in `/opt/coast-damage`. The steps in `../hurricane/coast/run.sh` fetch them from NOAA and Overture: `tiles`, `maps`, `geometry`, `towns`, `plan`, `photos`, `results`, then `august`, with `COAST_DATA` set to that folder. The whole run downloads about 90 GB and needs about 45 GB of disk. Filling this demo from a fresh run has not been tried. The demo also expects the Python environment in `/opt/coast-damage/venv`; `../hurricane/coast/setup.sh` makes one in its own folder.
- **The label files**, in `coast-damage/handoff/labels/`. They are held back while the repository is public. `prepare.py` reads them, and so do some of the steps above, `august` among them.
- **The coast scripts and scorers where the demo looks for them:** copy `hurricane/coast/scripts/` and `hurricane/coast/scorers/` to `coast-damage/handoff/`. `coast-damage/scripts/coast.py`, which watches the GPU, is in the repository at its place.
- **GeoNeMo with its own Postgres**, in `/opt/geonemo-trial`. `../image-search/agent-trial/geonemo/setup.sh` installs both. It expects a copy of GeoNeMo's source in `/opt/geonemo-search/src/GeoNeMo`, and `uv` and `micromamba` in `/opt/cugeo/tools/bin` or on the path.
- **The Clay model** (`clay-v1.5.ckpt`, 5.2 GB), in the Hugging Face cache folder named in `live.sh`.
- **Claude's command line, signed in,** for the checks and the brief. The scoring and the records work without it.
- **Windows with WSL (`Ubuntu-24.04`).** The start scripts are written for that. A Linux server, such as one with an L4, needs changes to how the demo is started, where it finds `nvidia-smi` and Claude, and the GPU limits in `live.sh`.

## Files

| File | What |
|---|---|
| `start-live.ps1`, `stop-live.ps1`, `sign-in-claude.ps1` | what a person runs. `find-claude.ps1` finds the command line |
| `live.sh`, `stop-live.sh`, `stack.sh` | the same inside WSL; `stack.sh` starts GeoNeMo and its Postgres |
| `prepare.py` | collects the towns' photos from `/opt/coast-damage`, once |
| `gpu.py`, `server.py`, `claude_calls.py`, `page.html` | scoring; the run and the records; the Claude calls and number check; the page |
| `test/` | `run_town.py` (one run, times, comparison with saved scores), `compare.py` (Claude's calls beside the labels), `test_folder.py`, `shots.py`, `test_brief.py`, the stand-in |
| `shots/` | screenshots; `shots/real` is Horseshoe Beach with real answers |
| `video-capture/` | one real run saved for the explainer video: events, records, pictures. Exact locations of private property, so not for a public repository |
| `ref/` | the earlier saved demo this follows |

**Not in the repository:** `shots/`, `video-capture/`, `ref/` and the run folders. They are held back while the repository is public, because they show the places of single damaged buildings. The label files that `prepare.py` and `test/compare.py` read are held back too (`../hurricane/README.md`).

Data, records and logs are in WSL `Ubuntu-24.04` at `/opt/hurricane-live`. It reads, and never writes, `coast-damage`, `/opt/coast-damage`, `/opt/geonemo-search` and `/opt/geonemo-trial`, and needs all four.
