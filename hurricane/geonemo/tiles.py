import rasterio,glob,json,hashlib,os,re,urllib.request
from concurrent.futures import ThreadPoolExecutor
fs=[('kb',f) for f in glob.glob('/tmp/eriw/2*_08*.tif')]+[('hb',f) for f in glob.glob('/tmp/eriw/hb/2*_08*.tif')]
def one(a):
    town,f=a;fl,w,n=os.path.basename(f)[:-4].split('_');ev='2023_Hurricane_Idalia' if fl[:4]=='2023' else '2024_Hurricane_Helene'
    u=f'https://noaa-eri-pds.s3.amazonaws.com/{ev}/{fl}_RGB/{fl}C{w}w{n}n.tif'
    n_=int(urllib.request.urlopen(urllib.request.Request(u,method='HEAD')).headers['Content-Length']);assert n_==os.path.getsize(f),(u,n_)
    return dict(town=town,flight=fl,url=u,sha256=hashlib.file_digest(open(f,'rb'),'sha256').hexdigest(),b=list(rasterio.open(f).bounds))
json.dump(list(ThreadPoolExecutor(8).map(one,fs)),open('/tmp/gn/demo/tiles.json','w'));print(len(fs),'tiles match the originals by size')
