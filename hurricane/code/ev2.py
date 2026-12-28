import numpy as np,sys,os; from ev import *
for n in ['emb_clay128','emb_clay256','emb_dino224']:
    if not os.path.exists(n+'.npy'): continue
    E=np.load(n+'.npy');d=E.shape[2]//2
    for lab,s in(('whole chip',slice(0,d)),('building only',slice(d,None))):
        run(n+' 2024 '+lab,E[:,1,s]); run(n+' change '+lab,np.c_[E[:,1,s],E[:,1,s]-E[:,0,s]])
