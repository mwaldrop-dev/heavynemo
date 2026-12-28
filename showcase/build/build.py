import re
S='/home/user/damage-list/index.html';O='/home/user/geonemo-showcase/'
h=open(S).read()
css=re.search(r'<style>(.*?)</style>',h,re.S)[1]
js=re.search(r'<script>\n\{\n(.*?)\n\}\n</script>',h,re.S)[1]
steps=re.search(r'<ol id="steps">\n(.*?)\n</ol>',h,re.S)[1]
def sub(a,b,s,n=1):
    assert s.count(a)>=1,a
    return s.replace(a,b) if n==0 else s.replace(a,b,n)
# ---- storm steps: first four carry the same names as the search demo's
steps=sub('<h3>1. NOAA\'s photos arrive</h3>','<h3>1. A picture arrives</h3>',steps)
steps=sub('<h3>2. Each building is cut out</h3>','<h3>2. It is cut into places</h3>',steps)
steps=sub('The Overture map supplies the outline of every building it knows.','Here a place is one building. The Overture map supplies the outline of every building it knows.',steps)
steps=sub('<p class="by">Done by: ordinary code, with Overture\'s map. This is the job planned for cuGeo.</p>','<p class="by">Done by: ordinary code for these two towns, with Overture\'s map. NVIDIA cuGeo does this for the whole coast.</p>',steps)
three='''<li><div><h3>3. Each place becomes 1,024 numbers</h3><p>Clay, an open image model, looks at the after photo and describes it in 1,024 numbers. Buildings that look alike get numbers that are alike.</p><p class="by">Done by: Clay, run directly</p></div>
<div><img class="num" src="img/how-numbers.png" alt="The 1,024 numbers Clay produced for this house, drawn as colored cells"></div></li>
<li><div><h3>4. The numbers are compared with known examples</h3><p>A small damage model learned from Keaton Beach buildings that Claude had labeled by eye. It reads the numbers and gives a score from 0 to 100.</p><p>This house scored 34, which counts as standing. But scores from 30 to 70 are treated as unsure, so it goes to a second look.</p><p class="by">Done by: a small damage model</p></div>
<div><div class="scale"><i></i></div><div class="ends"><span>0, standing</span><span style="position:absolute;left:33.8%;transform:translateX(-50%)">34, this house</span><span>100, gone</span></div></div></li>'''
steps,k=re.subn(r'<li><div><h3>3\. A model scores it.*?</li>',lambda m:three,steps,flags=re.S);assert k==1
for a,b in(('6. The records become a brief','7. The records become a brief'),('5. Claude takes a second look','6. Claude takes a second look'),('4. The call is filed with its evidence','5. The call is filed with its evidence')): steps=sub(a,b,steps)
steps=steps.replace('Done by: NVIDIA GeoNeMo','Done by: <mark>NVIDIA GeoNeMo</mark>').replace('stored in NVIDIA GeoNeMo','stored in <mark>NVIDIA GeoNeMo</mark>').replace('NVIDIA cuGeo does','<mark>NVIDIA cuGeo</mark> does')
# ---- storm script
js=sub("let how=false;\nfunction view(h){how=h;document.querySelector('main').hidden=h;$('how').hidden=!h;$('how-btn').setAttribute('aria-pressed',h)}\n",'',js)
js=sub("!stop&&!how","!stop",js);js=sub("!!stop&&!how","!!stop",js)
js=sub("$('how-btn').onclick=()=>{view(!how);draw();scrollTo(0,0)};\n",'',js)
js=js.replace('view(false);','')
js=sub("if(!how&&T.length","if(sv.clientWidth&&T.length",js)
js=sub("sel=worst(0);first(0);ro.observe(sv)","sel=worst(0);const go=()=>{if(!sv.clientWidth)return requestAnimationFrame(go);first(0);ro.observe(sv)};const seen=new IntersectionObserver(e=>{if(e[0].isIntersecting){seen.disconnect();go()}});seen.observe(sv);drawList()",js)
js=sub("fetch('data.json')","fetch('storm.json')",js)
open(O+'storm.js','w').write("// Storm damage demo: list, map and detail. Data: storm.json. Corrections stay in this browser.\n{\n"+js+"\n}\n")
# ---- CSS: keep the storm demo's, generalise main
css=css.replace(':root[data-theme=light]','\n:root[data-theme=light]',1)
css=sub('--red:light-dark(#c81e14,#ff6a5c)}','--red:light-dark(#c81e14,#ff6a5c);--nv:#76b900;--band:light-dark(#eef0ed,#1c1f1e)}',css)
css=re.sub(r'(?m)^header\{.*\n','',css)
css=re.sub(r'(?m)^header p\{.*\n','',css)
css=re.sub(r'(?m)^h1\{.*\n','',css)
css=css.replace('\nmain{','\n.work{').replace('{main{','{.work{')
css=css.replace('#list','.list').replace('#detail','.detail').replace('#map','.map').replace('\nsvg{','\n.map svg{')
css=css.replace('\nsection{padding','\n.work>section{padding').replace('section,header,footer{padding-inline:16px}','.work>section,footer{padding-inline:16px}')
css=css.replace('#how>div,#how>ol','.how>div,.how>ol').replace('#how','.how').replace('#steps','.steps').replace('#jobs','.jobs')
css=css.replace('calc(100vh - 118px)','calc(100vh - 190px)')
css=css.replace('\nol{','\n.list ol{').replace('\nol ','\n.list ol ')
css+='''
.top{display:flex;flex-wrap:wrap;gap:4px 26px;align-items:center;padding:8px 20px;border-bottom:3px solid var(--ink)}
.top a{color:inherit;text-decoration:none;display:inline-flex;align-items:center;min-height:44px}
.top>a{font-weight:750;font-size:18px}
.top nav{display:flex;flex-wrap:wrap;gap:0 22px}
.top nav span{display:flex;align-items:center;gap:0 4px;color:var(--mut)}
.top nav span a{padding:0 9px;color:var(--ink);text-decoration:underline;text-decoration-color:var(--line);text-underline-offset:5px;text-decoration-thickness:2px}
.top a[aria-current]{text-decoration-color:var(--nv)!important;text-decoration-thickness:4px!important}
a{color:inherit}a:focus-visible{outline:3px solid #2f7bff;outline-offset:2px}
mark{background:var(--nv);color:#000;padding:0 5px;border-radius:3px;font-weight:600}
h1{font-size:clamp(30px,4.4vw,50px);line-height:1.05;font-weight:750;margin:0;letter-spacing:-.015em;text-wrap:balance}
.head{display:flex;flex-wrap:wrap;gap:12px 28px;align-items:end;justify-content:space-between;padding:16px 20px 14px;border-bottom:1px solid var(--line)}
.head h1{font-size:clamp(24px,2.8vw,34px)}.head p{margin:6px 0 0;color:var(--mut);max-width:72ch}
.btn{display:inline-flex;align-items:center;min-height:44px;padding:6px 16px;border-radius:6px;border:1px solid currentColor;text-decoration:none;font-weight:600}
.btn.go{background:var(--nv);color:#000;border-color:var(--nv)}
.wide{max-width:1280px;margin-inline:auto;padding-inline:20px}
.intro{padding-block:clamp(24px,3.4vw,44px) clamp(18px,2.4vw,30px);display:grid;grid-template-columns:minmax(0,6fr) minmax(0,5fr);gap:14px 48px;align-items:end}
.intro p{margin:0;font-size:18px;max-width:58ch}
.pics{display:grid;grid-template-columns:1fr 1fr;gap:4px;background:var(--bg)}
.pics article{position:relative;display:grid;align-content:end;min-height:clamp(430px,44vw,600px);background:#1b1f1d center/cover;color:#fff}
.pics div{background:rgba(10,12,11,.86);padding:18px 20px 20px}
.pics h2{font-size:clamp(22px,2.3vw,30px);line-height:1.12;margin:0 0 8px;font-weight:750;text-wrap:balance}
.pics p{margin:0 0 14px;max-width:56ch}.pics .acts{display:flex;flex-wrap:wrap;gap:10px;margin:0}
.sec{padding-block:clamp(34px,4.6vw,64px)}
.sec h2{font-size:clamp(26px,3vw,36px);line-height:1.1;margin:0 0 8px;font-weight:750;text-wrap:balance}
.sec h2+p{margin:0 0 22px;max-width:68ch;font-size:17px}
.lanes{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:0 16px;margin:0;padding:0;list-style:none}
.lanes li{display:grid;grid-template-rows:subgrid;grid-row:span 5}
.lanes{grid-template-rows:auto auto auto auto auto}
.lanes h3{font-size:19px;line-height:1.2;margin:16px 0;padding:10px 0;border-block:3px solid var(--ink);display:flex;align-items:center}
.lanes a{text-decoration:none;display:block}.lanes a:hover img,.lanes a:hover .pic{opacity:.85}
.lanes p{margin:8px 0 0;font-size:15px}.lanes .up{align-self:end;margin:0 0 8px}
.pic{display:block;width:100%;aspect-ratio:4/3;background:#1b1f1d center/cover;border-radius:4px;overflow:hidden}
svg.pic{height:auto}
.lane{font-weight:750;font-size:18px;margin:0 0 10px;display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline}.lane small{font-weight:400;font-size:15px;color:var(--mut)}
.fill{background:var(--band)}
.who{width:100%;border-collapse:collapse}
.who th,.who td{text-align:start;vertical-align:top;padding:14px 20px 14px 0;border-top:1px solid var(--line)}
.who thead th{border:0;font-weight:750;font-size:17px;padding-top:0}.who tbody th{font-weight:750;width:24%}.who th small{display:block;font-weight:400;color:var(--mut);font-size:15px;margin-top:2px}
.who td{width:38%}.who .no{color:var(--mut)}
.own{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,6fr);gap:24px 56px}
.own p{margin:0 0 12px;max-width:62ch}.own ul{margin:0;padding:0;list-style:none}.own li{padding:12px 0;border-top:1px solid var(--line)}.own li b{display:block}
.fine{font-size:15px;color:var(--mut)}
.list .qs{display:grid;gap:8px;margin:0 0 18px}.qs button{text-align:start}
.shots{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:5px}
.shots button{padding:0;border:0;min-height:0;aspect-ratio:1;border-radius:3px;background:#26302d center/300% no-repeat;position:relative;min-width:44px}
.shots button[aria-pressed=true]{outline:4px solid #12a9d1;outline-offset:1px;background-color:#26302d}
.shots button.off::after{content:"?";position:absolute;right:3px;top:3px;width:20px;height:20px;line-height:20px;border-radius:50%;background:#ffb020;color:#000;font-weight:750;font-size:14px}
.big{aspect-ratio:1;border-radius:4px;background:#26302d center/300% no-repeat;margin:10px 0 12px}
rect.hit{fill:transparent;stroke:#35d6ff;stroke-width:2.5;vector-effect:non-scaling-stroke;cursor:pointer}rect.hit.off{stroke:#ffb020;stroke-dasharray:5 3}rect.hit.on{stroke-width:5}rect.ex{fill:none;stroke:#ffe14a;stroke-width:2.5;vector-effect:non-scaling-stroke;pointer-events:none}
.key .h{border-color:#12a9d1}.key .o{border:2px dashed #c77f00}.key .e{border-color:#d9b800}
.work>.map{padding:0}
.steps{padding:0;list-style:none}
.nums{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:0 0 14px}.nums b{display:block;font-size:26px;line-height:1.1;font-weight:750}.nums span{font-size:14px;color:var(--mut)}
.other{margin:12px 0 0!important}.other a{display:inline-flex;align-items:center;min-height:44px;text-underline-offset:4px;font-weight:600}
.steps>li{scroll-margin-top:12px}.steps h3:focus{outline:none}
.ten{display:block;width:100%;border-radius:4px}
.bars{display:grid;gap:12px}.bars div{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 12px}.bars i{grid-column:1/-1;height:22px;border-radius:3px;background:var(--mut);display:block}.bars .nv i{background:var(--nv)}
.call.ok{color:var(--ink)}.call.ask{color:light-dark(#8a5700,#ffb020)}
@media(max-width:1000px){.lanes{grid-template-columns:minmax(0,1fr);grid-template-rows:none;gap:0}.lanes li{grid-row:auto;grid-template-rows:none;grid-template-columns:1fr 1fr;gap:0 14px;padding-bottom:26px}.lanes h3{grid-area:1/1/2/3;margin:0 0 12px}.lanes li a{grid-area:2/1}.lanes h3~a{grid-area:2/2}.lanes li p{grid-area:3/2;align-self:start;margin:8px 0 0}.lanes li .up{grid-area:3/1;align-self:start;margin:8px 0 0}.lane.desk{display:none}}
@media(max-width:1000px){.lanes .tag{font-weight:750;display:block}}
@media(min-width:1001px){.lanes .tag{display:none}}
@media(max-width:760px){.intro,.own{grid-template-columns:minmax(0,1fr)}.pics{grid-template-columns:minmax(0,1fr)}.pics article{min-height:400px}.who thead{display:none}.who tr{display:block;border-top:1px solid var(--line);padding:12px 0}.who th,.who td,.who tbody th{display:block;width:auto;border:0;padding:3px 0}.who td::before{content:attr(data-l);display:block;font-size:14px;color:var(--mut)}}
@media(max-width:640px){.top,.head,.wide{padding-inline:16px}.top nav{gap:0 14px}.top nav span{flex-wrap:wrap}}
@media(prefers-reduced-motion:no-preference){html{scroll-behavior:auto}}
'''
body=open('/tmp/body.html').read().replace('<!--STEPS-->',steps)
open(O+'index.html','w').write('''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>GeoNeMo in two examples</title>
<meta name="claude:search" content="An overview of NVIDIA's GeoNeMo toolkit through two linked demos. One searches a satellite picture of the New York area for quarries, golf courses, farmland and industrial areas; the other ranks streets by buildings that look gone after a hurricane, from aerial photos. Viewers compare the shared steps, open each interactive demo with its map, and follow a How it works explainer. Large aerial pictures on white or near-black, with green marking NVIDIA's parts.">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;500;600;750&display=swap">
<style>'''+css+'</style></head><body>\n'+body+'\n<script src="search.js"></script>\n<script src="storm.js"></script>\n</body></html>\n')
import shutil;shutil.copy('/home/user/damage-list/data.json',O+'storm.json')
