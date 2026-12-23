(function () {
  var el = function (tag, cls, txt) { var e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
  var P = function (v) { return Math.round(100 * v) + '%'; };
  var NAMES = {btc: 'Bitcoin · since 2014', gold: 'Gold (spot) · since 1982', spx: 'S&P 500 · since 1990', robotics: 'Robotics · SOXX since 2001', nuclear: 'Nuclear · URA since 2010', quantum: 'Quantum · QTUM since 2018', biotech: 'Biotech · XBI since 2006'};
  var SVG = 'http://www.w3.org/2000/svg';
  var s = function (tag, attrs) { var e = document.createElementNS(SVG, tag); for (var k in attrs) e.setAttribute(k, attrs[k]); return e; };

  function chart(box, r) {
    var pts = r.pts.filter(function (p) { return p[1] > 0; });
    var W = 340, H = 150, m = {t: 22, r: 34, b: 20, l: 0};
    var t0 = Date.parse(pts[0][0]), t1 = Date.parse(pts[pts.length - 1][0]);
    var x = function (d) { return m.l + (Date.parse(d) - t0) / (t1 - t0) * (W - m.l - m.r); };
    var vals = pts.map(function (p) { return p[2]; }).concat(pts.filter(function (p) { return p.length > 3; }).map(function (p) { return p[3]; })).concat([r.base]);
    var lo = Math.max(0, Math.min.apply(null, vals) - 0.04), hi = Math.min(1, Math.max.apply(null, vals) + 0.03);
    var y = function (v) { return H - m.b - (v - lo) / (hi - lo) * (H - m.t - m.b); };
    var lp = pts.map(function (p) { return Math.log(p[1]); }), plo = Math.min.apply(null, lp), phi = Math.max.apply(null, lp);
    var yp = function (v) { return H - m.b - (Math.log(v) - plo) / (phi - plo) * (H - m.t - m.b); };
    var svg = s('svg', {viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': NAMES[r.key] + ': weekly bottom odds and price'});
    [lo, (lo + hi) / 2, hi].forEach(function (v) { svg.appendChild(s('line', {x1: m.l, x2: W, y1: y(v), y2: y(v), stroke: 'var(--chart-grid)'})); var tx = s('text', {x: W, y: y(v) - 4, 'text-anchor': 'end', class: 'val'}); tx.textContent = P(v); svg.appendChild(tx); });
    svg.appendChild(s('line', {x1: m.l, x2: W, y1: H - m.b, y2: H - m.b, stroke: 'var(--chart-baseline)', 'stroke-width': 1.5}));
    var y0 = new Date(t0).getUTCFullYear(), y1 = new Date(t1).getUTCFullYear(), step = Math.max(1, Math.ceil((y1 - y0) / 5));
    for (var yr = y0 + 1; yr <= y1; yr += step) { var xx = x(yr + '-01-01'); if (xx < 14 || xx > W - 14) continue; var tx = s('text', {x: xx, y: H - 4, 'text-anchor': 'middle', class: 'yr'}); tx.textContent = yr; svg.appendChild(tx); }
    var path = function (f, sel) { var d = ''; pts.forEach(function (p, i) { if (sel && !sel(p)) return; d += (d ? 'L' : 'M') + x(p[0]).toFixed(1) + ',' + f(p).toFixed(1); }); return d; };
    svg.appendChild(s('path', {d: path(function (p) { return yp(p[1]); }), fill: 'none', stroke: 'var(--chart-8)', 'stroke-width': 1.5, 'stroke-dasharray': '2 3', opacity: 0.8}));
    svg.appendChild(s('line', {x1: m.l, x2: W - m.r, y1: y(r.base), y2: y(r.base), stroke: 'var(--chart-baseline)', 'stroke-dasharray': '5 4', opacity: 0.6}));
    svg.appendChild(s('path', {d: path(function (p) { return y(p[2]); }), fill: 'none', stroke: 'var(--chart-1)', 'stroke-width': 2, 'stroke-linejoin': 'round'}));
    if (pts.some(function (p) { return p.length > 3; })) svg.appendChild(s('path', {d: path(function (p) { return y(p[3]); }, function (p) { return p.length > 3; }), fill: 'none', stroke: 'var(--chart-2)', 'stroke-width': 1.5, 'stroke-linejoin': 'round'}));
    box.appendChild(svg);
    var px = function (v) { return v >= 1000 ? Math.round(v).toLocaleString('en-US') : v.toFixed(2); };
    if (window.STEScrub) STEScrub(svg, W, H, pts.length, function (k) {
      var p = pts[k], d = new Date(p[0] + 'T12:00:00Z').toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC'});
      return {x: x(p[0]), dots: [[y(p[2]), 'var(--chart-1)'], [p.length > 3 ? y(p[3]) : null, 'var(--chart-2)'], [yp(p[1]), 'var(--chart-8)']],
        text: d + ': bottom ' + P(p[2]) + (p.length > 3 ? ' · top ' + P(p[3]) : '') + ' · price ' + px(p[1])};
    });
  }

  fetch('data/oddshist.json').then(function (r) { return r.json(); }).then(function (j) {
    var box = document.getElementById('charts');
    ['btc', 'gold', 'spx', 'robotics', 'nuclear', 'quantum', 'biotech'].forEach(function (k) {
      var r = j.rows.filter(function (x) { return x.key === k; })[0]; if (!r) return;
      if (typeof r.pts === 'string') r.pts = JSON.parse(r.pts);
      var last = r.pts[r.pts.length - 1], mx = r.pts.reduce(function (a, p) { return p[2] > a[2] ? p : a; }, r.pts[0]);
      var c = el('div', 'card chart'); var h = el('div', 'ac-h'); h.appendChild(el('b', null, NAMES[k]));
      h.appendChild(el('span', 'cap', 'peak ' + P(mx[2]) + ' ' + String(mx[0]).slice(0, 4) + ' · normal ' + P(r.base)));
      c.appendChild(h); chart(c, r); box.appendChild(c);
    });
  });

  var EV = [], mode = 'live';
  var GO = {'Edge': 0, 'Edge (history-adjusted)': 0, 'Weak': 1, 'Watch': 2, 'Insufficient': 3, 'No edge': 4};
  var AO = {'S&P 500': 0, 'Gold': 1, 'BTC': 2, 'Robotics': 3, 'Nuclear': 4, 'Quantum': 5, 'Biotech': 6};
  function drawEv() {
    var tb = document.getElementById('ev'); tb.innerHTML = '';
    EV.filter(function (r) { return mode === 'all' || (/scored|count|confirm|pacing/.test(String(r.use || '')) && !/^r6_/.test(r.signal_id)); })
      .sort(function (a, b) { return ((GO[a.grade] ?? 5) - (GO[b.grade] ?? 5)) || ((AO[a.asset] ?? 9) - (AO[b.asset] ?? 9)); })
      .forEach(function (r) {
        var tr = el('tr'); var g = String(r.grade || '');
        tr.appendChild(el('td', null, r.asset === 'BTC' ? 'Bitcoin' : r.asset));
        var n = el('td', null, r.signal); n.title = [r.rule, r.note].filter(Boolean).join(' — '); tr.appendChild(n);
        tr.appendChild(el('td', 'cap', r.side));
        tr.appendChild(el('td', g.indexOf('Edge') === 0 ? 'g-edge' : g === 'Weak' ? 'g-weak' : 'g-other', g));
        tr.appendChild(el('td', 'cap', r.n == null ? '—' : String(r.n)));
        tr.appendChild(el('td', 'cap', r.hit == null ? '—' : P(r.hit) + ' vs ' + P(r.base)));
        tr.appendChild(el('td', 'cap', r.p == null ? '—' : r.p < 0.001 ? '<0.001' : Number(r.p).toFixed(3)));
        tr.appendChild(el('td', 'cap', r.use || '—'));
        tb.appendChild(tr);
      });
    steFigs(tb);
  }
  fetch('data/evidence.json').then(function (r) { return r.json(); }).then(function (j) { EV = j.rows; drawEv(); });
  Array.prototype.forEach.call(document.querySelectorAll('#pick button'), function (b) {
    b.addEventListener('click', function () { mode = b.getAttribute('data-g'); Array.prototype.forEach.call(document.querySelectorAll('#pick button'), function (x) { x.classList.toggle('on', x === b); }); drawEv(); });
  });

  fetch('data/datastatus.json', {cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (j) {
    document.getElementById('fresh').textContent = 'Updated ' + new Date(j.generated_at).toLocaleString('en-US', {month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZone: 'UTC'}) + ' UTC';
    var n = j.notes || {}; var parts = [];
    if (n.carried && n.carried.length) parts.push('Carried forward: ' + n.carried.join(', '));
    if (n.failed && n.failed.length) parts.push('Failed checks: ' + n.failed.join(', '));
    if (n.filled && n.filled.length) parts.push('Filled months: ' + n.filled.join(', '));
    document.getElementById('notes').textContent = parts.length ? parts.join(' · ') : 'All inputs fresh.';
    var tb = document.getElementById('ds');
    j.rows.forEach(function (r) { var tr = el('tr'); tr.appendChild(el('td', null, r.input)); tr.appendChild(el('td', 'cap', r.source)); tr.appendChild(el('td', null, r.as_of)); tr.appendChild(el('td', null, r.age_days == null ? '—' : String(r.age_days))); var st = el('td', null, r.status); st.style.color = r.status === 'ok' ? 'var(--ok)' : 'var(--bad)'; tr.appendChild(st); tb.appendChild(tr); });
    var ts = document.getElementById('steps');
    (j.steps || []).forEach(function (s) { var tr = el('tr'); tr.appendChild(el('td', null, s.step)); var r = el('td', null, s.ok ? 'ok' : (s.error || 'failed')); r.style.color = s.ok ? 'var(--ok)' : 'var(--bad)'; tr.appendChild(r); ts.appendChild(tr); });
    steFigs();
  });
})();
