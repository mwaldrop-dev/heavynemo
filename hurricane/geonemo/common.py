"""Shared pieces for the damage demo's three roles, all working through GeoNeMo's knowledge base."""
import os
for k in ('HTTP_PROXY','HTTPS_PROXY','http_proxy','https_proxy','ALL_PROXY','all_proxy'): os.environ.pop(k, None)
from geonemo.client import ArtifactQuery
from geonemo.client.client import GeoNeMoClient

PROJECT = 'helene-damage'
TOWNS = {'kb': dict(name='Keaton Beach', dir='', flight='20240928a', day='2024-09-28', label='September 28, 2024'),
         'hb': dict(name='Horseshoe Beach', dir='hb/', flight='20241002c', day='2024-10-02', label='October 2, 2024')}
WORDS = {'gone': 'looks gone', 'standing': 'is standing', 'unclear': "can't be called from the photos"}
gkb = GeoNeMoClient('http://127.0.0.1:8101', project_id=PROJECT, timeout=30).gkb

def records(town=None):
    """Every record in the project, read back from the knowledge base."""
    r = gkb.query(ArtifactQuery(project_id=PROJECT, limit=500))
    arts = [h.metadata if hasattr(h, 'metadata') else h for h in r.hits]
    if len(arts) >= 500: raise SystemExit('query limit reached')
    return arts
