"""Brief writer: Claude's text, written after reading read.py's output. Every number is checked against the records before publishing."""
import sys, collections
from common import *
from geonemo.client import ArtifactDraft, Source
from geonemo.client.artifacts import stable_artifact_id
no, keys, title, text, checks, follows = {
 '1': (1, ['kb'], 'Keaton Beach, from the September 28 photos',
  "Start on Ezell Beach Road, where 11 of 13 buildings look gone. Across Keaton Beach, 72 of 250 look gone. Beach Road, Cedar Island Road and County Road 459 have 6 each. Another 14 can't be called from the photos and need a visit, including a tilted house on County Road 459.",
  {('kb', 'gone'): 72, ('kb', 'unclear'): 14, ('kb', 'n'): 250, ('kb', 'Ezell Beach Road', 'gone'): 11, ('kb', 'Ezell Beach Road', 'n'): 13, ('kb', 'Beach Road', 'gone'): 6, ('kb', 'Cedar Island Road', 'gone'): 6, ('kb', 'County Road 459', 'gone'): 6}, None),
 '1b': ('1b', ['kb'], 'Keaton Beach, from the September 28 photos',
  "Start on Ezell Beach Road, where 11 of 13 buildings look gone. Across Keaton Beach, 72 of 250 look gone. Jody Morgan Road, Beach Road, Cedar Island Road and County Road 459 have 6 each. Another 14 can't be called from the photos and need a visit, including a tilted house on County Road 459.",
  {('kb', 'gone'): 72, ('kb', 'unclear'): 14, ('kb', 'n'): 250, ('kb', 'Ezell Beach Road', 'gone'): 11, ('kb', 'Ezell Beach Road', 'n'): 13, ('kb', 'Jody Morgan Road', 'gone'): 6, ('kb', 'Beach Road', 'gone'): 6, ('kb', 'Cedar Island Road', 'gone'): 6, ('kb', 'County Road 459', 'gone'): 6}, None),
}.get(sys.argv[1]) or __import__('brief2').B
R = records(); old = {x for m in R for x in m.get('supersedes') or []}; echo = {m['artifact_id'] for m in R if any(r['type'] == 'confirms' for r in m.get('relations') or [])}
got = collections.Counter(); use = []
for m in R:
    if not (m.get('subject') or '').startswith('building:') or m['artifact_id'] in old | echo: continue
    k = m['subject'][9:11]; c = next(t for t in m['tags'] if t in WORDS); s = (m['place_names'] + ['-'])[1]
    if k not in keys: continue
    for q in ((k, c), (k, 'n'), (k, s, c), (k, s, 'n')): got[q] += 1
    if c != 'standing': use.append(m['artifact_id'])
bad = {q: (v, got[q]) for q, v in checks.items() if got[q] != v}; assert not bad, bad
d = ArtifactDraft(kind='assertion', document_type='summary', project_id=PROJECT, artifact_id=stable_artifact_id(f'{PROJECT}/brief/{no}'), title=title, summary=text,
    source=Source('damage-brief-writer', 'claude'), confidence=.8, finding=text, derived_from=use, supersedes=[stable_artifact_id(f'{PROJECT}/brief/1')] if no == '1b' else [],
    relations=[dict(type='follows', target=stable_artifact_id(f'{PROJECT}/brief/{follows}'))] if follows else [], place_names=[TOWNS[k]['name'] for k in keys], tags=['brief'],
    limitations=['Covers only buildings on the Overture map.', 'Based on aerial photos, with no visits or damage records.', "Doesn't say what caused a loss."])
r = gkb.contribute(d); print(r.artifact_id, 'built from', len(use), 'records')
