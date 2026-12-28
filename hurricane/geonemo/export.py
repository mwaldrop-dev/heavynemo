"""Export what the page shows. Calls, reasons, times and briefs come only from the knowledge base; shapes come from the page's own data."""
import json
from common import *
from geonemo.client.artifacts import stable_artifact_id
R = {m['artifact_id']: m for m in records()}; pg = json.load(open('/tmp/gn/demo/shapes.json'))
tag = lambda m: next(t for t in m['tags'] if t in WORDS)
for t in pg:
    t['f'] = R[stable_artifact_id(f"{PROJECT}/finder/{t['key']}/0")]['created_at']; t['c'] = {}
    for i, b in enumerate(t['b']):
        f = R[stable_artifact_id(f"{PROJECT}/finder/{t['key']}/{i}")]; assert tag(f) == ('gone' if b[3] > .5 else 'standing')
        c = R.get(stable_artifact_id(f"{PROJECT}/checker/{t['key']}/{i}"))
        if c: t['c'][i] = [tag(c), c['summary'], f['artifact_id'], c['artifact_id'], f['artifact_id'] in (c.get('supersedes') or [])]
br = []
for n in ('1b', 2):
    m = R[stable_artifact_id(f'{PROJECT}/brief/{n}')]; br.append(dict(id=m['artifact_id'], title=m['title'], text=m['summary'], n=len(m['derived_from']), at=m['created_at']))
# a superseded original must still open, unchanged
s = [x for t in pg for x in t['c'].values() if x[4]]; assert all(gkb.get(x[2]) for x in s)
json.dump(dict(towns=pg, briefs=br, records=len(R)), open('/tmp/gn/demo/data.json', 'w'), separators=(',', ':'), ensure_ascii=False)
print(len(R), 'records;', len(s), 'corrected originals still open'); print(json.dumps(br, indent=1))
