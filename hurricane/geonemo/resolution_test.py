"""Does the damage model hold up when photos are read at half or quarter resolution? After photo only."""
import sys,json,time,math,glob,numpy as np,torch,rasterio,shapely,warnings;warnings.filterwarnings('ignore')
import torch.nn.functional as F
from rasterio.windows import from_bounds
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
torch.set_num_threads(4);sys.path.insert(0,'/tmp/eriw/claysrc')
from claymodel.finetune.embedder.factory import EmbeddingEncoder
m=EmbeddingEncoder(img_size=128,patch_size=8,dim=1024,depth=24,heads=16,dim_head=64,mlp_ratio=4)
s=torch.load('/tmp/eriw/clay.ckpt',map_location='cpu',weights_only=True,mmap=True)['state_dict']
m.load_state_dict({k.removeprefix('model.encoder.'):v for k,v in s.items() if k.startswith('model.encoder.')});m.eval()
out={};m.transformer.register_forward_hook(lambda a,b,o:out.__setitem__('o',o))
mean=torch.tensor([89.96,99.46,89.51])[None,:,None,None];std=torch.tensor([41.83,36.96,31.45])[None,:,None,None];w=torch.tensor([.635,.555,.465])
def feats(d,lv):
    R=json.load(open(f'/tmp/eriw/{d}rows.json'));S=[rasterio.open(f,**({} if lv<0 else dict(overview_level=lv))) for f in glob.glob(f'/tmp/eriw/{d}2024*_08*.tif')];X=[];M=[]
    for r in R:
        dx,dy=20/(111320*math.cos(math.radians(r['y']))),20/110900;a=None
        for t in S:
            b=t.bounds
            if b.left<=r['x']<b.right and b.bottom<r['y']<=b.top:
                a=t.read([1,2,3],window=from_bounds(r['x']-dx,r['y']-dy,r['x']+dx,r['y']+dy,t.transform),out_shape=(3,128,128),boundless=True,fill_value=0,resampling=rasterio.enums.Resampling.average if lv<1 else rasterio.enums.Resampling.bilinear);break
        X.append(a);p=shapely.from_wkt(r['wkt']);c=[[p.covers(shapely.Point(r['x']+((v+.5)/16*2-1)*dx,r['y']-((u+.5)/16*2-1)*dy)) for v in range(16)] for u in range(16)]
        c=np.array(c,float);M.append(c if c.sum() else np.pad(np.ones((2,2)),7))
    X=torch.from_numpy(np.stack(X)).float();M=torch.tensor(np.stack(M)).float().view(len(R),-1,1);E=[]
    k39=39*2*math.pi/52;h=16*2*math.pi/24
    with torch.inference_mode():
        for i in range(0,len(R),10):
            q=R[i:i+10];ll=torch.tensor([[math.sin(math.radians(r['y'])),math.cos(math.radians(r['y'])),math.sin(math.radians(r['x'])),math.cos(math.radians(r['x']))] for r in q]).float()
            m(dict(pixels=(X[i:i+10]-mean)/std,time=torch.tensor([[math.sin(k39),math.cos(k39),math.sin(h),math.cos(h)]]*len(q)).float(),latlon=ll,waves=w,gsd=torch.tensor(40/128)))
            E.append((out['o'][:,1:]*M[i:i+10]).sum(1)/M[i:i+10].sum(1))
    return torch.cat(E).numpy(),np.array(json.load(open(f'/tmp/eriw/{d}labels.json')))
for lv,n in((-1,'full'),(0,'half'),(1,'quarter')):
    t=time.time();A,a=feats('',lv);B,b=feats('hb/',lv);k=a!='U'
    f=make_pipeline(StandardScaler(),LogisticRegression(C=.01,class_weight='balanced',max_iter=5000)).fit(A[k],a[k]=='D');p=f.predict_proba(B)[:,1]
    print(n,'new town: caught',((p>.5)&(b=='D')).sum(),'/24 wrong',((p>.5)&(b=='N')).sum(),'/92',round(time.time()-t),'s',flush=True)
