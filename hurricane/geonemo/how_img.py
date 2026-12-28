"""Pictures for the How it works view, all from the real run for Keaton Beach building 156."""
import json,numpy as np,rasterio
from PIL import Image
r=json.load(open('/tmp/eriw/rows.json'))[156];O='/tmp/eriw/page/img/'
f=rasterio.open('/tmp/eriw/20240928a_0833600_294930.tif');b=f.bounds
a=f.read([1,2,3],out_shape=(3,900,900),resampling=rasterio.enums.Resampling.average);Image.fromarray(np.moveaxis(a,0,2)).save(O+'how-tile.jpg',quality=80)
print('tile',f.width,f.height,'pixel m',f.res[0]*111320*np.cos(np.radians(r['y'])),f.res[1]*110900,'house at',(r['x']-b.left)/(b.right-b.left),(b.top-r['y'])/(b.top-b.bottom),'empty share',float((a==0).all(0).mean()))
s=Image.open(O+'kb-p15.jpg').crop((0,1800,600,2100));s.crop((0,0,300,300)).save(O+'how-before.jpg',quality=88);s.crop((300,0,600,300)).save(O+'how-after.jpg',quality=88)
e=np.load('/tmp/eriw/emb_clay128.npy')[156,1,1024:];lo,hi=np.percentile(e,[2,98]);t=np.clip((e-lo)/(hi-lo),0,1).reshape(16,64)[...,None]
Image.fromarray((np.array([18,38,44])*(1-t)+np.array([255,196,120])*t).astype(np.uint8)).save(O+'how-numbers.png');print(len(e),'numbers, first',e[:4])
print(json.load(open('/tmp/gn/demo/shapes.json'))[0]['b'][156])
