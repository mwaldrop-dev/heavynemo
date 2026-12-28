import json,re,numpy as np,time,collections
import pyarrow.dataset as ds,pyarrow.compute as pc
from pyarrow import fs
t0=time.time()
T=[]
for p,r in json.load(open('/tmp/gn/helene.json')).items():
    fl=p.split('/')[1][:9]
    if fl>='20241005': continue
    for k,s,d in r:
        m=re.search(r'C(\d{3})(\d\d)(\d\d)w(\d\d)(\d\d)(\d\d)n',k);g=list(map(int,m.groups()))
        T.append((fl,-(g[0]+g[1]/60+g[2]/3600),g[3]+g[4]/60+g[5]/3600,s,k))
print('Florida tiles',len(T),round(sum(t[3] for t in T)/1e9),'GB')
st=45/3600
print('step check',collections.Counter(round((abs(t[1])*3600)%45) for t in T).most_common(3),collections.Counter(round((t[2]*3600)%45) for t in T).most_common(3))
s=fs.S3FileSystem(anonymous=True,region='us-west-2');f=lambda *a:pc.field(*a)
d=ds.dataset('overturemaps-us-west-2/release/2026-12-16.0/theme=buildings/type=building/',filesystem=s)
bx=lambda a,b,c,e:(f('bbox','xmin')>a)&(f('bbox','xmin')<b)&(f('bbox','ymin')>c)&(f('bbox','ymin')<e)
q=d.to_table(columns={'a':f('bbox','xmin'),'b':f('bbox','xmax'),'c':f('bbox','ymin'),'e':f('bbox','ymax')},filter=bx(-85.8,-82.3,26.88,30.22))
x=(q['a'].to_numpy()+q['b'].to_numpy())/2;y=(q['c'].to_numpy()+q['e'].to_numpy())/2
w=(q['b'].to_numpy()-q['a'].to_numpy())*111320*np.cos(np.radians(y));h=(q['e'].to_numpy()-q['c'].to_numpy())*110900
print('box buildings',len(x),round(time.time()-t0),'s')
big=w*h>=40;tot=np.zeros(len(x),bool);blk1=set();blk2=set();per={}
for fl,W,N,s_,k in sorted(T,key=lambda t:t[0]):
    i=np.where((x>=W)&(x<W+st)&(y<=N)&(y>N-st)&big)[0]
    if not len(i): continue
    new=i[~tot[i]];tot[new]=True;per[fl]=per.get(fl,0)+len(new)
    r=.0127/9415
    for res,S in((r,blk1),(2*r,blk2)):
        hx=20/(111320*np.cos(np.radians(N)));hy=20/110900
        for j in new:
            for a in {int((x[j]-hx-W)/res//512),int((x[j]+hx-W)/res//512)}:
                for b in {int((N-y[j]-hy)/res//512),int((N-y[j]+hy)/res//512)}: S.add((k,a,b))
print('buildings under photos',tot.sum(),per)
print('blocks full',len(blk1),'half',len(blk2),time.time()-t0)
