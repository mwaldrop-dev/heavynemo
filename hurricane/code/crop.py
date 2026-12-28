import json,rasterio,numpy as np,shapely
from rasterio.windows import from_bounds
from PIL import Image,ImageDraw
F=json.load(open('kb_fp.json')); T={}
import glob,re
for p in glob.glob('202*_08*.tif'):
    T.setdefault(p[:4],[]).append(rasterio.open(p))
def crop(y,cx,cy,m=40,px=256):
    dx=m/2/(111320*np.cos(np.radians(cy)));dy=m/2/110900; acc=np.zeros((3,px,px),np.uint8);cov=np.zeros((px,px),bool)
    for s in T[y]:
        b=s.bounds
        if cx+dx<b.left or cx-dx>b.right or cy+dy<b.bottom or cy-dy>b.top: continue
        a=s.read(window=from_bounds(cx-dx,cy-dy,cx+dx,cy+dy,s.transform),out_shape=(s.count,px,px),boundless=True,fill_value=0,resampling=rasterio.enums.Resampling.average)
        v=a[:3].any(0)&~cov; acc[:,v]=a[:3][:,v]; cov|=v
    return np.moveaxis(acc,0,2),cov.mean()
rows=[]
for i,(id,src,w) in enumerate(F):
    g=shapely.from_wkt(w); c=g.centroid; area=g.area*111320*np.cos(np.radians(c.y))*110900
    if area<40: continue
    a,ca=crop('2023',c.x,c.y); b,cb=crop('2024',c.x,c.y)
    if ca<.95 or cb<.95: continue
    rows.append(dict(id=id,src=src,x=c.x,y=c.y,area=area,wkt=w)); 
    n=len(rows)-1; np.save(f'chips/{n:03d}.npy',np.stack([a,b]))
json.dump(rows,open('rows.json','w')); print(len(F),len(rows))
