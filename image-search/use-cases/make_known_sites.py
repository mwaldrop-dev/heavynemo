import pyarrow.parquet as pq, shapely, numpy as np, json, collections, math
KX=111320*math.cos(math.radians(41)); KY=111320
W,S,E,N=-75.0,40.56,-73.72,41.54
def load(t):
    tb=pq.read_table(t+'.parquet'); return tb['id'].to_pylist(),tb['subtype'].to_pylist(),tb['class'].to_pylist(),[ (n or {}).get('primary') for n in tb['names'].to_pylist()],shapely.from_wkb(tb['geometry'].to_numpy(zero_copy_only=False))
lu=load('land_use'); inf=load('infrastructure')
rows=[]
rule={('golf','golf_course'):('golf_course',150000),('cemetery','cemetery'):('cemetery',100000),('resource_extraction','quarry'):('quarry',60000),('transportation','railway'):('rail_yard',60000),('landfill','landfill'):('landfill',60000),('recreation','marina'):('marina',10000),('developed','industrial'):('industrial',250000),('developed','retail'):('retail',100000),('agriculture','farmland'):('farmland',250000)}
r2={('airport','airport'):('airport',200000),('airport','international_airport'):('airport',200000),('airport','municipal_airport'):('airport',200000),('power','plant'):('power_plant',30000)}
for data,ru in((lu,rule),(inf,r2)):
    for i,s,c,n,g in zip(*data):
        if (s,c) in ru:
            k,m=ru[s,c]; a=g.area*KX*KY; p=g.representative_point()
            if a>=m and W<p.x<E and S<p.y<N: rows.append(dict(kind=k,id=i,name=n,lon=round(p.x,6),lat=round(p.y,6),area_m2=round(a)))
# clusters: storage tanks (>=6 within 300 m), motorway junctions merged at 500 m
def cluster(cls,rad,minn,kind):
    P=np.array([(g.centroid.x*KX,g.centroid.y*KY) for s,c,g in zip(inf[1],inf[2],inf[4]) if c==cls])
    t=shapely.STRtree(shapely.points(P)); a,b=t.query(shapely.points(P),predicate='dwithin',distance=rad)
    par=list(range(len(P)))
    def f(x):
        while par[x]!=x: par[x]=par[par[x]]; x=par[x]
        return x
    for x,y in zip(a,b): par[f(x)]=f(y)
    G=collections.defaultdict(list)
    for x in range(len(P)): G[f(x)].append(x)
    for v in G.values():
        if len(v)>=minn:
            m=P[v].mean(0); lo,la=m[0]/KX,m[1]/KY
            if W<lo<E and S<la<N: rows.append(dict(kind=kind,id=None,name=None,lon=round(lo,6),lat=round(la,6),area_m2=None,members=len(v)))
cluster('storage_tank',150,6,'tank_farm'); cluster('motorway_junction',400,2,'interchange_junctions')
print(collections.Counter(r['kind'] for r in rows)); json.dump(rows,open('known_sites.json','w'),indent=0)
print([ (r['name'],r['area_m2']) for r in rows if r['kind']=='power_plant'][:40])
print([ (r['members'],r['lat'],r['lon']) for r in rows if r['kind']=='tank_farm'][:20])
