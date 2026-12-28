import pyarrow.dataset as ds,pyarrow.compute as pc,json,shapely
from pyarrow import fs
s=fs.S3FileSystem(anonymous=True,region='us-west-2'); f=lambda *a:pc.field(*a)
d=ds.dataset('overturemaps-us-west-2/release/2026-12-16.0/theme=transportation/type=segment/',filesystem=s)
o={}
for n,(a,b,c,e) in {'kb':(-83.605,-83.57,29.805,29.855),'hb':(-83.305,-83.26,29.42,29.46)}.items():
    t=d.to_table(columns=['geometry','names','class','subtype'],filter=(f('bbox','xmax')>a)&(f('bbox','xmin')<b)&(f('bbox','ymax')>c)&(f('bbox','ymin')<e)).to_pylist()
    o[n]=[[(r['names'] or {}).get('primary'),r['class'],shapely.from_wkb(r['geometry']).wkt] for r in t if r['subtype']=='road']
    print(n,len(o[n]),sorted({x[0] for x in o[n] if x[0]}))
json.dump(o,open('roads.json','w'))
