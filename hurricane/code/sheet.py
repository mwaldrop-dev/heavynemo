import json,numpy as np,shapely
from PIL import Image,ImageDraw,ImageFont
R=json.load(open('rows.json')); f=ImageFont.load_default(20); P=6;Q=5
for k in range(0,len(R),P*Q):
    W=Image.new('RGB',(P*320,Q*170),'white')
    for j,r in enumerate(R[k:k+P*Q]):
        n=k+j;a=np.load(f'chips/{n:03d}.npy'); g=shapely.from_wkt(r['wkt']); s=256/40
        pts=[(128+(x-r['x'])*111320*np.cos(np.radians(r['y']))*s,128-(y-r['y'])*110900*s) for x,y in (g if g.geom_type=='Polygon' else max(g.geoms,key=lambda q:q.area)).exterior.coords]
        for t in(0,1):
            m=Image.fromarray(a[t]);ImageDraw.Draw(m).line(pts,fill='yellow',width=2);W.paste(m.resize((156,156)),((j%P)*320+t*158,(j//P)*170))
        ImageDraw.Draw(W).text(((j%P)*320+4,(j//P)*170+2),str(n),fill='red',font=f,stroke_width=2,stroke_fill='white')
    W.save(f'sheet{k//(P*Q):02d}.jpg',quality=88)
