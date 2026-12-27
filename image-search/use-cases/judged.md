# Picture check, 2026-12-26 (my judgement by eye at 10 m per pixel, not ground truth)

First 25 squares of split 1's query, in `sheets/`. "Listed" as defined in `method.md`, here also counting practice sites that are not examples.

| Kind | Query | Listed | Unlisted: right | wrong | can't tell | Listed or right |
|---|---|---|---|---|---|---|
| Golf courses | averaged | 23 | 2 (2, 4) | 0 | 0 | 25 of 25 |
| Quarries | averaged | 19 | 2 (14, 17) | 2 (20, 25) | 2 (15, 22) | 21 of 25 |
| Industrial areas | largest | 18 | 3 (9, 14, 19) | 1 (11, stadium) | 3 (7, 13, 17) | 21 of 25 |
| Farmland | largest | 22 | 3 (1, 3, 21) | 0 | 0 | 25 of 25 |
| Interchanges | averaged | 11 | 0 | 13 | 1 (14) | 11 of 25: fails |

Interchanges: the matches are dense city blocks, often with a highway. The junctions are there because the city has many, not because the picture was
recognised.

Departure from `method.md`: industrial (29%) and farmland (21%) missed the rule with the averaged query (33% needed). They reach 37% and 34% with
`largest`, a way of asking planned beforehand but not named in the rule. They were looked at for that reason, after seeing the numbers.
`very_large_buildings` was in the same position (30% and 37%) and was left out: the building table answers that question directly.

"Right but not listed" can also mean a listed place whose point lies elsewhere: only points, not outlines, were available for this check.

# Marks against the outlines, 2026-12-26 (`sheets/marks.jpg`, again my judgement by eye)

All 6 squares marked "Not on this map: check", out of 100 in the four lists:

| Place | What the map lists most | By eye |
|---|---|---|
| Quarry 14 | nature reserve, 18% | clearly looks like a quarry |
| Quarry 17 | nothing | clearly looks like a quarry |
| Industrial 14 | commercial, 57% | clearly looks industrial |
| Quarry 15 | construction | can't tell |
| Quarries 20, 25 | | wrong: road or interchange with buildings |

"On the map" with the least cover, the ones most likely to be marked because of a neighbour: quarries 7, 8, 11, 16, farmland 10, 15 and golf 4, 5 look correctly
marked. Industrial 9 and 13 count as on the map with only 2% covered (mostly park or commercial), and industrial 11 is the stadium area at 9%. So "On the map"
means that some land of the kind is inside the square, not that it fills it.
