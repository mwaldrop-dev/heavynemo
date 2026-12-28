import json,numpy as np
from PIL import Image,ImageDraw
from rasterio.warp import transform
import re
O='/home/user/geonemo-showcase/img/'
rgb=np.load('/tmp/s2/rgb.npy',mmap_mode='r');pl=json.load(open('/tmp/s2/places.json'))
x=open('/tmp/s2/MTD_TL.xml').read();g=re.search(r'<Geoposition resolution="10">\s*<ULX>(-?\d+)</ULX>\s*<ULY>(-?\d+)</ULY>',x);ux,uy=int(g[1]),int(g[2])
for q in pl:
    lon,lat=transform('EPSG:32618','EPSG:4326',[ux+10*(m[2]+64) for m in q['m']],[uy-10*(m[1]+64) for m in q['m']])
    q['m']=[[m[1],m[2],m[3],round(a,4),round(b,4)] for m,a,b in zip(q['m'],lat,lon)]
json.dump({'size':10980,'questions':pl},open('/home/user/geonemo-showcase/search.json','w'),separators=(',',':'))
print([ (q['key'],q['m'][0]) for q in pl])
# hero: window with most quarry matches
Q=[q for q in pl if q['key']=='quarry'][0]['m'];W,H=1000,760
best=max(((sum(c0<=m[1]<=c0+W-128 and r0<=m[0]<=r0+H-128 for m in Q),r0,c0) for m0 in Q for m1 in Q for r0 in [min(max(m0[0]-40,0),10980-H)] for c0 in [min(max(m1[1]-40,0),10980-W)]))
print(best);n,r0,c0=best
im=Image.fromarray(np.asarray(rgb[r0:r0+H,c0:c0+W])).resize((1500,1140),Image.LANCZOS);d=ImageDraw.Draw(im)
for m in Q:
    a,b=(m[1]-c0)*1.5,(m[0]-r0)*1.5
    if -192<a<1500 and -192<b<1140:d.rectangle([a,b,a+192,b+192],outline=(53,214,255),width=6)
im.save(O+'hero-search.jpg',quality=82)
D=json.load(open('/home/user/damage-list/data.json'));t=D['towns'][0];b=t['b'];im=Image.open(O+'kb-2024.jpg').convert('RGB');k=im.width/t['w'];print(im.size,t['w'],t['h'],b[0])
def call(i):
    c=t['c'].get(str(i)) if isinstance(t['c'],dict) else t['c'][i]
    return c[0] if c else ('gone' if b[i][3]>.5 else 'standing')
e=[i for i in range(len(b)) if b[i][2]=='Ezell Beach Road'];cx=np.mean([b[i][0] for i in e]);cy=np.mean([b[i][1] for i in e]);w,h=260,198
bx=[(cx-w/2)*k,(cy-h/2)*k,(cx+w/2)*k,(cy+h/2)*k];c=im.crop([int(v) for v in bx]).resize((1500,1140),Image.LANCZOS);s=1500/w
o=Image.new('RGBA',c.size,(0,0,0,0));d=ImageDraw.Draw(o)
for i,z in enumerate(b):
    P=[((float(p.split(',')[0])-cx+w/2)*s,(float(p.split(',')[1])-cy+h/2)*s) for p in z[5].split()];v=call(i)
    d.polygon(P,fill=(255,59,47,95) if v=='gone' else None);d.line(P+[P[0]],fill={'gone':(255,59,47,255),'standing':(255,255,255,255),'unclear':(255,176,32,255)}[v],width=6)
c=Image.alpha_composite(c.convert('RGBA'),o).convert('RGB');c.save(O+'hero-damage.jpg',quality=82)
f=Image.open('/tmp/fp.png').convert('RGB').crop((16,9,565,145)).resize((64,16),Image.BOX);f.save(O+'s-numbers.png')
h=Image.open('/tmp/heat.png').convert('RGB');print(h.size);h.crop((0,75,690,705)).save(O+'s-heat.jpg',quality=86)
Image.open('/tmp/s2/small.jpg').resize((900,900)).save(O+'s-small.jpg',quality=84)
v=Image.new('RGB',(1500,600));v.paste(Image.open(O+'hero-search.jpg').resize((740,562)),(0,0));v.paste(c.resize((740,562)),(750,0));v.save('/tmp/v.png')
