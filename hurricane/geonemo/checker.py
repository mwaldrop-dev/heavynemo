"""Checker: Claude looked at the photo pairs of every building the finder tagged unsure, without seeing scores.
These are its written calls. Each is published beside the finder's record; a changed call supersedes it."""
import sys, json
from common import *
from geonemo.client import ArtifactDraft, EvidenceRef, Source
from geonemo.client.artifacts import stable_artifact_id
key = sys.argv[1]; T = TOWNS[key]
G, S, U = 'gone', 'standing', 'unclear'
CALLS = {'kb': {
 3: (S, 'The whole roof is in place.'), 21: (U, 'A smaller roof is in place of the earlier one. It may be partly damaged.'),
 23: (S, 'The whole roof is in place.'), 31: (S, 'The long white roof is in place.'),
 59: (U, 'Only a bare roof frame shows, and the 2023 photo is too dark to compare.'), 76: (U, 'A parked trailer sits here, so it may not be a building.'),
 106: (U, 'Half the roof is missing, and trees hide the rest.'), 120: (G, 'The roof is gone and only the deck is left.'),
 135: (S, 'The roof is in place under trees.'), 138: (S, 'The roof is in place under trees.'),
 151: (G, 'Only a slab is left. It looks much the same in 2023, so it was probably gone before Helene.'),
 152: (S, 'The roof is in place, with debris all around.'), 154: (U, 'The photo is too bright to see the roof clearly.'),
 156: (U, 'The house is tilted and has shifted. Someone needs to look at it.'), 161: (G, 'Only a bare slab is left.'),
 164: (U, 'A small roof is tilted and has shifted.'), 167: (U, 'About half the roof has collapsed.'),
 175: (U, 'The roof is a different color and in a slightly different place.'), 179: (G, 'Only the slab and debris are left.'),
 183: (U, 'About a quarter of the roof is missing.'), 185: (G, 'The roof has folded and dropped to the ground.'),
 190: (G, 'The roof is crumpled beside an open floor.'), 191: (G, 'Only a bare slab is left.'),
 193: (U, 'A roof of a different color sits on top of debris.'), 200: (S, 'The roof is in place, with some of its covering stripped.'),
 201: (U, 'It was an open frame in 2023 and still is.'), 202: (U, 'About half the roof is missing.'),
 204: (U, 'The roof was already stripped in 2023, and debris covers part of it now.'), 207: (S, 'The roof is in place, with debris all around.'),
 218: (S, 'The roof is in place.'), 245: (S, 'Two storage tanks are here and look unchanged.')},
 'hb': {12: (G, 'Only a bare slab is left.'), 14: (U, 'The roof is gone, but the floor and some framing remain.'),
 23: (S, 'The roof is in place, with debris beside it.'), 51: (S, 'The roof is in place.'), 59: (U, 'The outline covers a walkway, not a building.'),
 107: (U, 'Part of the front has collapsed.'), 109: (G, 'Only a bare slab is left. It was already a pile of rubble in 2023.'),
 121: (U, 'About a third of the building is missing.'), 124: (S, 'The roof is in place under trees.'), 128: (S, 'The roof is in place.'),
 131: (S, 'The outline is off to one side. The building beside it is standing.')}}[key]
todo = {m['subject'].split('-')[1]: m for m in records() if 'finder' in m['tags'] and 'unsure' in m['tags'] and m['subject'].startswith(f'building:{key}-')}
assert {int(i) for i in todo} == set(CALLS), sorted({int(i) for i in todo} ^ set(CALLS))
n = {'confirmed': 0, 'changed': 0}
for i, (call, why) in CALLS.items():
    f = todo[str(i)]; was = 'gone' if 'gone' in f['tags'] else 'standing'; same = call == was
    d = ArtifactDraft(kind='assertion', project_id=PROJECT, artifact_id=stable_artifact_id(f'{PROJECT}/checker/{key}/{i}'),
        title=f"{T['name']} building {i} {WORDS[call]}", summary=why, source=Source('damage-checker', 'claude'),
        confidence=.5 if call == U else .9, finding=f"{why} The finder's call was that it {WORDS[was]}.",
        evidence=[EvidenceRef(**{k: e.get(k) for k in ('uri', 'role', 'media_type', 'sha256')}) for e in f['evidence']],
        geometry=f['geometry'], subject=f['subject'], place_names=f['place_names'], valid_time=f['valid_time'],
        supersedes=[] if same else [f['artifact_id']], relations=[] if not same else [dict(type='confirms', target=f['artifact_id'])],
        limitations=['Judged by eye from two aerial photos, not on site.'], tags=['checker', call])
    gkb.contribute(d); n['confirmed' if same else 'changed'] += 1
print(T['name'], n)
