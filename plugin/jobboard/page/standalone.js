/* Job Board standalone runtime: the small part of the claude.ai dashboard runtime that the board page uses
 * (dash.loader, dash.calc, dash.draw, dash.data, dash.colors), so the same page runs as a plain HTML file.
 * The snapshot is either embedded (window.JB_SNAPSHOT) or fetched from window.JB_SNAPSHOT_URL. */
(function () {
  const loaders = {}, calcs = {}, draws = {}, cache = {};
  let answer = window.JB_SNAPSHOT || null, failed = null, scheduled = false;

  const data = (name) => {
    if (cache[name]) return cache[name];
    if (failed) return {status: 'error', data: null, error: failed};
    if (!answer) return {status: 'loading', data: null};
    let out;
    if (loaders[name]) {
      try { const r = loaders[name].fn({answer}); out = {status: 'ok', data: r.data, meta: r.meta}; }
      catch (e) { out = {status: 'error', data: null, error: String(e)}; }
    } else if (calcs[name]) {
      const ins = calcs[name].inputs.map(data);
      if (ins.some((d) => d.status === 'loading')) return {status: 'loading', data: null};
      if (ins.some((d) => d.status !== 'ok')) out = {status: 'error', data: null};
      else {
        try { out = {status: 'ok', data: calcs[name].fn(...ins.map((d) => d.data)), meta: ins[0].meta}; }
        catch (e) { out = {status: 'error', data: null, error: String(e)}; }
      }
    } else return {status: 'error', data: null, error: 'no data set ' + name};
    cache[name] = out;
    return out;
  };

  const run = (name) => {
    const fn = draws[name];
    if (!fn) return;
    document.querySelectorAll('[data-draw="' + name + '"]').forEach((el) => {
      try { fn(el); } catch (e) { console.error('draw ' + name, e); }
    });
  };
  // first drawing after the page script has registered everything (as the hosted runtime does once data loads)
  const all = () => { scheduled = false; Object.keys(draws).forEach(run); };
  const later = () => { if (!scheduled) { scheduled = true; setTimeout(all, 0); } };

  window.dash = {
    loader: (name, spec) => { loaders[name] = spec; },
    calc: (name, spec) => { calcs[name] = spec; },
    draw: (name, fn) => { if (fn) { draws[name] = fn; later(); } else run(name); },
    data,
    colors: ['#2f6bd8', '#d9762b', '#2e9467', '#b04f8c', '#7a5fd3', '#b99a1c', '#2f97ad', '#cf4b4b']
  };

  if (!answer && window.JB_SNAPSHOT_URL) {
    fetch(window.JB_SNAPSHOT_URL, {cache: 'no-store'})
      .then((r) => { if (!r.ok) throw new Error(r.status + ' ' + r.statusText); return r.json(); })
      .then((j) => { answer = j; later(); })
      .catch((e) => { failed = 'The snapshot did not load: ' + e.message; later(); });
  }
})();
