// Use cases: a question asked with the average of ten known examples, and its review list. Shares the page's map, `turn` and `last`.
const cases = (() => {
  const out = $('cresult'), esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])), pc = v => v < .01 ? 'under 1%' : Math.round(v * 100) + '%';
  // use-cases.json says whether the known sites are outlines or only points; with points nothing may be called missing from the map.
  const WORDS = { points: ['No known site in this square (points only)', 'Known site close by', 'Known site in this square'], outlines: ['Not on this map: check', 'On the map', 'On the map'] };
  const TALLY = { points: ['with no known site inside (points only)', 'with a known site close by', 'with a known site inside'], outlines: ['not on this map: check', 'on the map', 'on the map'] };
  const SHORT = { points: ['None known', 'Close by', 'Yes'], outlines: ['Not on it', 'On the map', 'On the map'] };
  let list = [], d = null, rects = [], show = 'all', at = 0;
  const mark = (m, words) => `<span class="mark m${m.known}"><i></i>${words[d.case.listing][m.known]}</span>`;
  const shown = () => d.matches.map((m, i) => i).filter(i => show === 'all' || (show === 'none') === (d.matches[i].known === 0));

  function select(i, move) {
    at = i; const s = shown(), k = s.indexOf(i), m = d.matches[i];
    rects.forEach((r, j) => { r.classList.toggle('on', j === i); r.classList.toggle('off', !s.includes(j)); });
    if (m) $('boxes').append(rects[i]);                    // draw it on top
    out.querySelectorAll('#clist tr[data-i]').forEach(r => { r.hidden = !s.includes(+r.dataset.i); if (+r.dataset.i === i) r.setAttribute('aria-current', 'true'); else r.removeAttribute('aria-current'); });
    $('cone').innerHTML = `<img alt="Satellite picture of place ${i + 1}" src="/chip?tile=${m.tile}"><div><p><b>Place ${i + 1}</b> of ${d.matches.length} by likeness, score ${m.similarity.toFixed(2)}</p><p>${mark(m, WORDS)}</p>${m.site ? `<p>${esc(m.site)}</p>` : ''}
      <p class="soft">${m.known ? `Outlines of this kind cover ${pc(m.covered)} of the square.` : m.main ? `The map lists mostly ${esc(m.main)} here (${pc(m.main_covered)} of the square).` : 'The map lists no land use here.'}</p>
      <p><b>${fmt(m.buildings)}</b> buildings inside</p><p><b>${fmt(m.near)}</b> inside or within 500 m</p><p class="soft">${m.lat}, ${m.lon}</p></div>`;
    $('cat').textContent = `${k + 1} of ${s.length} shown`; $('cprev').disabled = k <= 0; $('cnext').disabled = k >= s.length - 1;
    if (move) centre(m, d.size, 2.5);
  }
  const step = n => { const s = shown(), k = s.indexOf(at) + n; if (k >= 0 && k < s.length) select(s[k], true); };
  function filter(f) { show = f; $('cfilter').querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.f === f)); const s = shown(); select(s.includes(at) ? at : s[0], false); }

  function draw() {
    const c = d.case, n = [0, 1, 2].map(k => d.matches.filter(m => m.known === k).length), pts = c.listing === 'points', none = n[0], some = n[1] + n[2], big = c.way === 'largest';
    out.innerHTML = `<h2 tabindex="-1">${c.question}</h2><p class="soft">For: ${c.who}.</p>
      <p>HeavyDB compared every square with the average of ten known examples (yellow on the map). These are the ${d.matches.length} closest. They are <b>leads to check</b>, not findings.</p>
      <ul class="tally">${(pts ? [2, 1, 0] : [2, 0]).map(k => { const count = !pts && k === 2 ? some : n[k]; return `<li><span class="mark m${k}"><i></i><span><b>${count}</b> ${TALLY[c.listing][k]}</span></span></li>`; }).join('')}</ul>
      ${c.totals ? `<div class="nums" style="margin-bottom:12px"><div><b>${fmt(d.inside.buildings)}</b>buildings in the ${d.matches.length} squares</div><div><b>${fmt(d.nearby.buildings)}</b>in them or within 500&nbsp;m</div></div>` : ''}
      <h2>Go through the list</h2>
      <div id="cfilter" role="group" aria-label="Which places to show"><button data-f="all">All ${d.matches.length}</button>${none ? `<button data-f="none">${pts ? 'No known site' : 'Not on this map'} (${none})</button>` : ''}${some ? `<button data-f="some">${pts ? 'Known site here or close by' : 'On the map'} (${some})</button>` : ''}</div>
      <div id="cview"><div class="step"><button id="cprev">Previous</button><span id="cat" class="soft" role="status"></span><button id="cnext" class="go">Next</button></div><div id="cone" class="one"></div></div>
      <div id="clist" tabindex="0" role="region" aria-label="All places"><table><thead><tr><th>Place</th><th>${pts ? 'Known site' : 'Map'}</th><th>Buildings</th><th>+ 500 m</th></tr></thead><tbody>${d.matches.map((m, i) => `<tr data-i="${i}"><td><button>${i + 1}</button></td><td>${mark(m, SHORT)}</td><td>${fmt(m.buildings)}</td><td>${fmt(m.near)}</td></tr>`).join('')}</tbody></table></div>
      <a id="csave" href="/case.csv?click=${d.click}" download>Save the list as a spreadsheet (CSV)</a>
      <h2>How far to trust it</h2>
      <div class="worth"><p><b>Tested on places it had not been shown:</b> on average ${pc(c.hits[0])} of the 25 closest squares held a known ${c.one} (${pc(c.hits[1])} to ${pc(c.hits[2])} over 20 tries). Squares picked at random: ${pc(c.random)}. The list of known sites is incomplete, so this share runs low.</p>
        ${pts ? '' : `<p><b>A second count, with full outlines:</b> ${pc(c.hits_outlines[0])} of the 25 closest (${pc(c.hits_outlines[1])} to ${pc(c.hits_outlines[2])}) had this kind of land on at least 1% of the square, against ${pc(c.random_outlines)} at random. This one also counts small sites, so the two numbers can't be compared.</p>`}
        <p><b>Separately, one look by eye</b> at one set of 25, by the AI assistant that built this page: ${c.eye[0]} known or clearly right, ${c.eye[1]} wrong, ${c.eye[2]} can't tell. That is an impression of one search, not a measured accuracy.</p>
        ${big ? `<p>This kind missed our own bar at first (${pc(c.hits_averaged[0])} with ten random examples). We added it with the ten largest examples after seeing the numbers, so expect a little less elsewhere.</p>` : ''}
        ${pts ? '<p><b>Known sites are single points here,</b> without their outlines. A large site can reach into a square that shows none, so "no known site" does not mean it is missing from the map.</p>' : ''}
        <p>${pts ? 'Known sites come' : '<b>The map itself is incomplete.</b> "Not on this map" is a lead to check. It never means that something is wrong there, and the search can be the one that is wrong. The outlines come'} from Overture Maps, a public map and not an agency's land use record. An agency could use its own parcels or zoning table instead.</p></div>
      <details><summary>What it doesn't find well</summary><p style="margin-top:8px">We tested 15 kinds of place and kept four. These did not work well enough: cemeteries, landfills, solar farms, rail yards, marinas, tank farms, airports, power plants and shopping areas. Many are too small or too varied for a square 1.28 km wide.</p>
        <p>Highway interchanges and overpasses failed too: the matches were dense city blocks, not interchanges. Clusters of very large buildings came close, but the building table answers that directly.</p></details>
      <details><summary>Time in HeavyDB, and the queries</summary><table>${d.steps.map(s => `<tr><td>${s.name}</td><td>${Math.round(s.ms)} ms</td></tr>`).join('')}<tr><td><b>Total</b></td><td><b>${Math.round(d.steps.reduce((t, s) => t + s.ms, 0))} ms</b></td></tr></table>${d.steps.map(s => `<div style="margin-top:8px">${s.name}</div><pre>${esc(s.sql)}</pre>`).join('')}</details>`;
    $('cprev').onclick = () => step(-1); $('cnext').onclick = () => step(1);
    $('cfilter').querySelectorAll('button').forEach(b => b.onclick = () => filter(b.dataset.f));
    out.querySelectorAll('#clist td button').forEach((b, i) => b.onclick = () => select(i, true));
  }
  const press = k => $('caselist').querySelectorAll('button').forEach((b, i) => b.setAttribute('aria-pressed', i === k));
  async function ask(k) {
    const mine = ++turn; say('Searching…'); last = null; how.busy(); clear(); $('result').hidden = true; press(k);
    let r; try { r = await (await fetch('/case?case=' + k)).json(); } catch { r = { error: 'The demo server is not answering.' }; }
    if (mine !== turn) return;
    $('boxes').replaceChildren();
    if (r.error) { press(-1); how.done(r.error); return say(r.error, true); }
    say(''); d = r; show = 'all'; at = 0; draw(); out.hidden = false;
    d.case.examples.forEach(e => box(e, d.size, 'pick')); rects = d.matches.map(m => box(m, d.size, 'hit top m' + m.known));
    z = 0; place(); x = (map.clientWidth - V * z) / 2; y = (map.clientHeight - V * z) / 2; place(); filter('all');
    last = d; how.done(); out.querySelector('h2').focus({ preventScroll: true }); out.scrollIntoView({ block: 'nearest' });
  }
  function clear() { d = null; out.hidden = true; out.replaceChildren(); press(-1); }
  return { clear, ask, start(all) { list = all || []; $('cbox').hidden = !list.length; $('caselist').replaceChildren(...list.map((c, i) => { const b = document.createElement('button'); b.innerHTML = `${c.name}<small>${c.question}</small>`; b.setAttribute('aria-pressed', false); b.onclick = () => ask(i); return b; })); } };
})();
