"""Finder: publish one record per building from the image model's scores."""
import sys, json, glob, hashlib, os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import urllib.request
import numpy as np
from shapely import wkt
from shapely.geometry import mapping
from common import *
from geonemo.client import ArtifactDraft, EvidenceRef, Source
from geonemo.client.artifacts import Measure, stable_artifact_id
key = sys.argv[1]; T = TOWNS[key]; W = '/tmp/eriw/' + T['dir']
rows = json.load(open(W + 'rows.json'))
page = next(t for t in json.load(open('/tmp/gn/demo/shapes.json')) if t['key'] == key)
tiles = json.load(open('/tmp/gn/demo/tiles.json'))
def evidence(r):
    out = []
    for role, day in (('before', '20230831a'), ('after', T['flight'])):
        hit = [t for t in tiles if t['flight'] == day and t['town'] == key and t['b'][0] <= r['x'] <= t['b'][2] and t['b'][1] <= r['y'] <= t['b'][3]]
        out += [EvidenceRef(uri=t['url'], role=role, media_type='image/tiff', sha256=t['sha256']) for t in hit]
    return out
def one(i):
    r, b = rows[i], page['b'][i]; p = b[3]; call = 'gone' if p > .5 else 'standing'; where = b[2] or 'no named road nearby'
    ev = evidence(r); assert {e.role for e in ev} == {'before', 'after'}, (i, ev)
    d = ArtifactDraft(kind='inference', project_id=PROJECT, artifact_id=stable_artifact_id(f'{PROJECT}/finder/{key}/{i}'),
        title=f"{T['name']} building {i} {WORDS[call]}", summary=f"{where}, {T['name']}: the image model says this building {WORDS[call]}.",
        source=Source('damage-finder', 'clay-v1.5+logreg'), confidence=round(max(p, 1 - p), 3),
        finding=f"The building {WORDS[call]} in the {T['label']} photo. Model score for gone: {p:.3f}.",
        evidence=ev, geometry=mapping(wkt.loads(r['wkt'])), subject=f"building:{key}-{i}", place_names=[T['name']] + ([b[2]] if b[2] else []),
        valid_time={'from': T['day'] + 'T00:00:00Z', 'to': None}, measures={'gone_score': Measure(p, method='logistic regression on Clay v1.5 features')},
        limitations=['Scored from the after photo only.', "Doesn't grade partial damage.", 'The before photo is from the day after Hurricane Idalia, so the cause of a loss is unknown.'],
        tags=['finder', call] + (['unsure'] if .3 < p < .7 else []))
    return gkb.contribute(d).artifact_id
with ThreadPoolExecutor(6) as ex: ids = list(ex.map(one, range(len(rows))))
print(T['name'], 'published', len(ids), 'distinct', len(set(ids)))
