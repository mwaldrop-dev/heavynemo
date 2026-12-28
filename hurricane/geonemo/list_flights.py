import urllib.request,re,collections,json
B='https://noaa-eri-pds.s3.amazonaws.com/';P='2024_Hurricane_Helene/'
def get(q): return urllib.request.urlopen(B+'?'+q,timeout=40).read().decode()
pre=re.findall(r'<Prefix>(2024_Hurricane_Helene/[^<]+)</Prefix>',get('list-type=2&delimiter=/&prefix='+P));print(pre)
out={}
from concurrent.futures import ThreadPoolExecutor
def one(p):
    t='';r=[]
    while True:
        x=get('list-type=2&prefix='+p+(('&continuation-token='+urllib.parse.quote(t,safe='')) if t else ''))
        r+=[(k,int(s),d) for k,d,s in re.findall(r'<Key>([^<]+\.tif)</Key><LastModified>([^<]+)</LastModified>.*?<Size>(\d+)</Size>',x,re.S)]
        m=re.search(r'<NextContinuationToken>([^<]+)<',x)
        if not m: return p,r
        t=m[1].replace('&amp;','&')
import urllib.parse
for p,r in ThreadPoolExecutor(8).map(one,[p for p in pre if 'RGB' in p]):
    out[p]=r;c=[re.search(r'C(\d{3})(\d\d)(\d\d)w(\d\d)(\d\d)(\d\d)n',k) for k,_,_ in r];c=[m for m in c if m]
    if c:
        W=[int(m[1])+int(m[2])/60+int(m[3])/3600 for m in c];N=[int(m[4])+int(m[5])/60+int(m[6])/3600 for m in c]
        print(p,len(r),round(sum(s for _,s,_ in r)/1e9,1),'GB  W',round(min(W),2),round(max(W),2),' N',round(min(N),2),round(max(N),2),r[0][2][:16])
json.dump(out,open('/tmp/gn/helene.json','w'))
