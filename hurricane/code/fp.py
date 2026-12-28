import pyarrow.dataset as ds,pyarrow.compute as pc,json,shapely,collections
from pyarrow import fs
s=fs.S3FileSystem(anonymous=True,region='us-west-2'); f=lambda *a:pc.field(*a)
d=ds.dataset('overturemaps-us-west-2/release/2026-12-16.0/theme=buildings/type=building/',filesystem=s)
t=d.to_table(columns=['id','geometry','sources'],filter=(f('bbox','xmin')>-83.6)&(f('bbox','xmin')<-83.575)&(f('bbox','ymin')>29.7875+.025)&(f('bbox','ymin')<29.85)).to_pylist()
print(len(t),collections.Counter((r['sources'][0]['dataset'],str(r['sources'][0].get('update_time'))[:10]) for r in t).most_common(12))
json.dump([[r['id'],r['sources'][0]['dataset'],shapely.from_wkb(r['geometry']).wkt] for r in t],open('kb_fp.json','w'))
