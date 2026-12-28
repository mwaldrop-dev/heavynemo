import json,re,numpy as np
from PIL import Image
R='/home/user/mwaldrop-dev/heavynemo/image-search/';O='/home/user/geonemo-showcase/img/'
rgb=np.load('/tmp/s2/rgb.npy',mmap_mode='r');n=np.load('/tmp/s2/n.npy')
pos=np.argwhere(n<=1638.4);assert len(pos)==28524
rec=json.load(open(R+'use-cases/sheets/record.json'));uc=json.load(open(R+'demo/use-cases.json'))['cases']
K={'golf':'golf_course','quarry':'quarry','industrial':'industrial','farmland':'farmland'}
off={'quarry':[14,15,17,20,25],'industrial':[14]}
P=128
def cut(r,c,pad=P):
    s=P+2*pad;a=np.zeros((s,s,3),np.uint8);r0,c0=r-pad,c-pad
    b=rgb[max(r0,0):r0+s,max(c0,0):c0+s];y,x=max(-r0,0),max(-c0,0);a[y:y+b.shape[0],x:x+b.shape[1]]=b
    return Image.fromarray(a)
out=[]
for u in uc:
    k=u['key'];m=[]
    for i,t in enumerate(rec[K[k]]['top'][:25]):
        r,c=map(int,pos[t]*64);cut(r,c).save(f'{O}s-{k}-{i+1:02d}.jpg',quality=84)
        m.append([t,r,c,0 if i+1 in off.get(k,[]) else 1])
    ex=[[int(v) for v in pos[t]*64] for t in u['examples']]
    sp=Image.new('RGB',(1280,128))
    for i,(r,c) in enumerate(ex): sp.paste(cut(r,c,0),(i*128,0))
    sp.save(f'{O}s-{k}-examples.jpg',quality=86)
    out.append({'key':k,'m':m,'ex':ex})
json.dump(out,open('/tmp/s2/places.json','w'))
im=Image.open('/tmp/s2/small.jpg') 
from PIL import Image as I
big=I.fromarray(np.asarray(rgb)).resize((3660,3660),I.BOX);big.save(O+'s-scene.jpg',quality=80)
# check against the saved sheet
sh=I.open(R+'use-cases/sheets/quarry.jpg').convert('RGB');print(sh.size)
s=np.asarray(sh.crop((0,24,300,324)).resize((128,128)),float);b=np.asarray(I.open(O+'s-quarry-01.jpg').crop((128,128,256,256)),float)
print('corr first quarry',np.corrcoef(s.ravel(),b.ravel())[0,1])
w=I.open(R+'how-it-works-screenshots.jpg').convert('RGB');print(w.size);w.crop((1995,240,2580,400)).save('/tmp/fp.png');w.crop((0,730,700,1470)).save('/tmp/heat.png')
