p='/tmp/eriw/page/index.html'; s=open(p).read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:70]); s=s.replace(a,b)
r("Looks like a clean emergency mapping tool","A How it works view follows one house from the aerial photo to the written brief. Looks like a clean emergency mapping tool")
r('<button id="s1">Add Oct 2 photos</button></div></header>','<button id="s1">Add Oct 2 photos</button><button id="how-btn" aria-pressed="false">How it works</button></div></header>')
r("</style></head>","""[hidden]{display:none!important}
#how>div,#how>ol{max-width:1160px;margin-inline:auto}
#how{padding-block:28px 48px}
#how h2{font-size:clamp(24px,3vw,32px);line-height:1.1;margin:0 0 8px;text-wrap:balance}
#how h3{font-size:22px;line-height:1.2;margin:0 0 6px;font-weight:750}
#how p{margin:0 0 10px;max-width:60ch}
#how .run{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin:22px auto 8px;border-block:3px solid var(--ink)}
.run div{padding:12px 14px 12px 0}.run b{display:block;font-size:clamp(28px,4vw,44px);line-height:1;font-weight:750}.run div:last-child b{color:var(--red)}.run span{font-size:15px;color:var(--mut)}
#steps{margin:0;display:block}
#steps>li{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,6fr);gap:16px 40px;padding:28px 0;border-top:1px solid var(--line);align-items:center}
#steps>li:first-child{border-top:0}
#steps .by{color:var(--mut);font-size:15px;margin:0}
#steps svg{height:auto;touch-action:auto;cursor:auto;border-radius:4px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.two img,.num{display:block;width:100%;border-radius:4px}
.num{image-rendering:pixelated;height:92px;margin-bottom:22px}
.scale{position:relative;height:16px;border:2px solid var(--ink);border-radius:3px;background:linear-gradient(90deg,transparent 30%,#ffb02099 30% 70%,#ff3b2f99 70%)}
.scale i{position:absolute;left:33.8%;top:-9px;width:4px;height:30px;background:var(--ink)}
.ends{display:flex;justify-content:space-between;font-size:14px;color:var(--mut);margin-top:10px}
.rec{border:1px solid var(--line);border-radius:6px;padding:12px 16px;margin:0;display:grid;grid-template-columns:108px minmax(0,1fr);gap:4px 12px;font-size:15px}
.rec dt{color:var(--mut)}.rec dd{margin:0;overflow-wrap:anywhere}.rec+.rec{margin-top:10px}.rec .hot{color:var(--red);font-weight:600}
blockquote{margin:0;font-size:19px;line-height:1.45;border-block:1px solid var(--line);padding:14px 0}
#jobs{width:100%;border-collapse:collapse;margin-top:10px}#jobs th,#jobs td{text-align:start;vertical-align:top;padding:10px 16px 10px 0;border-top:1px solid var(--line)}#jobs thead th{border:0;color:var(--mut);font-weight:500;font-size:15px}#jobs tbody th{font-weight:600}
@media(max-width:720px){#steps>li{grid-template-columns:minmax(0,1fr)}#how .run{grid-template-columns:1fr 1fr}#jobs thead{display:none}#jobs tr{display:block;border-top:1px solid var(--line);padding:10px 0}#jobs th,#jobs td{display:block;border:0;padding:2px 0}.rec{grid-template-columns:88px minmax(0,1fr)}}
</style></head>""")
r("</main>\n","""</main>
<section id="how" hidden>
<div><h2>Follow one house from the sky to the list</h2><p>This is a house on County Road 459 in Keaton Beach. The model's call on it was wrong, so it shows every step. The pictures, scores and records below are from the actual run.</p></div>
<div class="run"><div><b>390</b><span>buildings scored by the model</span></div><div><b>42</b><span>unsure, so Claude looked</span></div><div><b>24</b><span>calls changed</span></div><div><b>18</b><span>left for a person to visit</span></div></div>
<ol id="steps">
<li><div><h3>1. NOAA's photos arrive</h3><p>A plane photographs the coast, and NOAA puts the pictures online for anyone to use. This one covers about 1.2 by 1.4 kilometers, and each pixel is about 14 centimeters of ground.</p><p class="by">Done by: NOAA</p></div>
<svg viewBox="0 0 900 640" role="img" aria-label="Aerial photo of Keaton Beach with the house marked"><image href="img/how-tile.jpg" width="900" height="900"/><rect x="527" y="210" width="36" height="36" fill="none" stroke="#35d6ff" stroke-width="5"/><text x="577" y="238" font-size="26" font-weight="600" fill="#fff" stroke="#000" stroke-width="5" paint-order="stroke">The house</text></svg></li>
<li><div><h3>2. Each building is cut out</h3><p>The Overture map supplies the outline of every building it knows. The outline picks out the 40-meter square around the house in the photos from before and after the storm. A house with no outline is never checked.</p><p class="by">Done by: ordinary code, with Overture's map. This is the job planned for cuGeo.</p></div>
<div class="two"><figure><svg viewBox="0 0 40 40" role="img" aria-label="The house in 2023"><image href="img/how-before.jpg" width="40" height="40"/><path d="M25.9 24.8V15.1H14.1L14.2 24.9Z" fill="none" stroke="#35d6ff" stroke-width=".5"/></svg><figcaption>August 31, 2023</figcaption></figure><figure><svg viewBox="0 0 40 40" role="img" aria-label="The house in 2024"><image href="img/how-after.jpg" width="40" height="40"/><path d="M25.9 24.8V15.1H14.1L14.2 24.9Z" fill="none" stroke="#35d6ff" stroke-width=".5"/></svg><figcaption>September 28, 2024</figcaption></figure></div></li>
<li><div><h3>3. A model scores it</h3><p>Clay, an open image model, turns the after photo into 1,024 numbers that describe what it sees. A small damage model reads those numbers and gives a score from 0 to 100. It learned from Keaton Beach buildings that Claude had labeled by eye.</p><p>This house scored 34, which counts as standing. But scores from 30 to 70 are treated as unsure, so it goes to a second look.</p><p class="by">Done by: Clay and a small damage model</p></div>
<div><img class="num" src="img/how-numbers.png" alt="The 1,024 numbers Clay produced for this house, drawn as colored cells"><div class="scale"><i></i></div><div class="ends"><span>0, standing</span><span>34, this house</span><span>100, gone</span></div></div></li>
<li><div><h3>4. The call is filed with its evidence</h3><p>GeoNeMo's knowledge base stores one record per building: the call, the score, the place, what the model can't tell, and links to NOAA's original photos. A fingerprint of each photo file shows if it was ever swapped.</p><p class="by">Done by: NVIDIA GeoNeMo</p></div>
<dl class="rec"><dt>Record</dt><dd><code>gkb_1XKZFRMCW7693Y1KJ9Y0NNRQJG</code></dd><dt>From</dt><dd>damage-finder</dd><dt>Call</dt><dd>The building is standing</dd><dt>Score</dt><dd>0.338</dd><dt>Evidence</dt><dd>2 NOAA photos, before and after</dd><dt>Limits</dt><dd>Scored from the after photo only. Doesn't grade partial damage.</dd></dl></li>
<li><div><h3>5. Claude takes a second look</h3><p>Claude gets both photos, without the score, and writes down what it sees. The house has tilted and moved, so "standing" was the wrong call.</p><p>The new record replaces the old one on the list. The old one stays in GeoNeMo, so anyone can see who changed what, and why.</p><p class="by">Done by: Claude, stored in NVIDIA GeoNeMo</p></div>
<div><dl class="rec"><dt>Record</dt><dd><code>gkb_2AAXDSVCJ72NKN8S1FVXWE50WW</code></dd><dt>From</dt><dd>damage-checker</dd><dt>Call</dt><dd class="hot">Can't be called from the photos</dd><dt>Reason</dt><dd>The house is tilted and has shifted. Someone needs to look at it.</dd><dt>Replaces</dt><dd><code>gkb_1XKZFRMCW7693Y1KJ9Y0NNRQJG</code></dd></dl></div></li>
<li><div><h3>6. The records become a brief</h3><p>Claude reads the current records back from GeoNeMo and writes where to go first. Before the brief is filed, a script checks its counts against the records. The brief also lists the records it was built from.</p><p class="by">Done by: Claude, stored in NVIDIA GeoNeMo</p></div>
<blockquote id="how-brief"></blockquote></li>
</ol>
<div><h2>What each part does, and what's still to come</h2><table id="jobs"><thead><tr><th>Part</th><th>Job</th><th>Today</th></tr></thead><tbody>
<tr><th>NVIDIA GeoNeMo</th><td>Keeps every call, its evidence and its history, so the three roles can build on each other's work</td><td>Working. 435 records from this run</td></tr>
<tr><th>Clay</th><td>Turns photos into numbers a damage model can score</td><td>Working, but run directly. GeoNeMo's own Clay add-on takes only satellite images so far</td></tr>
<tr><th>Claude</th><td>Checks the unsure buildings and writes the briefs</td><td>Working, but each step was started by hand. Next is to have it run when new photos land</td></tr>
<tr><th>NVIDIA cuGeo</th><td>Matches buildings to photos and streets on a GPU</td><td>Not used yet. Two towns are small enough for ordinary code. The whole coast is about 25,000 buildings</td></tr>
<tr><th>This page</th><td>Shows the list, and lets people correct it</td><td>A replay of one saved run. Your corrections stay in your browser</td></tr>
</tbody></table></div>
</section>
""")
r("function draw(){drawList();","let how=false;\nfunction view(h){how=h;document.querySelector('main').hidden=h;$('how').hidden=!h;$('how-btn').setAttribute('aria-pressed',h)}\nfunction draw(){drawList();")
r("$('s0').setAttribute('aria-pressed',!stop);$('s1').setAttribute('aria-pressed',!!stop)}","$('s0').setAttribute('aria-pressed',!stop&&!how);$('s1').setAttribute('aria-pressed',!!stop&&!how)}")
r("$('s0').onclick=()=>{stop=0;","$('how-btn').onclick=()=>{view(!how);draw();scrollTo(0,0)};\n$('s0').onclick=()=>{view(false);stop=0;")
r("$('s1').onclick=()=>{stop=1;","$('s1').onclick=()=>{view(false);stop=1;")
r("new ResizeObserver(()=>{if(T.length","new ResizeObserver(()=>{if(!how&&T.length")
r("B=d.briefs;","B=d.briefs;$('how-brief').textContent=B[0].text;")
i=s.index("<div><h2>How it was made</h2>"); j=s.index("</div>",i)
s=s[:i]+"<div><h2>What isn't live</h2><p>This page replays one saved run. Claude started each step by hand, and your corrections stay in your browser. Open \"How it works\" at the top to follow one house through every step.</p>"+s[j:]
open(p,'w').write(s)
