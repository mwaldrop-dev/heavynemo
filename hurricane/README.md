# Hurricane damage demo

After a hurricane, find the homes that are gone in the aerial photos NOAA takes in the following days, and list where crews should look first.
The example is Hurricane Helene (September 2024) in two Florida towns, Keaton Beach and Horseshoe Beach.

The demo covers two towns in detail. A larger run compared 6,335 buildings in the Big Bend area with photos taken seven weeks before the storm, and listed
271 structures that stood in August 2024 and were gone, wrecked or off their spot after Helene.

**Held back while the repository is public,** because they give the places of single damaged buildings: `coast/reference/big-bend-gone-after-helene.csv`,
`coast/labels/`, `labels/`, both `rows.json` files in `code/`, and `knowledge-base.tar.gz` and `database.sql.gz` in `geonemo/`. The pages work without them; some
scripts need them. They go back in once the repository is private.

| Folder | What |
|---|---|
| `page/` | the demo page, a replay of saved results. `../showcase/` has it joined with the satellite search |
| `code/` | preparing the photos and buildings, image features, the hand-made labels for both towns, and the accuracy tests |
| `geonemo/` | the steps that use GeoNeMo's knowledge base (finder, checker, briefs), with saved records. Its `README.md` says how to rerun them |
| `coast/` | the coast run: scripts, trained scorers and the Big Bend list. The list comes from Overture outlines, so the Open Database License applies |
| `labels/` | three samples of coast buildings labeled by eye: S standing, E empty ground, D wreckage or slab, U cannot tell. Claude made these labels |

To open a page: `python3 -m http.server --bind 127.0.0.1 8000` in `page/` or `../showcase/`, then http://localhost:8000.

## What was measured

Trained on Keaton Beach only, then tested on Horseshoe Beach: 23 of 24 gone homes found and 1 of 92 standing homes wrongly flagged. Another
24 could not be judged by eye and are left out.

In coast sample 1, building b14309d1 was changed from D to U after its effect on the accuracy figures was known. Report coast accuracy both ways.

Big Bend: 608 of the 6,335 buildings were listed by the model and all 608 were looked at by eye (by Claude, with no check on the ground). 271 were gone, wrecked or
moved, 112 could not be told, and 36 were badly damaged and not counted. The list misses some, and how many is not known.

Whole coast: 603,638 buildings were scored in 2 h 11 min on a laptop GPU, safety pauses included. Outside the Big Bend the flagged places mostly look like old
empty lots, so those results are not used.

## Say it carefully

- For the 271, say "structures" (many are carports, sheds or boathouses) that "stood in August, gone after Helene".
- Say "gone", not "destroyed by Helene". For the two towns, the older photos are from August 2023, so some homes may have been lost to Hurricane Idalia or removed since.
- Do not give a damage count for the whole coast. The towns' own counts use older photos and a different area, so they do not add up to the 271.
- The image model (Clay) is what needs a GPU here, not cuGeo.
- Homes without a building outline in Overture are missed, mostly in the southwest of Horseshoe Beach.

## Known gaps

- Several scripts hold paths from the workspace where they were written (`/tmp/eriw`, `/tmp/gn`, `/home/user`). Change them before a rerun.

## Sources

Aerial photos: NOAA (public bucket `noaa-eri-pds`). Older photos for the coast samples: USDA NAIP. Building outlines: © OpenStreetMap contributors,
Overture Maps Foundation, under the Open Database License. The Clay model is not included; its license statements conflict (`../kit/README.md`).
