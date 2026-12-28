import re,math,shapely
src=open('emb.py').read(); 
from ev import *
from sklearn.metrics import confusion_matrix
C=np.stack([np.load(f'chips/{i:03d}.npy') for i in range(250)]).astype(np.float32)/255
def mk(r,g=64):
    p=shapely.from_wkt(r['wkt']);u,v=np.meshgrid(np.arange(g),np.arange(g),indexing='ij')
    return shapely.contains_xy(p,r['x']+((v+.5)/g*40-20)/(111320*math.cos(math.radians(r['y']))),r['y']-((u+.5)/g*40-20)/110900)
M=np.stack([np.kron(mk(r),np.ones((4,4)))>0 for r in R])
gr=np.abs(np.gradient(C.mean(-1),axis=2))+np.abs(np.gradient(C.mean(-1),axis=3))
def st(t): return np.stack([np.r_[C[i,t][M[i]].mean(0),C[i,t][M[i]].std(0),gr[i,t][M[i]].mean(),gr[i,t][M[i]].std()] for i in range(250)])
A,B=st(0),st(1); E=np.load('emb_clay128.npy')[:,:,1024:];D=np.load('emb_dino224.npy')[:,:,384:]
P={'color, building only, 2024':B,'color, building only, change':np.c_[A,B,B-A],'clay 2024':E[:,1],'clay change':np.c_[E[:,1],E[:,1]-E[:,0]],'dino 2024':D[:,1],'dino change':np.c_[D[:,1],D[:,1]-D[:,0]]}
for n,X in P.items():
    p=run(n,X);print('    standing right/wrong, destroyed missed/caught',confusion_matrix(y,p>.5).ravel(),'wrong ids',k[(p>.5)!=y][:14])
