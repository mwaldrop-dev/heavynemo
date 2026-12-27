// Speed test view. The server does the timing; this page only picks one of the fixed choices, shows the progress and draws the shapes.
const speed = (() => {
  const box = $('shapes'), cv = box.querySelector('canvas'), NAMES = { cugeo: 'HeavyDB with cuGeo', plain: 'HeavyDB alone' };
  let open = false, from = null, c = null, task = 0, size = 1, state = { running: false, id: 0 }, at = 0, drawn = null, timer = 0;
  const secs = s => s < 10 ? s.toFixed(2) + ' s' : s < 60 ? s.toFixed(1) + ' s' : `${Math.floor(s / 60)} min ${String(Math.floor(s % 60)).padStart(2, '0')} s`;
  const about = s => s < 8 ? 'a few seconds' : s < 55 ? `about ${Math.round(s / 5) * 5} seconds` : s < 100 ? 'about a minute and a half' : `about ${Math.ceil(s / 60)} minutes`;
  const early = (t = task, n = size) => c.earlier && c.earlier.runs[`${c.tasks[t][0]}-${c.sizes[n][0]}`];
  const post = p => fetch(p, { method: 'POST', headers: { 'X-Speed-Test': '1' } }).then(r => r.json());

  function choices() {
    const row = (id, list, now, pick) => $(id).querySelectorAll('button').length ? $(id).querySelectorAll('button').forEach((b, i) => { b.setAttribute('aria-pressed', i === now()); b.disabled = state.running; })
      : list.forEach((words, i) => { const b = document.createElement('button'); b.textContent = words; b.setAttribute('aria-pressed', i === now()); b.onclick = () => { pick(i); drawn = null; at = 0; if (!state.running) state = { running: false, id: state.id }; show(); }; $(id).append(b); });
    row('stask', c.tasks.map(t => t[1]), () => task, i => task = i); row('ssize', c.sizes.map(s => s[1]), () => size, i => size = i);
  }
  function show() {
    if (!c) return; choices();
    const e = early(), r = state.results || {}, run = state.running, now = run ? (performance.now() - at) / 1000 : 0;
    const go = $('srun'); go.hidden = run; $('sstop').hidden = !run; $('sstop').disabled = !!state.stopping; $('sstop').textContent = state.stopping ? 'Cancelling…' : 'Cancel';
    go.textContent = e && e.all > 55 ? `Run both, ${about(e.all)}` : 'Run both';
    const wait = { waiting: 'Waiting for another query to finish.', warming: 'Getting ready: both sides warm up first, not timed.', cugeo: 'First: HeavyDB with cuGeo.', plain: 'Second: HeavyDB alone.', drawing: 'Both are timed. Fetching shapes for the map.', tidying: 'Freeing the memory this size needed.' };
    $('swait').textContent = run ? (state.stopping && state.phase !== 'tidying' ? (state.phase === 'cugeo' ? 'cuGeo finishes the step it is on, then HeavyDB stops.' : 'Asking HeavyDB to stop.') : wait[state.phase] || '')
      : e ? `Expect ${about(e.all)} in all${e.plain > 55 ? `; HeavyDB alone needs ${about(e.plain)} of that` : ''}.` : 'How long this takes has not been measured on this computer.';
    const t = {}; for (const k in NAMES) t[k] = r[k] ? r[k].seconds : run && state.phase === k ? now : null;
    const top = Math.max(t.cugeo || 0, t.plain || 0, run && !r.plain && e ? e.plain : 0, .001);
    for (const k in NAMES) { const b = $('s-' + k), v = b.querySelector('.t'); v.textContent = t[k] == null ? '–' : secs(t[k]); v.classList.toggle('live', !r[k]); b.querySelector('.rail i').style.width = (t[k] || 0) / top * 100 + '%'; }
    result(r); $('sopen').textContent = run ? 'Speed test (running now)' : 'Speed test, with and without cuGeo';
    const q = c.sql, n = c.sizes[size][0], w = c.tasks[task][0]; $('ssql').textContent = ['cugeo', 'plain'].map(k => `-- ${NAMES[k]}\n${q[w + '-' + k].replaceAll('{n}', n)}`).join('\n\n');
  }
  let said = '';
  function result(r) {
    let h = '';
    if (state.end === 'failed') h = `<b class="big-answer">The test failed</b><p></p>`;
    else if (state.end === 'stopped') h = '<b class="big-answer">Cancelled</b><p>HeavyDB has stopped the query. There is no comparison, because both sides have to finish.</p>';
    else if (r.cugeo && r.plain) {
      const f = r.plain.seconds / r.cugeo.seconds, d = Math.abs(r.plain.area_m2 - r.cugeo.area_m2) / r.plain.area_m2, same = r.plain.rows === r.cugeo.rows && d < 1e-6;
      h = `<b class="big-answer">${f >= 1.05 ? f.toFixed(1) + ' times faster with cuGeo' : f > .95 ? 'About equally fast' : (1 / f).toFixed(1) + ' times slower with cuGeo'}</b>
        <p><b>${same ? 'The two results agree.' : 'The two results do not agree.'}</b> ${r.plain.rows === r.cugeo.rows ? `Both made ${fmt(r.plain.rows)} shapes` : `cuGeo made ${fmt(r.cugeo.rows)} shapes, HeavyDB alone ${fmt(r.plain.rows)}`}, with a total area of ${(r.cugeo.area_m2 / 1e6).toFixed(3)} km² and ${(r.plain.area_m2 / 1e6).toFixed(3)} km². ${d < 1e-12 ? 'There is no measurable difference.' : `They differ by 1 part in ${fmt(Math.round(1 / d))}.`}</p>
        <p class="soft">Timed just now on this computer, ${fmt(c.sizes[state.size][0])} buildings.</p>`;
    }
    if (h !== said) { said = h; $('sresult').innerHTML = h; if (state.end === 'failed') $('sresult').querySelector('p').textContent = state.error || ''; }
  }
  async function poll() {
    clearTimeout(timer); let s; try { s = await (await fetch('/speed/state')).json(); } catch { if (open) $('swait').textContent = 'The demo server is not answering.'; timer = setTimeout(poll, 2000); return; }
    const was = state; if (!s.id || (was.id === s.id && !was.running && !s.running)) return show();
    state = s; if (s.running || s.end) { task = s.task; size = s.size; } at = performance.now() - 1000 * (s.elapsed || 0); show();
    if (s.running) timer = setTimeout(poll, 300); else if (s.drawn) { drawn = await (await fetch('/speed/shapes')).json(); if (open) draw(); }
  }
  const tick = () => { if (open && state.running && !document.hidden) show(); if (open) setTimeout(tick, matchMedia('(prefers-reduced-motion: reduce)').matches ? 1000 : 100); };

  function draw() {
    const w = box.clientWidth, h = box.clientHeight, dpr = devicePixelRatio || 1, g = cv.getContext('2d'); cv.width = w * dpr; cv.height = h * dpr; g.scale(dpr, dpr);
    box.querySelector('p').hidden = !!drawn; $('skey').hidden = $('sscale').hidden = !drawn; if (!drawn) return;
    const k = Math.max(w, h) / drawn.wide, ox = (w - drawn.wide * k) / 2, oy = (h - drawn.wide * k) / 2, col = n => css('--' + n);
    const put = (list, fill, line, wide = 1.5, dash = []) => { g.setLineDash(dash); for (const p of list) { g.beginPath(); for (const r of p) { r.forEach(([a, b], i) => g[i ? 'lineTo' : 'moveTo'](ox + a * k, oy + (drawn.wide - b) * k)); g.closePath(); } if (fill) { g.fillStyle = fill; g.fill('evenodd'); } if (line) { g.strokeStyle = line; g.lineWidth = wide; g.stroke(); } } };
    const buf = drawn.task === 'buffer';
    if (buf) { put(drawn.buildings, col('edge')); put(drawn.cugeo, col('zone-fill'), col('cugeo'), 2.5); }
    else { put(drawn.buildings, col('edge')); put(drawn.cugeo, col('cugeo')); put(drawn.zones, null, col('pick'), 2.5); }
    put(drawn.plain, null, col('mark'), 1.2, [4, 4]);
    const key = [[`border-color:var(--edge);background:var(--edge)`, buf ? 'building' : 'part of a building outside'], [buf ? 'border-color:var(--cugeo);background:var(--zone-fill)' : 'border-color:var(--cugeo);background:var(--cugeo)', 'result from cuGeo'], ['border-color:var(--mark);border-style:dashed', 'outline from HeavyDB alone'], ...(buf ? [] : [['border-color:var(--pick)', 'neighborhood outline']])];
    $('skey').innerHTML = key.map(([s, t]) => `<span><i style="${s}"></i>${t}</span>`).join('');
    const off = drawn.worst_m2 < 1e-4 ? 'less than 1 cm²' : drawn.worst_m2 < .01 ? 'less than 100 cm²' : drawn.worst_m2.toFixed(2) + ' m²';
    $('sscale').textContent = `Lower Manhattan, from the ${c.sizes.find(s => s[0] === drawn.size)[1]} buildings you tested. ${drawn.same_ids ? `The ${fmt(drawn.pairs)} shapes from each side differ by ${off} at most.` : 'The two sides did not return the same shapes here.'}`;
  }
  function details() {
    $('sthreads').textContent = c.threads; $('scap').textContent = c.cap_gb ? `, where cuGeo may use up to ${c.cap_gb} GB` : '';
    const e = c.earlier; $('searly').innerHTML = !e ? '<p>No earlier runs were saved on this computer.</p>' : `<p><b>Earlier runs</b>, ${e.measured}. These are not from your test.</p><table><tr><th>Task and buildings</th><th>With cuGeo</th><th>Alone</th></tr>${c.tasks.flatMap((t, i) => c.sizes.map((s, j) => { const r = early(i, j); return r ? `<tr><td>${t[0] === 'buffer' ? '10 m around' : 'Cut to outlines'}, ${s[1]}</td><td>${secs(r.cugeo)}</td><td>${secs(r.plain)}</td></tr>` : ''; })).join('')}</table>`;
  }
  async function toggle(on, back) {
    open = on; document.body.classList.toggle('wide', on); document.body.classList.toggle('racing', on); $('speed').hidden = box.hidden = !on; $('main').inert = on; place();
    if (!on) { const f = from; from = null; if (f && back) return how.open(); $('sopen').focus(); if (last && last.matches) centre(last.chosen, last.size); return; }
    $('sclose').textContent = from ? 'Back to How it works' : 'Back to results'; $('stitle').focus({ preventScroll: true });
    try { if (!c) { const r = await fetch('/speed/choices'); if (!r.ok) throw 0; c = await r.json(); details(); } } catch { $('swait').textContent = 'The demo server is not answering.'; return; }
    show(); draw(); await poll(); tick();
  }
  $('srun').onclick = async () => { drawn = null; draw(); $('srun').disabled = true; try { const s = await post(`/speed/start?task=${task}&size=${size}`); if (s.error) $('swait').textContent = s.error; else { state = s; at = performance.now(); show(); $('sstop').focus(); poll(); } } catch { $('swait').textContent = 'The demo server is not answering.'; } $('srun').disabled = false; };
  $('sstop').onclick = () => { state.stopping = true; show(); post('/speed/stop').catch(() => {}); };
  $('sopen').onclick = () => toggle(true); $('sclose').onclick = () => toggle(false, true);
  for (const e of ['pointerdown', 'wheel']) box.addEventListener(e, v => v.stopPropagation());
  addEventListener('resize', () => { if (open) draw(); });
  addEventListener('keydown', e => { if (open && e.key === 'Escape') { toggle(false, true); e.preventDefault(); } });
  fetch('/speed/state').then(r => r.json()).then(s => { if (s.running) $('sopen').textContent = 'Speed test (running now)'; }).catch(() => {});
  return { open(fromHow) { from = fromHow; toggle(true); } };
})();
