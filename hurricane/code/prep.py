import json,math,glob,numpy as np,shapely,rasterio,warnings;warnings.filterwarnings('ignore')
from shapely import wkt
from PIL import Image
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from rasterio.windows import from_bounds
import ev
mk=lambda:make_pipeline(StandardScaler(),LogisticRegression(C=.01,class_weight='balanced',max_iter=5000))
roads=json.load(open('roads.json')); D={}
for d,key in(('','kb'),('hb/','hb')):
    R=json.load(open(d+'rows.json'));L=json.load(open(d+'labels.json'));E=np.load(d+'emb_clay128.npy')[:,1,1024:]
    D[key]=dict(R=R,L=np.array(L),E=E,d=d)
K,H=D['kb'],D['hb']; k,y,g=ev.k,ev.y,ev.g
# held-out scores: each Keaton building is scored by a model that never saw its part of town
xy=np.array([[r['x']*.867,r['y']] for r in K['R']]);blk=np.array([g[np.argmin(((xy[k]-p)**2).sum(1))] for p in xy]);p=np.zeros(250)
for b in range(8): m=mk().fit(K['E'][k][g!=b],y[g!=b]);p[blk==b]=m.predict_proba(K['E'][blk==b])[:,1]
K['p']=p;H['p']=mk().fit(K['E'][k],y).predict_proba(H['E'])[:,1]
out=[]
for key,name in(('kb','Keaton Beach'),('hb','Horseshoe Beach')):
    T=D[key];R=T['R'];la=np.mean([r['y'] for r in R]);sx,sy=111320*math.cos(math.radians(la)),110900
    m=70;x0=min(r['x'] for r in R)-m/sx;x1=max(r['x'] for r in R)+m/sx;y0=min(r['y'] for r in R)-m/sy;y1=max(r['y'] for r in R)+m/sy
    W,Hh=(x1-x0)*sx,(y1-y0)*sy;px=.65;w,h=int(W/px),int(Hh/px);src={}
    for yr in('2023','2024'):
        S=[rasterio.open(f) for f in glob.glob(T['d']+yr+'*_08*.tif')];src[yr]=S
        acc=np.zeros((3,h,w),np.uint8);cov=np.zeros((h,w),bool)
        for s in S:
            b=s.bounds;L_,B_,R_,T_=max(b.left,x0),max(b.bottom,y0),min(b.right,x1),min(b.top,y1)
            if L_>=R_ or B_>=T_: continue
            c0,c1=round((L_-x0)*sx/px),round((R_-x0)*sx/px);r0,r1=round((y1-T_)*sy/px),round((y1-B_)*sy/px);c1=min(c1,w);r1=min(r1,h)
            a=s.read([1,2,3],window=from_bounds(L_,B_,R_,T_,s.transform),out_shape=(3,r1-r0,c1-c0),resampling=rasterio.enums.Resampling.average)
            v=a.any(0)&~cov[r0:r1,c0:c1];acc[:,r0:r1,c0:c1][:,v]=a[:,v];cov[r0:r1,c0:c1]|=v
        Image.fromarray(np.moveaxis(acc,0,2)).save(f'page/img/{key}-{yr}.jpg',quality=72)
    rd=[(n,shapely.transform(wkt.loads(q),lambda c:np.c_[(c[:,0]-x0)*sx,(y1-c[:,1])*sy])) for n,_,q in roads[key] if n]
    B=[]
    for i,r in enumerate(R):
        G=shapely.transform(wkt.loads(r['wkt']),lambda c:np.c_[(c[:,0]-x0)*sx,(y1-c[:,1])*sy]);G=G if G.geom_type=='Polygon' else max(G.geoms,key=lambda q:q.area)
        dist,n=min((q.distance(G.centroid),n) for n,q in rd)
        B.append([round(G.centroid.x,1),round(G.centroid.y,1),n if dist<250 else '',round(float(T['p'][i]),3),{'D':'gone','N':'standing','U':'unclear'}[T['L'][i]],' '.join(f'{a:.1f},{b:.1f}' for a,b in G.exterior.coords[:-1])])
    # photo pairs, ten buildings to a sheet: left before, right after
    P=300
    for q in range(0,len(R),10):
        sh=Image.new('RGB',(2*P,10*P))
        for j,r in enumerate(R[q:q+10]):
            for t,yr in enumerate(('2023','2024')):
                dx,dy=20/sx,20/sy;acc=np.zeros((3,P,P),np.uint8);cov=np.zeros((P,P),bool)
                for s in src[yr]:
                    b=s.bounds
                    if r['x']+dx<b.left or r['x']-dx>b.right or r['y']+dy<b.bottom or r['y']-dy>b.top: continue
                    a=s.read([1,2,3],window=from_bounds(r['x']-dx,r['y']-dy,r['x']+dx,r['y']+dy,s.transform),out_shape=(3,P,P),boundless=True,fill_value=0,resampling=rasterio.enums.Resampling.average);v=a.any(0)&~cov;acc[:,v]=a[:,v];cov|=v
                sh.paste(Image.fromarray(np.moveaxis(acc,0,2)),(t*P,j*P))
        sh.save(f'page/img/{key}-p{q//10:02d}.jpg',quality=78)
    out.append(dict(key=key,name=name,w=round(W,1),h=round(Hh,1),b=B))
    pr=T['p'];lab=T['L'];print(name,W,Hh,'flag',int((pr>.5).sum()),'caught',int(((pr>.5)&(lab=='D')).sum()),'wrong',int(((pr>.5)&(lab=='N')).sum()),'unclear flagged',int(((pr>.5)&(lab=='U')).sum()),'band .3-.7',int(((pr>.3)&(pr<.7)).sum()),'no road',sum(b[2]=='' for b in B))
json.dump(out,open('page/data.json','w'),separators=(',',':'))
import collections
for t in out: print(t['name'],collections.Counter(b[2] for b in t['b'] if b[3]>.5).most_common(8))
