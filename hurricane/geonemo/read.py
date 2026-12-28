"""What the brief writer sees: current calls read back from the knowledge base, nothing else."""
import sys, collections
from common import *
R = records(); old = {x for m in R for x in m.get('supersedes') or []}
conf = {r['target'] for m in R for r in m.get('relations') or [] if r['type'] == 'confirms'}
print('records', len(R), 'superseded', len(old))
for key in sys.argv[1:]:
    cur = [m for m in R if (m.get('subject') or '').startswith(f'building:{key}-') and m['artifact_id'] not in old and m['artifact_id'] not in {a['artifact_id'] for a in R if any(r['type'] == 'confirms' for r in a.get('relations') or [])}]
    c = collections.Counter(next(t for t in m['tags'] if t in WORDS) for m in cur); print(TOWNS[key]['name'], len(cur), dict(c))
    st = collections.defaultdict(collections.Counter)
    for m in cur: st[(m['place_names'] + ['(no named road)'])[1]][next(t for t in m['tags'] if t in WORDS)] += 1
    for s, k in sorted(st.items(), key=lambda x: -x[1]['gone'])[:9]: print('  ', s, dict(k))
    print('   to visit:', [(m['subject'], m['summary']) for m in cur if 'unclear' in m['tags']])
