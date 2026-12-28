import sys,json,time,math,numpy as np,torch,warnings;warnings.filterwarnings('ignore')
import torch.nn.functional as F,shapely
which,px=sys.argv[1],int(sys.argv[2]); torch.set_num_threads(4)
R=json.load(open('rows.json')); C=torch.from_numpy(np.stack([np.load(f'chips/{i:03d}.npy') for i in range(140)])).permute(0,1,4,2,3).float()  # n,t,3,256,256
def mask(i,g):
    r=R[i];p=shapely.from_wkt(r['wkt']);a=np.zeros((g,g))
    for u in range(g):
        for v in range(g):
            a[u,v]=p.covers(shapely.Point(r['x']+((v+.5)/g*40-20)/(111320*math.cos(math.radians(r['y']))),r['y']-((u+.5)/g*40-20)/110900))
    return a if a.sum()>0 else np.pad(np.ones((2,2)),(g-2)//2)
if which=='clay':
    sys.path.insert(0,'claysrc'); from claymodel.finetune.embedder.factory import EmbeddingEncoder
    m=EmbeddingEncoder(img_size=px,patch_size=8,dim=1024,depth=24,heads=16,dim_head=64,mlp_ratio=4)
    s=torch.load('clay.ckpt',map_location='cpu',weights_only=True,mmap=True)['state_dict']
    m.load_state_dict({k.removeprefix('model.encoder.'):v for k,v in s.items() if k.startswith('model.encoder.')},strict=True);m.eval();g=px//8
    out={}; m.transformer.register_forward_hook(lambda a,b,o:out.__setitem__('o',o))
    mean=torch.tensor([89.96,99.46,89.51])[None,:,None,None];std=torch.tensor([41.83,36.96,31.45])[None,:,None,None];w=torch.tensor([.635,.555,.465])
    def f(x,idx,t):
        week=(35 if t==0 else 39)*2*math.pi/52;hr=16*2*math.pi/24
        ll=torch.tensor([[math.sin(math.radians(R[i]['y'])),math.cos(math.radians(R[i]['y'])),math.sin(math.radians(R[i]['x'])),math.cos(math.radians(R[i]['x']))] for i in idx]).float()
        tm=torch.tensor([[math.sin(week),math.cos(week),math.sin(hr),math.cos(hr)]]*len(idx)).float()
        m(dict(pixels=(x-mean)/std,time=tm,latlon=ll,waves=w,gsd=torch.tensor(40/px))); return out['o']
else:
    from transformers import AutoModel
    m=AutoModel.from_pretrained('dino').eval();g=px//14
    mean=torch.tensor([.485,.456,.406])[None,:,None,None]*255;std=torch.tensor([.229,.224,.225])[None,:,None,None]*255
    f=lambda x,idx,t:m((x-mean)/std).last_hidden_state
M=torch.tensor(np.stack([mask(i,g) for i in range(140)])).float().view(140,-1,1); E=[];tt=0
with torch.inference_mode():
    for t in(0,1):
        P=[]
        for k in range(0,140,10):
            idx=list(range(k,min(k+10,140)));x=F.interpolate(C[idx,t],size=(px,px),mode='area' if px<256 else 'nearest') if px!=256 else C[idx,t]
            t0=time.time();o=f(x,idx,t);tt+=time.time()-t0
            c,p=o[:,0],o[:,1:];q=M[idx];P.append(torch.cat([c,(p*q).sum(1)/q.sum(1)],1))
        E.append(torch.cat(P)); 
np.save(f'emb_{which}{px}.npy',torch.stack(E,1).numpy()); print(which,px,'chips/s',round(500/tt,2))
