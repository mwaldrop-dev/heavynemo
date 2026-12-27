// Two reading views: "Pick your parts" (in page.html) and "Data sources" (the list in sources.json, which sources.py makes from the files and the database).
const views = (() => {
  const body = $('dbody'), esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const link = u => `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(u.replace(/^https:\/\//, ''))}</a>`;
  const facts = d => `<dl>${Object.entries(d).filter(([k]) => k !== 'name' && k !== 'link').map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}<dt>Publisher's page</dt><dd>${link(d.link)}</dd></dl>`;
  let got = false, from = null, now = null;                     // now: the open view, its body and its close button
  function draw(s) {
    body.innerHTML = `<h2 tabindex="-1">Data sources</h2><p>What this demo is made from. Counts were read from the files and the database, unless a line says otherwise.</p><p class="soft">${s.notes.map(esc).join(' ')}</p>
      ${s.data.map(d => `<section class="src"><h3>${esc(d.name)}</h3>${facts(d)}</section>`).join('')}
      <section class="src"><h3>Made by us from these</h3><dl>${s.made.map(([a, b]) => `<dt>${esc(a)}</dt><dd>${esc(b)}</dd>`).join('')}</dl></section>
      <section class="src"><h3>Model: ${esc(s.model.name)}</h3><p class="soft">A model, not a data set.</p>${facts(s.model)}</section>
      <section class="src"><h3>Software</h3><dl>${s.software.map(([a, b, u]) => `<dt>${esc(a)}</dt><dd>${esc(b)}<br>${link(u)}</dd>`).join('')}</dl></section>`;
  }
  async function open(id, inside, shut, e) {
    from = e.currentTarget; $(shut).textContent = from.id === 'dhow' ? 'Back to How it works' : 'Back to results';
    for (const b of ['sclose', 'hclose', 'pclose', 'dclose']) if (!$(b).closest('section').hidden) $(b).click();   // one view at a time; the speed test may go back to How it works
    if (id === 'sources' && !got) try { draw(await (await fetch('/sources')).json()); got = true; } catch { body.innerHTML = '<h2 tabindex="-1">Data sources</h2><p>The demo server is not answering.</p>'; }
    now = [id, shut]; document.body.classList.add('wide'); $(id).hidden = false; place(); $(inside).scrollTop = 0; $(inside).querySelector('h2').focus({ preventScroll: true });
  }
  function close() { if (!now) return; const how1 = from.id === 'dhow'; $(now[0]).hidden = true; now = null; document.body.classList.remove('wide'); place(); if (how1) return how.open(); (from.offsetParent ? from : $('dopen')).focus(); }
  for (const id of ['dopen', 'dhow', 'dcredit']) $(id).onclick = e => open('sources', 'dbody', 'dclose', e);
  $('popen').onclick = e => open('parts', 'pbody', 'pclose', e);
  $('dclose').onclick = $('pclose').onclick = close;
  addEventListener('keydown', e => { if (e.key === 'Escape') close(); });
  return { close };                                             // the page calls it when a search starts
})();
