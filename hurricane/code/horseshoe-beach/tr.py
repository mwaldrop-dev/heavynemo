import json,numpy as np,math,shapely
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix,roc_auc_score
def load(d,n):
    L=np.array(json.load(open(d+'labels.json')));k=np.where(L!='U')[0];return L,k,(L[k]=='D').astype(int)
def col(d,n):
    R=json.load(open(d+'rows.json'));o=[]
    for i,r in enumerate(R):
        c=np.load(f'{d}chips/{i:03d}.npy')[1].astype(float)/255;g=64;u,v=np.meshgrid(np.arange(g),np.arange(g),indexing='ij')
        m=np.kron(shapely.contains_xy(shapely.from_wkt(r['wkt']),r['x']+((v+.5)/g*40-20)/(111320*math.cos(math.radians(r['y']))),r['y']-((u+.5)/g*40-20)/110900),np.ones((4,4)))>0
        q=c.mean(-1);gr=abs(np.gradient(q,axis=0))+abs(np.gradient(q,axis=1));o.append(np.r_[c[m].mean(0),c[m].std(0),gr[m].mean(),gr[m].std()])
    return np.array(o)
K,kk,ky=load('../',250);H,hk,hy=load('',140)
F={'color':(col('../',250),col('',140))}
for n,h in(('clay128',1024),('dino224',384)): F[n]=tuple(np.load(d+f'emb_{n}.npy')[:,1,h:] for d in('../',''))
for n,(A,B) in F.items():
    m=make_pipeline(StandardScaler(),LogisticRegression(C=.01 if A.shape[1]>100 else 1,class_weight='balanced',max_iter=5000)).fit(A[kk],ky);p=m.predict_proba(B)[:,1];c=confusion_matrix(hy,p[hk]>.5).ravel()
    print(n,f'caught {c[3]}/{c[2]+c[3]} wrong flags {c[1]}/{c[0]+c[1]} AUC {roc_auc_score(hy,p[hk]):.2f}  unclear flagged {(p[H=="U"]>.5).sum()}/{(H=="U").sum()}', 'top-20 list right:',int(hy[np.argsort(-p[hk])[:20]].sum()),'errors',hk[(p[hk]>.5)!=hy])
