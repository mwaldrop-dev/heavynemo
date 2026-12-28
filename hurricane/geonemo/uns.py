import json,re
from PIL import Image,ImageDraw
T=json.load(open('/tmp/gn/demo/shapes.json'))
for t in T:
    b=t['b']; f=[i for i,x in enumerate(b) if x[3]>.5]; u=[i for i,x in enumerate(b) if .3<x[3]<.7]
    print(t['name'],len(b),'flag',len(f),'unsure',len(u),u)
    # numbers only: no score or earlier label on the sheet
    n=len(u);cols=4;P=300;W=cols*(2*P+16);rows=-(-n//cols);S=Image.new('RGB',(W,rows*(P+26)),'white');d=ImageDraw.Draw(S)
    for q,i in enumerate(u):
        im=Image.open(f"/tmp/eriw/page/img/{t['key']}-p{i//10:02d}.jpg").crop((0,(i%10)*300,600,(i%10)*300+300)).copy()
        dd=ImageDraw.Draw(im)
        pts=[tuple(map(float,p.split(','))) for p in b[i][5].split()]
        for k in(0,1): dd.polygon([((x-b[i][0])*7.5+150+300*k,(y-b[i][1])*7.5+150) for x,y in pts],outline=(255,225,77))
        X,Y=(q%cols)*(2*P+16),(q//cols)*(P+26);S.paste(im,(X,Y+24));d.text((X+4,Y+4),f"#{i}  {b[i][2]}",fill='black',font_size=17)
    for a in range(0,rows,4): S.crop((0,a*(P+26),W,min(rows,a+4)*(P+26))).save(f"/tmp/gn/demo/{t['key']}{a//4}.jpg",quality=82)
