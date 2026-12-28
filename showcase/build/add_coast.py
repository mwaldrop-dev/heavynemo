# Adds the coast results to the page that build.py makes. Run once, on a fresh index.html.
P='/home/user/geonemo-showcase/index.html';h=open(P).read()
def sub(a,b):
    global h
    assert h.count(a)==1,(h.count(a),a);h=h.replace(a,b)
T=[('Keaton Beach',101),('Steinhatchee',82),('Spring Warrior and Dark Island',23),('Horseshoe Beach',21),('Jena',13),('Between towns',12),('Dekle Beach',9),('Suwannee',7),('Cedar Key',3)]
assert sum(n for _,n in T)==271
bars=''.join(f'<li><span>{t}</span><b>{n}</b><i style="width:{n/101*100:.0f}%"></i></li>' for t,n in T)
C=[('Dekle Beach','wrecked','Aug 8','Sept 28'),('South of Keaton Beach','only the slab is left','Aug 8','Sept 28'),('Steinhatchee','wrecked','Aug 8','Sept 28'),('Steinhatchee','moved off its spot','Aug 8','Sept 28'),('Suwannee','gone','Aug 7','Oct 2'),('North of Keaton Beach','gone','Aug 8','Sept 28')]
pairs=''.join(f'<figure><div><img loading="lazy" src="img/coast-{i}a.jpg" alt="{p}, {a}: a building stands inside the outline"><img loading="lazy" src="img/coast-{i}b.jpg" alt="The same place, {b}: {s}"></div><figcaption><b>{p}</b>{s[0].upper()+s[1:]}. {a} and {b}, 2024</figcaption></figure>' for i,(p,s,a,b) in enumerate(C,1))
sec=f'''<section class="coast" id="coast"><div class="wide"><h2>Then the same check ran on the whole coast</h2><p class="lead">A laptop scored 603,638 buildings along Florida's Gulf coast in 2 hours 11 minutes. The first list held many lots that were empty before the storm. So for the Big Bend, where Helene came ashore, each building was also compared with a photo NOAA took seven weeks earlier. Claude then looked at every pair on the list.</p>
<div class="run"><div><b>603,638</b><span>buildings scored along the coast</span></div><div><b>6,335</b><span>in the Big Bend compared with August</span></div><div><b>608</b><span>listed, and looked at by Claude</span></div><div><b>271</b><span>gone, wrecked or off their spot after Helene</span></div></div>
<div class="pairs">{pairs}</div>
<div class="own"><div><h3>Where the 271 are</h3><ol class="tally">{bars}</ol><p class="fine">Each place takes in the land around it, so the two towns' numbers differ from the map above. That map also compares with 2023, not August 2024.</p></div>
<ul><li><b>Structures, not homes</b>Many are carports, sheds and boathouses. Buildings under 40 square meters were never checked.</li>
<li><b>Some are missing</b>Claude couldn't tell for 112 more, mostly under trees, and the model will have passed over others. We don't know how many.</li>
<li><b>The cause isn't proven</b>These stood on August 7 or 8 and didn't after Helene. That fits the storm, but a photo can't prove it for any one building. Nobody has checked on the ground.</li>
<li><b>The rest of the coast isn't shown</b>Outside the Big Bend we couldn't tell when a building went, so those results stay off this page.</li></ul></div>
</div></section>
'''
a='<section class="detail" id="detail" aria-live="polite"></section>\n</div>\n'
sub(a,a+sec)
sub('</style>','''.coast{border-top:3px solid var(--ink);padding-block:clamp(30px,4vw,52px)}.coast h2{font-size:clamp(26px,3vw,36px);line-height:1.1;margin:0 0 8px;text-wrap:balance}.coast .lead{font-size:17px;max-width:72ch;margin:0}
.coast .run{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin:22px 0;border-block:3px solid var(--ink)}
.pairs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:22px 20px;margin:0 0 34px}.pairs figure div{display:grid;grid-template-columns:1fr 1fr;gap:3px}.pairs img{display:block;width:100%;aspect-ratio:1;border-radius:3px;background:#26302d}.pairs figcaption{font-size:15px;margin-top:6px}.pairs figcaption b{display:block;color:var(--ink)}
.coast h3{font-size:20px;margin:0 0 10px;font-weight:750}.tally{list-style:none;margin:0 0 14px;padding:0;display:grid;gap:8px}.tally li,.own .tally li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 12px;padding:0;border:0}.tally i{grid-column:1/-1;height:10px;border-radius:2px;background:var(--red);min-width:3px}.coast .own li b{display:block}
@media(max-width:900px){.pairs{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:720px){.coast .run{grid-template-columns:1fr 1fr}}@media(max-width:560px){.pairs{grid-template-columns:minmax(0,1fr)}}
</style>''')
sub('and the streets are ranked by how many.</p>','and the streets are ranked by how many. The same check then ran on 603,638 buildings along the coast.</p>')
sub('On a laptop GPU, Clay described 138 storm photos a second, against 3 on its processor.','On a laptop GPU, the storm model got through 603,638 buildings in 2 hours 11 minutes. At the speed we measured on its processor, that would take about 58 hours.')
sub('Working for the whole coast, about 724,000 buildings under the photos. Those damage results aren\'t ready to show. The two towns here used ordinary code','Working for the whole coast, about 727,000 buildings under the photos. The two towns on the map used ordinary code')
sub('<div><h2>What each part does, and what\'s still to come</h2>','''<div style="margin-bottom:36px"><h2>What changed on the whole coast</h2><p>Trained on one small town, the model called 23% of the coast's buildings gone. Many of those were empty lots, trees or dark photos, which it hadn't learned to tell apart. Claude labeled more examples from all along the coast, and the retrained model flagged 1.6%.</p><p>That still couldn't say when a building went. NOAA had photographed the Big Bend on August 7 and 8, 2024, after another storm, so every building there got a second score from that photo. A place made the list if something stood in August and didn't after Helene.</p><p>Even then, the list needed checking. Of the 393 new places on it that Claude could judge, 180 had lost their building or had it moved. The second look is what makes the list usable.</p><p><a class="btn" href="#storm">See the coast results</a></p></div>
<div><h2>What each part does, and what's still to come</h2>''')
sub('The before photos are from August 31, 2023, the day after Hurricane Idalia.','On the map, the before photos are from August 31, 2023, the day after Hurricane Idalia. The coast check uses August 7 and 8, 2024, after Hurricane Debby.')
open(P,'w').write(h)
