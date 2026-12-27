# How the kinds are tested (written 2026-12-26, before any result was seen)

Data: the 28,524 squares of the demo (1.28 km, overlapping by half) with the demo's own adjusted fingerprints, and `known_sites.json`.

Sites
- A site is placed by its one point. Sites without a square under them are left out.
- `power_plant` is split by name: `solar` (Solar, CSG, Hybrid, FFP, Mount Hope, Middletown NY, Westtown NY), `fuel_plant` (a fixed list in
  `test_kinds.py`); unnamed and unclear ones are left out.
- `very_large_buildings`: at least 3 buildings over 10,000 m2, each within 300 m of the next, from the demo's own building table.

One split
1. The kind's sites are shuffled and halved: a practice half and a scoring half.
2. Examples: 10 sites from the practice half (all of it if it has fewer). An example's square is the one whose centre is closest to its point.
3. Three ways to ask: **single** (each example alone, averaged over them), **averaged** (mean of the example fingerprints, scaled to length 1),
   and **largest** (as averaged, but the 10 largest sites of the practice half, where areas are known).
4. Squares that overlap any example, or contain the point of any practice site, are taken out for all of these. So no way of asking is scored on
   a square it was shown, and a practice site is never counted as a mistake. For `largest` its own examples are taken out in the same way.
5. The rest is ranked; squares overlapping a better one are dropped, as on the page.

Scores, over 20 splits (random seed 20261226), as mean and lowest to highest:
- hits: share of the top 25 and top 50 that contain the point of a scoring-half site;
- the same share for squares in random order, 20 draws a split;
- found: share of scoring-half sites, not in a taken-out square, that are in one of the top 100 squares.

A kind goes to the picture check if, with **averaged**:
- top 25 hits are at least 3 times random, and
- hits are at least a third of what was possible (25, or the number of scoring sites if smaller).

Picture check: split number 1's averaged query, every one of its first 25 squares without a listed site. Sorted by eye, strictly, into right kind
but not listed, wrong, can't tell. A square counts as listed if a site's point is in it, or if a circle with the site's area around its point
reaches into it.

A kind goes into the demo if at least half of the top 25 are listed or clearly right by eye. The same 10 examples are then used in the demo.
Kinds that fail are named. The limits above will not be changed after seeing results.
