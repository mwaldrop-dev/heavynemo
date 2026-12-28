import shutil
p='/tmp/eriw/page/index.html'; s=open(p).read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:70]); s=s.replace(a,b)
r("A model checks every mapped building, and people confirm.","A model checks every mapped building, Claude looks again at the unsure ones, and people have the last word.")
r("const model=b=>b[3]>.5?'gone':'standing', unsure=b=>b[3]>.3&&b[3]<.7;","const model=b=>b[3]>.5?'gone':'standing', chk=(t,i)=>T[t].c[i];\nconst SAY={gone:'looks gone',standing:'standing',unclear:\"can't tell, needs a visit\"};")
r("const call=(t,i)=>last(t,i)?.v||model(T[t].b[i]);","const call=(t,i)=>last(t,i)?.v||chk(t,i)?.[0]||model(T[t].b[i]);")
r("if(unsure(b)&&!last(t,i))r.u++;","if(call(t,i)==='unclear')r.u++;")
r("b.g-a.g||b.g/b.a-a.g/a.a","b.g-a.g||b.u-a.u||b.g/b.a-a.g/a.a")
i=s.index("  const g=count(0);"); j=s.index("  $('roads').replaceChildren")
s=s[:i]+"""  const q=B[stop],k=shown().reduce((a,t)=>a+T[t].b.filter((b,i)=>last(t,i)).length,0);
  $('brief').replaceChildren(el('b','',q.title),el('span','',q.text),el('small','',`Brief written by Claude from ${q.n} records.${k?` You've corrected ${n(k,'building','buildings')} since, so its counts may be out of date.`:''}`));
"""+s[j:]
r("`, ${r.u} unsure`","`, ${r.u} to visit`")
r("unsure(b)&&!last(town,i)?'unsure':''","''")
r("polygon.unsure{stroke-dasharray:4 3}","polygon.unclear{stroke:#ffb020;stroke-width:2.5;stroke-dasharray:4 3;fill:#ffb02040}")
r(".key .u{border-style:dashed}",".key .u{border:2px dashed #c77f00;background:#ffb02040}")
r("Model unsure</span>","Needs a visit</span>")
r("#brief{margin:0 0 16px;font-size:17px}","#brief{margin:0 0 20px;font-size:17px}#brief b,#brief span,#brief small{display:block}#brief b{margin-bottom:4px}#brief small{color:var(--mut);font-size:14px;margin-top:6px}")
r("c==='gone'?'Looks gone':'Standing');","{gone:'Looks gone',standing:'Standing',unclear:'Needs a visit'}[c]);")
i=s.index("  const acts=el('div','acts'),flip="); j=s.index("  if(e.length){const u=")
s=s[:i]+"""  const acts=el('div','acts');
  for(const v of ['gone','standing'])if(v!==c){const a=el('button','',v==='gone'?'Correct it: this looks gone':'Correct it: this is standing');a.id='to-'+v;a.onclick=()=>{(ed[id(town,sel)]??=[]).push({v,t:Date.now()});save();draw()};acts.append(a)}
"""+s[j:]
r("(call(town,i)==='gone'||unsure(T[town].b[i]))","call(town,i)!=='standing'")
i=s.index("  log.append(el('li','',`Model:"); j=s.index("  e.forEach(x=>log.append")
s=s[:i]+"""  const x=chk(town,sel),rec=(who,what,why,rid)=>{const l=el('li');l.append(el('strong','',who+': '),what);if(why)l.append(el('div','',why));if(rid)l.append(el('code','',rid));log.append(l)};
  rec('Finder',SAY[model(b)],`Model score ${Math.round(b[3]*100)} out of 100${x?', so it was sent to the checker':''}.`,x?.[2]);
  if(x)rec('Checker',(x[4]?'changed to ':'agreed, ')+SAY[x[0]],x[1],x[3]);
"""+s[j:]
r("`You: ${x.v==='gone'?'looks gone':'standing'}, ","`You: ${SAY[x.v]}, ")
r("#log li{border-top:1px solid var(--line);padding:8px 0}","#log li{border-top:1px solid var(--line);padding:8px 0}#log code{font:12px/1.4 ui-monospace,Consolas,monospace;color:var(--mut);overflow-wrap:anywhere}")
r("let T=[],stop=0","let T=[],B=[],stop=0")
r("then(d=>{T=d;","then(d=>{T=d.towns;B=d.briefs;")
r("$('acc').textContent=`In ${T[0].name} it found","$('acc').textContent=`The model on its own: in ${T[0].name} it found")
i=s.index("<div><h2>First version</h2>"); j=s.index("</div>",i)
s=s[:i]+"<div><h2>How it was made</h2><p>This page replays one saved run and isn't live. The Clay image model made the first call on all 390 buildings. Claude looked at the photos of the 42 it was unsure about, changed 24 calls, and wrote both briefs. GeoNeMo's knowledge base stored all 434 records, and kept the original of every changed call. Your own corrections stay in your browser. cuGeo isn't used yet.</p>"+s[j:]
open(p,'w').write(s); shutil.copy('/tmp/gn/demo/data.json','/tmp/eriw/page/data.json')
