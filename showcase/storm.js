// Storm damage demo: list, map and detail. Data: storm.json. Corrections stay in this browser.
{
const $=i=>document.getElementById(i),NS='http://www.w3.org/2000/svg',KEY='damage-list-v1';
let T=[],B=[],stop=0,town=0,road=null,sel=null,before=false,vb=null,ed={};
try{ed=JSON.parse(localStorage.getItem(KEY))||{}}catch{}
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
const id=(t,i)=>T[t].key+i, last=(t,i)=>(ed[id(t,i)]||[]).at(-1);
const model=b=>b[3]>.5?'gone':'standing', chk=(t,i)=>T[t].c[i];
const SAY={gone:'looks gone',standing:'standing',unclear:"can't tell, needs a visit"};
const call=(t,i)=>last(t,i)?.v||chk(t,i)?.[0]||model(T[t].b[i]);
const rn=b=>b[2]||'No named road nearby';
const shown=()=>stop?[0,1]:[0];
const n=(k,one,many)=>k+' '+(k===1?one:many);
const count=t=>T[t].b.filter((b,i)=>call(t,i)==='gone').length;
function save(){try{localStorage.setItem(KEY,JSON.stringify(ed))}catch{}}
function ranks(){const m=new Map;for(const t of shown())T[t].b.forEach((b,i)=>{const k=t+'|'+rn(b);const r=m.get(k)||{k,t,name:rn(b),g:0,a:0,u:0};r.a++;if(call(t,i)==='gone')r.g++;if(call(t,i)==='unclear')r.u++;m.set(k,r)});return[...m.values()].filter(r=>r.g||r.u).sort((a,b)=>b.g-a.g||b.u-a.u||b.g/b.a-a.g/a.a||a.name.localeCompare(b.name))}
function drawList(){
  const q=B[stop],k=shown().reduce((a,t)=>a+T[t].b.filter((b,i)=>last(t,i)).length,0);
  $('brief').replaceChildren(el('b','',q.title),el('span','',q.text),el('small','',`Brief written by Claude from ${q.n} records.${k?` You've corrected ${n(k,'building','buildings')} since, so its counts may be out of date.`:''}`));
  $('roads').replaceChildren(...ranks().map(r=>{const li=el('li'),b=el('button');b.setAttribute('aria-pressed',road===r.k);b.append(el('b','',r.g),el('span','',r.name),el('small','',`of ${r.a}${stop?' in '+T[r.t].name:''}${r.u?`, ${r.u} to visit`:''}`));
    b.onclick=()=>{road=road===r.k?null:r.k;if(road){town=r.t;const c=T[r.t].b.map((q,i)=>[q,i]).filter(([q])=>rn(q)===r.name);c.sort((x,y)=>(call(r.t,y[1])==='gone')-(call(r.t,x[1])==='gone')||y[0][3]-x[0][3]);sel=c[0][1];zoomTo(c.map(x=>x[0]))}else vb=null;draw()};li.append(b);return li}));
}
function zoomTo(c){const xs=c.map(b=>b[0]),ys=c.map(b=>b[1]),m=45;box(Math.min(...xs)-m,Math.min(...ys)-m,Math.max(...xs)-Math.min(...xs)+2*m,Math.max(...ys)-Math.min(...ys)+2*m)}
// widen the box to the frame's shape so nothing asked for is cropped
function box(x,y,w,h){const r=$('svg').getBoundingClientRect(),a=r.width/r.height||1;if(w/h<a){x-=(h*a-w)/2;w=h*a}else{y-=(w/a-h)/2;h=w/a}vb=[x,y,w,h];setBox()}
function setBox(){$('svg').setAttribute('viewBox',vb.join(' '))}
function zoom(f,cx=.5,cy=.5){const w=Math.min(9000,Math.max(40,vb[2]*f)),k=w/vb[2];vb=[vb[0]+vb[2]*(1-k)*cx,vb[1]+vb[3]*(1-k)*cy,w,vb[3]*k];setBox()}
function drawMap(){
  const t=T[town],s=$('svg');
  if(s.dataset.k!==t.key+before){s.dataset.k=t.key+before;const im=document.createElementNS(NS,'image');im.setAttribute('width',t.w);im.setAttribute('height',t.h);im.setAttribute('preserveAspectRatio','none');im.setAttribute('href',`img/${t.key}-${before?2023:2024}.jpg`);s.replaceChildren(im,document.createElementNS(NS,'g'))}
  s.lastChild.replaceChildren(...t.b.map((b,i)=>{const p=document.createElementNS(NS,'polygon');p.setAttribute('points',b[5]);p.setAttribute('class',[call(town,i),'',road&&road!==town+'|'+rn(b)?'dim':'',sel===i?'on':''].join(' '));p.dataset.i=i;return p}));
  if(!vb)box(0,0,t.w,t.h);
  $('towns').replaceChildren(...shown().map(k=>{const b=el('button','',T[k].name);b.setAttribute('aria-pressed',k===town);b.onclick=()=>{if(k!==town){town=k;road=null;sel=worst(k);vb=null;draw()}};return b}));
  $('before').setAttribute('aria-pressed',before);
}
function drawDetail(){
  const d=$('detail'),b=T[town].b[sel],c=call(town,sel),e=ed[id(town,sel)]||[];
  const h=el('p','call '+c,{gone:'Looks gone',standing:'Standing',unclear:'Needs a visit'}[c]);
  const w=el('p','note',`${rn(b)}, ${T[town].name}`);
  const pair=el('div','pair');
  ['August 31, 2023',town?'October 2, 2024':'September 28, 2024'].forEach((x,k)=>{const f=el('figure'),p=el('div','ph');p.style.backgroundImage=`url(img/${T[town].key}-p${String(Math.floor(sel/10)).padStart(2,'0')}.jpg)`;p.style.backgroundPosition=`${k*100}% ${(sel%10)/9*100}%`;p.setAttribute('role','img');p.setAttribute('aria-label',`The building on ${x}`);f.append(p,el('figcaption','',x));pair.append(f)});
  const acts=el('div','acts');
  for(const v of ['gone','standing'])if(v!==c){const a=el('button','',v==='gone'?'Correct it: this looks gone':'Correct it: this is standing');a.id='to-'+v;a.onclick=()=>{(ed[id(town,sel)]??=[]).push({v,t:Date.now()});save();draw()};acts.append(a)}
  if(e.length){const u=el('button','','Undo last correction');u.onclick=()=>{e.pop();if(!e.length)delete ed[id(town,sel)];save();draw()};acts.append(u)}
  const nx=el('button','','Next building to check');nx.onclick=()=>{const q=T[town].b.map((x,i)=>i).filter(i=>(!road||road===town+'|'+rn(T[town].b[i]))&&call(town,i)!=='standing').sort((x,y)=>T[town].b[y][3]-T[town].b[x][3]);if(!q.length)return;sel=q[(q.indexOf(sel)+1)%q.length];const z=T[town].b[sel];if(z[0]<vb[0]||z[0]>vb[0]+vb[2]||z[1]<vb[1]||z[1]>vb[1]+vb[3]){vb=[z[0]-vb[2]/2,z[1]-vb[3]/2,vb[2],vb[3]];setBox()}draw()};acts.append(nx);
  const log=el('ul');log.id='log';
  const x=chk(town,sel),rec=(who,what,why,rid)=>{const l=el('li');l.append(el('strong','',who+': '),what);if(why)l.append(el('div','',why));if(rid)l.append(el('code','',rid));log.append(l)};
  rec('Finder',SAY[model(b)],`Model score ${Math.round(b[3]*100)} out of 100${x?', so it was sent to the checker':''}.`,x?.[2]);
  if(x)rec('Checker',(x[4]?'changed to ':'agreed, ')+SAY[x[0]],x[1],x[3]);
  e.forEach(x=>log.append(el('li','',`You: ${SAY[x.v]}, ${new Date(x.t).toLocaleString([], {month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})}`)));
  d.replaceChildren(h,w,pair,acts,el('h2','','Record'),log);
}
function draw(){drawList();drawMap();drawDetail();$('s0').setAttribute('aria-pressed',!stop);$('s1').setAttribute('aria-pressed',!!stop)}
const first=t=>{const r=ranks().find(r=>r.t===t);if(!r)return draw();road=r.k;const c=T[t].b.map((q,i)=>[q,i]).filter(([q])=>rn(q)===r.name).sort((x,y)=>y[0][3]-x[0][3]);sel=c[0][1];zoomTo(c.map(x=>x[0]));draw()};
const worst=t=>T[t].b.reduce((m,b,i,a)=>b[3]>a[m][3]?i:m,0);
$('s0').onclick=()=>{stop=0;town=0;first(0)};
$('s1').onclick=()=>{stop=1;town=1;first(1)};
$('before').onclick=()=>{before=!before;draw()};
$('zin').onclick=()=>zoom(.6);$('zout').onclick=()=>zoom(1/.6);$('fit').onclick=()=>{vb=null;road=null;draw()};
const pt=new Map;let moved=0,gap=0;const sv=$('svg');
sv.addEventListener('pointerdown',e=>{pt.set(e.pointerId,[e.clientX,e.clientY]);if(pt.size===1)moved=0;gap=0});
addEventListener('pointermove',e=>{const o=pt.get(e.pointerId);if(!o)return;const r=sv.getBoundingClientRect(),dx=e.clientX-o[0],dy=e.clientY-o[1];pt.set(e.pointerId,[e.clientX,e.clientY]);moved+=Math.abs(dx)+Math.abs(dy);
  if(pt.size===2){const[a,b]=[...pt.values()],g=Math.hypot(a[0]-b[0],a[1]-b[1]);if(gap)zoom(gap/g,((a[0]+b[0])/2-r.left)/r.width,((a[1]+b[1])/2-r.top)/r.height);gap=g}
  else{vb[0]-=dx/r.width*vb[2];vb[1]-=dy/r.height*vb[3];setBox()}});
for(const x of['pointerup','pointercancel'])addEventListener(x,e=>{pt.delete(e.pointerId);gap=0});
sv.addEventListener('click',e=>{const i=e.target.dataset?.i;if(i!=null&&moved<8){sel=+i;draw()}});
sv.addEventListener('wheel',e=>{e.preventDefault();const r=sv.getBoundingClientRect();zoom(Math.exp(e.deltaY*.0015),(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height)},{passive:false});
const ro=new ResizeObserver(()=>{if(sv.clientWidth&&T.length&&vb&&!road){const c=[vb[0]+vb[2]/2,vb[1]+vb[3]/2,vb[2]];const r=sv.getBoundingClientRect(),h=c[2]*r.height/r.width;vb=[vb[0],c[1]-h/2,c[2],h];setBox()}});
$('brief').textContent='Loading the photos and buildings…';
fetch('storm.json').then(r=>{if(!r.ok)throw 0;return r.json()}).then(d=>{T=d.towns;B=d.briefs;$('how-brief').textContent=B[0].text;
  const s=t=>{const c={g:0,G:0,w:0,S:0,u:0};T[t].b.forEach(b=>{const f=b[3]>.5;if(b[4]==='gone'){c.G++;f&&c.g++}else if(b[4]==='standing'){c.S++;f&&c.w++}else c.u++});return c},a=s(0),b=s(1);
  $('acc').textContent=`The model on its own: in ${T[0].name} it found ${a.g} of ${a.G} buildings that Claude judged gone by eye, and wrongly flagged ${a.w} of ${a.S} standing ones. In ${T[1].name}, which it hadn't seen in training, it found ${b.g} of ${b.G} and wrongly flagged ${b.w} of ${b.S}. The ${a.u+b.u} buildings too unclear to judge aren't counted. No damage records were used.`;
  sel=worst(0);const go=()=>{if(!sv.clientWidth)return requestAnimationFrame(go);first(0);ro.observe(sv)};const seen=new IntersectionObserver(e=>{if(e[0].isIntersecting){seen.disconnect();go()}});seen.observe(sv);drawList()}).catch(()=>{$('brief').textContent='The building data didn\'t load. Reload the page to try again.'});
}
