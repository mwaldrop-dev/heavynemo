// Views, the overview's shared steps, and the satellite search demo. Data: search.json, one saved answer per question.
{
const $=i=>document.getElementById(i),NS='http://www.w3.org/2000/svg';
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
const sv=(t,a)=>{const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);return e};

// ---- views: #overview, #search, #search-how, #storm, #storm-how, and #search-how-3 for a step
const VIEWS=['overview','search','search-how','storm','storm-how'];
function route(){
  const m=/^#?(.*?)(?:-(\d))?$/.exec(location.hash),v=VIEWS.includes(m[1])?m[1]:'overview';
  VIEWS.forEach(x=>$('v-'+x).hidden=x!==v);
  document.querySelectorAll('.top a').forEach(a=>a.hash==='#'+v?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));
  const li=m[2]&&document.querySelectorAll(`#v-${v} .steps>li`)[m[2]-1];
  li?li.scrollIntoView():scrollTo(0,0);
}
addEventListener('hashchange',route);

// ---- overview: the shared steps. a = satellite search, b = storm damage; n = step in each "How it works"
const img=(src,pos)=>`<span class="pic" style="background-image:url(img/${src});${pos||''}"></span>`;
const LANES=[
 {t:'A picture arrives',n:[1,1],a:[img('s-small.jpg'),'From a satellite, 110 km wide. One pixel is 10 meters. <mark>cuGeo</mark> opens it on the GPU.'],b:[img('how-tile.jpg','background-size:190%;background-position:72% 10%'),'From a plane, just over 1 km wide. One pixel is 14 centimeters.']},
 {t:'It is cut into places',n:[2,2],a:['<svg class="pic" viewBox="64 64 256 192" preserveAspectRatio="xMidYMid slice"><image href="img/s-quarry-02.jpg" width="384" height="384"/><rect x="128" y="96" width="128" height="128" fill="none" stroke="#35d6ff" stroke-width="4"/></svg>','A place is a square 1.28 km wide. <mark>GeoNeMo</mark> makes 28,524 of them.'],b:['<svg class="pic" viewBox="0 5 40 30" preserveAspectRatio="xMidYMid slice"><image href="img/how-after.jpg" width="40" height="40"/><path d="M25.9 24.8V15.1H14.1L14.2 24.9Z" fill="none" stroke="#35d6ff" stroke-width=".7"/></svg>','A place is one building, cut out by its outline on the map.']},
 {t:'Each becomes 1,024 numbers',n:[3,3],a:[img('s-numbers.png','image-rendering:pixelated;background-size:auto 100%'),'The Clay model describes each square, run by <mark>GeoNeMo</mark>.'],b:[img('how-numbers.png','image-rendering:pixelated;background-size:auto 100%'),'The same Clay model describes each building.']},
 {t:'Numbers meet known examples',n:[4,4],a:[img('s-quarry-examples.jpg','background-size:auto 100%;background-position:11% 0'),'Which squares are most like ten known quarries? HeavyDB ranks them all.'],b:['<span class="pic" style="display:grid;align-content:center;padding:0 9%;background:#26302d;color:#fff"><b style="font-size:clamp(22px,2.4vw,34px);line-height:1;white-space:nowrap">34 of 100</b><span class="scale" style="border-color:#fff;margin:12px 0 0"><i style="background:#fff"></i></span></span>','Does it look like the gone ones? A small damage model gives a score.']},
 {t:'The answer goes to work',n:[5,5],a:['<svg class="pic" viewBox="48 48 288 216" preserveAspectRatio="xMidYMid slice"><image href="img/s-quarry-01.jpg" y="-36" width="384" height="384"/><rect x="78" y="42" width="228" height="228" rx="50" fill="#76b90044" stroke="#9be31a" stroke-width="4"/><rect x="128" y="92" width="128" height="128" fill="none" stroke="#35d6ff" stroke-width="4"/></svg>','<mark>cuGeo</mark> finds the buildings within 500 meters, and a planner gets a list to check.'],b:['<span class="pic" style="display:grid;align-content:center;gap:5px;padding:0 7%;background:#26302d;color:#fff;font-size:14px;line-height:1.25"><s style="color:#b9c0bd">Finder: standing</s><b style="font-size:16px">Checker: needs a visit</b><span>The house is tilted and has shifted.</span></span>','<mark>GeoNeMo</mark> keeps every call with its evidence. Claude corrects some, and crews get a brief.']}];
$('lanes').innerHTML=LANES.map(s=>`<li><div style="display:contents"><p class="up"><span class="tag">Satellite search</span>${s.a[1]}</p></div><a href="#search-how-${s.n[0]}" aria-label="Satellite search: ${s.t}">${s.a[0]}</a><h3>${s.t}</h3><a href="#storm-how-${s.n[1]}" aria-label="Storm damage: ${s.t}">${s.b[0]}</a><p><span class="tag">Storm damage</span>${s.b[1]}</p></li>`).join('');

// ---- a link from each shared step to the same step in the other example
for(const [v,o,name] of [['search-how','storm-how','storm damage'],['storm-how','search-how','satellite search']])
  document.querySelectorAll(`#v-${v} .steps>li`).forEach((li,i)=>{if(i>3)return;const p=el('p','other'),a=el('a','',`This step in ${name}`);a.href=`#${o}-${i+1}`;p.append(a);li.firstElementChild.append(p)});

// ---- the search demo
const Q={
 quarry:{ask:'Where are the quarries?',one:'quarry',eye:21,wrong:'2 are not, and 2 can\'t be told',hit:'41%',rnd:'under 1%',notes:{14:'Clearly looks like a quarry. The map mostly lists a nature reserve here.',17:'Clearly looks like a quarry. The map lists nothing here.',15:'Can\'t be told from this picture. The map lists construction here.',20:'Looks wrong: a road with buildings.',25:'Looks wrong: a highway interchange with buildings.'}},
 industrial:{ask:'Where are the large industrial areas?',one:'industrial area',eye:21,wrong:'1 is not, and 3 can\'t be told',hit:'37%',rnd:'1%',notes:{14:'Clearly looks industrial. The map mostly lists it as commercial.',11:'Looks wrong: mostly a stadium, with some industrial land beside it.'}},
 farmland:{ask:'Where is the open farmland?',one:'farmland',eye:25,hit:'34%',rnd:'3%',notes:{}},
 golf:{ask:'Where are the large golf courses?',one:'golf course',eye:25,hit:'66%',rnd:'1%',notes:{}}};
const ORDER=['quarry','golf','farmland','industrial'],S=10980,pad=n=>String(n).padStart(2,'0');
let D={},q='quarry',sel=0,ex=false,vb=null;
const svg=$('s-svg'),pic=(k,i)=>`url(img/s-${k}-${pad(i+1)}.jpg)`;
const setBox=()=>svg.setAttribute('viewBox',vb.join(' '));
function box(x,y,w,h){const r=svg.getBoundingClientRect(),a=r.width/r.height||1;if(w/h<a){x-=(h*a-w)/2;w=h*a}else{y-=(w/a-h)/2;h=w/a}vb=[x,y,w,h];setBox()}
function zoom(f,cx=.5,cy=.5){const w=Math.min(S*2,Math.max(200,vb[2]*f)),k=w/vb[2];vb=[vb[0]+vb[2]*(1-k)*cx,vb[1]+vb[3]*(1-k)*cy,w,vb[3]*k];setBox()}
const whole=()=>{const r=svg.getBoundingClientRect(),a=r.width/r.height||1,w=a>1?S*a:S,h=w/a;vb=[(S-w)/2,(S-h)/2,w,h];setBox()};
function pick(i,move){sel=i;const m=D[q].m[i];if(move)box(m[1]-420,m[0]-420,968,968);draw()}
function thumbs(host,n,click){host.replaceChildren(...D[q].m.slice(0,n).map((m,i)=>{const b=el('button',m[2]?'':'off');b.style.backgroundImage=pic(q,i);b.setAttribute('aria-label',`Match ${i+1}${m[2]?'':', not on the public map'}`);b.setAttribute('aria-pressed',!!click&&i===sel);b.onclick=()=>click?click(i):(location.hash='search');return b}))}
function draw(){
  const c=Q[q],ms=D[q].m,m=ms[sel],off=ms.filter(x=>!x[2]).length;
  $('s-qs').replaceChildren(...ORDER.map(k=>{const b=el('button','',Q[k].ask);b.setAttribute('aria-pressed',k===q);b.onclick=()=>{q=k;sel=0;whole();draw()};return b}));
  $('s-lh').textContent='The 25 closest matches';
  $('s-ln').textContent=`Best first. ${off?`${off} marked with a question mark ${off===1?'isn\'t':'aren\'t'} on the public map.`:'All are already on the public map.'}${D[q].total?` Together they have ${D[q].total[1].toLocaleString('en-US')} buildings inside or within 500 m.`:''}`;
  thumbs($('s-shots'),25,i=>pick(i,true));
  // the scene is 30 m a pixel; the chosen match gets its own sharper picture on top
  svg.replaceChildren(sv('image',{href:'img/s-scene.jpg',width:S,height:S}),sv('image',{href:`img/s-${q}-${pad(sel+1)}.jpg`,x:m[1]-128,y:m[0]-128,width:384,height:384}));
  if(ex)D[q].ex.forEach(e=>svg.append(sv('rect',{class:'ex',x:e[1],y:e[0],width:128,height:128})));
  ms.map((x,i)=>i).sort((a,b)=>(a===sel)-(b===sel)).forEach(i=>{const x=ms[i],r=sv('rect',{class:`hit ${x[2]?'':'off'} ${i===sel?'on':''}`,x:x[1],y:x[0],width:128,height:128});r.dataset.i=i;svg.append(r)});
  $('s-ex').setAttribute('aria-pressed',ex);$('s-ek').hidden=!ex;
  const d=$('s-detail'),big=el('div','big');big.style.backgroundImage=pic(q,sel);big.setAttribute('role','img');big.setAttribute('aria-label',`Match ${sel+1} from above`);
  const acts=el('div','acts'),nx=el('button','','Next match'),pv=el('button','','Previous match');nx.onclick=()=>pick((sel+1)%25,true);pv.onclick=()=>pick((sel+24)%25,true);acts.append(nx,pv);
  const say=el('p','',m[2]?`Overture's public map lists ${c.one==='farmland'?'farmland':c.one[0]==='i'?'an industrial area':'a '+c.one} in this square.`:'Someone should check this one: the public map doesn\'t list it.');
  const facts=el('p','',`${m[3].toFixed(3)}, ${m[4].toFixed(3)}. The square is 1.28 km wide.`);facts.className='note';
  const nums=el('div','nums');for(const [n,t] of [[m[6],'buildings inside'],[m[7],'inside or within 500 m']]){const x=el('div');x.append(el('b','',n.toLocaleString('en-US')),el('span','',t));nums.append(x)}
  d.replaceChildren(el('p','call '+(m[2]?'ok':'ask'),m[2]?'On the map':'Not on the map'),el('p','note',`Match ${sel+1} of 25, likeness ${m[5].toFixed(2)} out of 1`),big,nums,say,...(c.notes[sel+1]?[el('p','','By eye: '+c.notes[sel+1])]:[]),facts,acts);
  $('s-acc').textContent=`By eye, ${c.eye} of these 25 are right${c.wrong?`; ${c.wrong}`:''}. That was one look by Claude. In a stricter test on places the search hadn't been shown, ${c.hit} of the closest 25 held a listed ${c.one==='farmland'?'farm':c.one}, against ${c.rnd} of random squares. The list of known places is incomplete, so that share runs low.${q==='farmland'||q==='industrial'?' This question passed only with the ten largest known sites as examples, a choice made after seeing the first scores.':''}`;
}
$('s-ex').onclick=()=>{ex=!ex;if(ex)whole();draw()};
$('s-in').onclick=()=>zoom(.6);$('s-out').onclick=()=>zoom(1/.6);$('s-all').onclick=whole;
const pt=new Map;let moved=0,gap=0;
svg.addEventListener('pointerdown',e=>{pt.set(e.pointerId,[e.clientX,e.clientY]);if(pt.size===1)moved=0;gap=0});
addEventListener('pointermove',e=>{const o=pt.get(e.pointerId);if(!o)return;const r=svg.getBoundingClientRect(),dx=e.clientX-o[0],dy=e.clientY-o[1];pt.set(e.pointerId,[e.clientX,e.clientY]);moved+=Math.abs(dx)+Math.abs(dy);
  if(pt.size===2){const[a,b]=[...pt.values()],g=Math.hypot(a[0]-b[0],a[1]-b[1]);if(gap)zoom(gap/g,((a[0]+b[0])/2-r.left)/r.width,((a[1]+b[1])/2-r.top)/r.height);gap=g}
  else{vb[0]-=dx/r.width*vb[2];vb[1]-=dy/r.height*vb[3];setBox()}});
for(const x of['pointerup','pointercancel'])addEventListener(x,e=>{pt.delete(e.pointerId);gap=0});
svg.addEventListener('click',e=>{const i=e.target.dataset?.i;if(i!=null&&moved<8)pick(+i,false)});
svg.addEventListener('wheel',e=>{e.preventDefault();const r=svg.getBoundingClientRect();zoom(Math.exp(e.deltaY*.0015),(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height)},{passive:false});
const fit=new ResizeObserver(()=>{if(!svg.clientWidth)return;if(!vb)return whole();const r=svg.getBoundingClientRect(),h=vb[2]*r.height/r.width;vb=[vb[0],vb[1]+(vb[3]-h)/2,vb[2],h];setBox()});
$('s-ln').textContent='Loading the matches…';
fetch('search.json').then(r=>{if(!r.ok)throw 0;return r.json()}).then(d=>{d.questions.forEach(x=>D[x.key]=x);thumbs($('s-five'),5);draw();fit.observe(svg)}).catch(()=>{$('s-ln').textContent='The matches didn\'t load. Reload the page to try again.'});
route();
}
