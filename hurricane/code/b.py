import json,time,numpy as np,pyarrow.dataset as ds,pyarrow.compute as pc
from pyarrow import fs
R=json.load(open('tiles.json')); D=0.0125
u={(r[2],r[3]) for r in R}
x0,x1,y0,y1=min(a for a,_ in u),max(a for a,_ in u)+D,min(b for _,b in u)-D,max(b for _,b in u)
t=time.time()
s=fs.S3FileSystem(anonymous=True,region='us-west-2')
d=ds.dataset('overturemaps-us-west-2/release/2026-12-16.0/theme=buildings/type=building/',filesystem=s)
f=lambda *a:pc.field(*a)
tb=d.to_table(columns={'x':f('bbox','xmin'),'X':f('bbox','xmax'),'y':f('bbox','ymin'),'Y':f('bbox','ymax')},filter=(f('bbox','xmin')>x0)&(f('bbox','xmin')<x1)&(f('bbox','ymin')>y0)&(f('bbox','ymin')<y1))
x=(tb['x'].to_numpy()+tb['X'].to_numpy())/2;y=(tb['y'].to_numpy()+tb['Y'].to_numpy())/2
m=np.zeros(len(x),bool)
for W,N in u: m|=(x>=W)&(x<W+D)&(y<=N)&(y>N-D)
np.save('bld.npy',np.c_[x,y][m]); print('box',len(x),'under photos',m.sum(),'unique tiles',len(u),round(time.time()-t),'s')
