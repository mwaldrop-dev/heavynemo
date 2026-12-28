import math,os,json,numpy as np
s=open('go.py').read().split("with ThreadPoolExecutor(40)")[0].replace("json.dump([r[:5] for r in R],open('rows.json','w'))","")
s=s.replace("K,N=22,280","K,N=20,440");exec(s)
O='/home/user/geonemo-showcase/img/'
pick=[133,120,433,319,449,15]
def lift(im):
    m=np.percentile(im,97);return np.clip(im*min(2.0,max(1,210/max(m,1))),0,255).astype(np.uint8)
S=Image.new('RGB',(6*300,600))
for n,i in enumerate(pick,1):
    r=R[i];kx=111320*math.cos(math.radians(r[2]));q=N/(2*K)
    for v,(ev,f) in enumerate((('Debby',r[4]),('Helene',r[3]))):
        im=Image.fromarray(lift(get((r[1],r[2],ev,f))));d=ImageDraw.Draw(im)
        for g in getattr(r[5],'geoms',[r[5]]):
            d.line([(N/2+(u-r[1])*kx*q,N/2-(w-r[2])*110900*q) for u,w in g.exterior.coords],fill=(53,214,255),width=2)
        im.save(f'{O}coast-{n}{"ab"[v]}.jpg',quality=82);S.paste(im.resize((300,300)),((n-1)*300,v*300))
S.save('pp.jpg')
