import sys,re
import numpy as np, rasterio
from PIL import Image
d='/tmp/s2/T18TWL_20261120T155549_'
out=np.empty((10980,10980,3),np.uint8);zero=None
lut=(np.clip((np.arange(65536,dtype=np.float32)-1000)/2500,0,1)**.6*255).astype(np.uint8)
for i,b in enumerate(('B04','B03','B02')):
    with rasterio.open(d+b+'_10m.jp2') as r: a=r.read(1)
    z=(a==0); zero=z if zero is None else zero|z
    out[...,i]=lut[a]; print(b,flush=True)
np.save('/tmp/s2/rgb.npy',out)
p=zero[:10944,:10944].reshape(171,64,171,64).sum((1,3))
n=p[:-1,:-1]+p[1:,:-1]+p[:-1,1:]+p[1:,1:]
print(n.shape,n.size,[(t,int((n<=t*16384).sum())) for t in (0,.05,.1,.2)],int((n<.1*16384).sum()))
np.save('/tmp/s2/n.npy',n)
Image.fromarray(out).resize((1600,1600),Image.BOX).save('/tmp/s2/small.jpg',quality=88)
