(function () {
  var $ = function (id) { return document.getElementById(id); };
  var el = function (tag, cls, txt) { var e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
  var SVG = 'http://www.w3.org/2000/svg';
  var s = function (tag, attrs) { var e = document.createElementNS(SVG, tag); for (var k in attrs) e.setAttribute(k, attrs[k]); return e; };
  var day = function (d) { return d ? new Date(d.slice(0, 10) + 'T12:00:00Z').toLocaleDateString('en-GB', {day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC'}) : ''; };
  var period = function (d, f) {
    if (!d) return '';
    var t = new Date(d.slice(0, 10) + 'T12:00:00Z');
    if (f === 'm') return t.toLocaleDateString('en-GB', {month: 'short', year: 'numeric', timeZone: 'UTC'});
    if (f === 'q') return 'Q' + (Math.floor(t.getUTCMonth() / 3) + 1) + ' ' + t.getUTCFullYear();
    return day(d);
  };
  var num = function (v, n) { return Number(v).toLocaleString('en-US', {minimumFractionDigits: n, maximumFractionDigits: n}); };
  function fmt(v, unit, dec) {
    if (v == null) return 'n/a';
    var n = dec == null ? 1 : dec;
    if (v < 0 && unit && unit.charAt(0) === '$') return '−' + fmt(-v, unit, dec);
    if (v < 0) return '−' + fmt(-v, unit, dec);
    switch (unit) {
      case '%': return num(v, n) + '%';
      case '$bn': return '$' + num(v, n) + 'bn';
      case '$tn': return '$' + num(v, n) + 'tn';
      case '$': return '$' + num(v, n);
      case 'k': return num(v, n) + 'k';
      case 'x': return num(v, n) + 'x';
      case 'oz': return num(v, n) + ' oz';
      case 't': return num(v, n) + ' t';
      default: return num(v, n);
    }
  }
  var ABS = {payrolls: 1, fed_bs: 1, discount: 1, homes_gold: 1};
  function chg(i, ref) {
    if (i.value == null || ref == null) return null;
    if (ABS[i.id] || ref <= 0 || i.value <= 0) {
      var a = i.value - ref; if (Math.abs(a) < Math.pow(10, -(i.dec || 0)) / 2) return 'unchanged';
      return (a >= 0 ? '+' : '−') + fmt(Math.abs(a), i.unit === '%' ? 'pts' : i.unit, i.dec) + (i.unit === '%' ? ' pts' : '');
    }
    if (i.unit === '%' || i.unit === 'pts' || i.unit === 'index' && Math.abs(ref) < 20) { var d = i.value - ref; if (Math.abs(d) < 0.005) return 'unchanged'; return (d >= 0 ? '+' : '−') + num(Math.abs(d), Math.min(2, Math.max(1, i.dec))) + ' pts'; }
    if (!ref) return null;
    var p = 100 * (i.value / ref - 1); if (Math.abs(p) < 0.05) return 'unchanged'; return (p >= 0 ? '+' : '−') + num(Math.abs(p), 1) + '%';
  }

  function spark(rows, opts) {
    opts = opts || {};
    var W = 300, H = 46, svg = s('svg', {viewBox: '0 0 ' + W + ' ' + H, class: 'spark', preserveAspectRatio: 'none', 'aria-hidden': 'true'});
    if (!rows || rows.length < 2) return svg;
    var v = rows.map(function (r) { return r[1]; }).filter(function (x) { return x != null; });
    var lo = Math.min.apply(null, v), hi = Math.max.apply(null, v);
    if (opts.zero && lo > 0) lo = Math.min(lo, 0);
    if (hi === lo) { hi += 1; lo -= 1; }
    var t0 = Date.parse(rows[0][0]), t1 = Date.parse(rows[rows.length - 1][0]);
    var x = function (d) { return 2 + (Date.parse(d) - t0) / ((t1 - t0) || 1) * (W - 8); };
    var y = function (val) { return 3 + (hi - val) / (hi - lo) * (H - 6); };
    if (lo < 0 && hi > 0) svg.appendChild(s('line', {x1: 0, x2: W, y1: y(0), y2: y(0), stroke: 'var(--line)', 'stroke-width': 1, 'vector-effect': 'non-scaling-stroke'}));
    if (opts.ref != null && opts.ref > lo && opts.ref < hi) svg.appendChild(s('line', {x1: 0, x2: W, y1: y(opts.ref), y2: y(opts.ref), stroke: 'var(--muted)', 'stroke-dasharray': '3 3', 'stroke-width': 1, 'vector-effect': 'non-scaling-stroke'}));
    var d = ''; rows.forEach(function (r) { if (r[1] == null) return; d += (d ? 'L' : 'M') + x(r[0]).toFixed(1) + ',' + y(r[1]).toFixed(1); });
    svg.appendChild(s('path', {d: d, fill: 'none', stroke: 'var(--c0)', 'stroke-width': 1.6, 'vector-effect': 'non-scaling-stroke'}));
    var L = rows[rows.length - 1];
    svg.appendChild(s('circle', {cx: x(L[0]), cy: y(L[1]), r: 2.6, fill: 'var(--c0)'}));
    return svg;
  }

  var REF = {core_pce: 2, core_pce_3m: 2, pce: 2, cpi: 2, core_cpi: 2, median_cpi: 2, trim_pce: 2, be5: 2, fwd5y5: 2, sticky: 2, openings: 1, sahm: 0.5, stlfsi: 1, nfci: 0, interest_defense: 1};
  var STATUS = {ok: '', stale: 'older than usual', carried: 'source failed, last value carried', failed: 'no data yet'};

  function indCard(i) {
    var c = el('div', 'card ind'); c.dataset.pri = i.pri; c.id = 'i-' + i.id;
    var top = el('div', 'top'); top.appendChild(el('span', 'nm', i.name)); top.appendChild(el('span', 'pri ' + i.pri, i.pri)); c.appendChild(top);
    var vr = el('div', 'vrow'); vr.appendChild(el('span', 'val', fmt(i.value, i.unit, i.dec)));
    var parts = [];
    var a = chg(i, i.prev); if (a) parts.push(a + ' on prior');
    var b = chg(i, i.year_ago); if (b) parts.push(b + ' on a year ago');
    vr.appendChild(el('span', 'chg', parts.join(' · '))); c.appendChild(vr);
    if (i.spark && i.spark.length > 1) c.appendChild(spark(i.spark, {ref: REF[i.id]}));
    c.appendChild(el('div', 'what', i.what));
    c.appendChild(el('div', 'th', 'Foundations: ' + i.thesis));
    var m = el('div', 'meta');
    m.appendChild(document.createTextNode((i.date ? period(i.date, i.freq) + ' · ' : '')));
    var a2 = el('a', null, i.src); a2.href = i.url; a2.target = '_blank'; a2.rel = 'noopener'; m.appendChild(a2);
    if (i.filled && i.filled.length) { m.appendChild(document.createTextNode(' · ')); var f = el('span', null, 'base month ' + i.filled.map(function (x) { return period(x + '-01', 'm'); }).join(', ') + ' filled'); f.title = 'No data was published for that month (US government shutdown). It is filled with the geometric mean of the months either side, the same rule the odds pipeline uses.'; m.appendChild(f); }
    if (i.status && i.status !== 'ok') { m.appendChild(document.createTextNode(' · ')); m.appendChild(el('span', 'st-' + i.status, STATUS[i.status])); }
    c.appendChild(m);
    return c;
  }

  // ---------- custom visuals
  function regimeChart(R, bands) {
    var box = el('div', 'card wide chartbox');
    box.appendChild(el('div', 'lab', 'Inflation since 1914, by regime'));
    var W = 1000, H = 260, m = {t: 10, r: 10, b: 22, l: 34};
    var pts = R.cpi.filter(function (p) { return p[0] >= '1914-01'; });
    var t = function (ym) { return Date.UTC(+ym.slice(0, 4), +ym.slice(5, 7) - 1, 1); };
    var t0 = t(pts[0][0]), t1 = t(pts[pts.length - 1][0]);
    var x = function (ym) { return m.l + (t(ym) - t0) / (t1 - t0) * (W - m.l - m.r); };
    var lo = -12, hi = 20;
    var y = function (v) { return m.t + (hi - Math.max(lo, Math.min(hi, v))) / (hi - lo) * (H - m.t - m.b); };
    var svg = s('svg', {viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': 'US CPI inflation, yearly change, since 1914, with regime bands'});
    var col = {'Below target': 'var(--c0)', 'Near target': 'var(--ok)', 'Elevated': 'var(--near)', 'High': 'var(--bad)'};
    bands.forEach(function (b) {
      var a = b[0] == null ? lo : b[0], z = b[1] == null ? hi : b[1];
      svg.appendChild(s('rect', {x: m.l, width: W - m.l - m.r, y: y(z), height: y(a) - y(z), fill: col[b[2]], opacity: 0.07}));
    });
    [-10, -5, 0, 5, 10, 15, 20].forEach(function (v) {
      svg.appendChild(s('line', {x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), stroke: v === 0 ? 'var(--muted)' : 'var(--grid)', 'stroke-width': v === 0 ? 0.8 : 0.6}));
      var tx = s('text', {x: m.l - 5, y: y(v) + 4, 'text-anchor': 'end'}); tx.textContent = v + '%'; svg.appendChild(tx);
    });
    for (var yr = 1920; yr <= +pts[pts.length - 1][0].slice(0, 4); yr += 10) { var tx = s('text', {x: x(yr + '-01'), y: H - 5, 'text-anchor': 'middle'}); tx.textContent = yr; svg.appendChild(tx); }
    var line = function (arr, stroke, w) { var d = ''; arr.forEach(function (p) { d += (d ? 'L' : 'M') + x(p[0]).toFixed(1) + ',' + y(p[1]).toFixed(1); }); svg.appendChild(s('path', {d: d, fill: 'none', stroke: stroke, 'stroke-width': w})); };
    line(pts, 'var(--fg)', 1.2);
    line(R.core_pce, 'var(--c1)', 1.4);
    var L = pts[pts.length - 1]; svg.appendChild(s('circle', {cx: x(L[0]), cy: y(L[1]), r: 3.5, fill: 'var(--fg)'}));
    box.appendChild(svg);
    var lg = el('div', 'legend'); lg.innerHTML = '<span><i style="background:var(--fg)"></i>CPI, 12-month change (BLS, CPIAUCNS)</span><span><i style="background:var(--c1)"></i>Core PCE, the Fed\'s target measure</span><span><i style="background:var(--c0);opacity:.35"></i>Below 2%</span><span><i style="background:var(--ok);opacity:.35"></i>2 to 3%</span><span><i style="background:var(--near);opacity:.45"></i>3 to 5%</span><span><i style="background:var(--bad);opacity:.35"></i>Over 5%</span><span>Axis clipped at −12% and 20%.</span>';
    box.appendChild(lg);
    if (R.m2_falls && R.m2_falls.length) box.appendChild(el('div', 'note', 'Times the money supply (M2) shrank over a year since 1960: ' + R.m2_falls.map(function (f) { return period(f.start, 'm') + ' to ' + period(f.end, 'm') + ' (low ' + num(f.min, 1) + '%)'; }).join('; ') + '.'));
    return box;
  }

  function dotPlot(F) {
    var S = F.sep, P = F.sep_prev, box = el('div', 'card wide chartbox');
    box.appendChild(el('div', 'lab', 'Dot plot: where each Fed official expects the policy rate at year end'));
    var years = S.years, W = 1000, H = 300, m = {t: 14, r: 14, b: 26, l: 40};
    var all = []; years.forEach(function (yv) { (S.dots[yv] || []).forEach(function (d) { all.push(d[0]); }); });
    if (F.mid != null) all.push(F.mid);
    var lo = Math.floor(Math.min.apply(null, all) * 2) / 2 - 0.25, hi = Math.ceil(Math.max.apply(null, all) * 2) / 2 + 0.25;
    var cw = (W - m.l - m.r) / years.length;
    var y = function (v) { return m.t + (hi - v) / (hi - lo) * (H - m.t - m.b); };
    var svg = s('svg', {viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': 'FOMC dot plot'});
    for (var g = Math.ceil(lo * 2) / 2; g <= hi; g += 0.5) {
      svg.appendChild(s('line', {x1: m.l, x2: W - m.r, y1: y(g), y2: y(g), stroke: 'var(--grid)'}));
      var tx = s('text', {x: m.l - 6, y: y(g) + 4, 'text-anchor': 'end'}); tx.textContent = g.toFixed(1) + '%'; svg.appendChild(tx);
    }
    if (F.mid != null) {
      svg.appendChild(s('line', {x1: m.l, x2: W - m.r, y1: y(F.mid), y2: y(F.mid), stroke: 'var(--muted)', 'stroke-dasharray': '5 4'}));
      var tt = s('text', {x: m.l + 4, y: y(F.mid) - 5}); tt.textContent = 'Today: ' + F.target[0].toFixed(2) + ' to ' + F.target[1].toFixed(2) + '%'; svg.appendChild(tt);
    }
    var med = (S.medians['Federal funds rate'] || {}).now || [], pmed = (S.medians['Federal funds rate'] || {}).prev || [];
    years.forEach(function (yv, k) {
      var cx = m.l + cw * (k + 0.5);
      var tx = s('text', {x: cx, y: H - 6, 'text-anchor': 'middle'}); tx.textContent = yv; svg.appendChild(tx);
      (S.dots[yv] || []).forEach(function (d) {
        for (var j = 0; j < d[1]; j++) svg.appendChild(s('circle', {cx: cx + (j - (d[1] - 1) / 2) * 11, cy: y(d[0]), r: 4.2, fill: 'var(--c0)'}));
      });
      if (med[k] != null) { var yy = y(+med[k]); svg.appendChild(s('line', {x1: cx - cw * 0.42, x2: cx + cw * 0.42, y1: yy, y2: yy, stroke: 'var(--fg)', 'stroke-width': 1.6})); }
      if (pmed[k] != null) { var yp = y(+pmed[k]); svg.appendChild(s('line', {x1: cx - cw * 0.42, x2: cx + cw * 0.42, y1: yp, y2: yp, stroke: 'var(--c1)', 'stroke-width': 1.4, 'stroke-dasharray': '4 3'})); }
    });
    box.appendChild(svg);
    var lg = el('div', 'legend');
    lg.innerHTML = '<span><i style="background:var(--c0);height:8px;width:8px;border-radius:50%"></i>One official</span><span><i style="background:var(--fg)"></i>Median, ' + day(S.date) + '</span>' + (P ? '<span><i style="background:var(--c1)"></i>Median, ' + day(P.date) + '</span>' : '') + '<span><a href="' + S.url + '" target="_blank" rel="noopener">Fed projection tables</a></span>';
    box.appendChild(lg);
    // medians table
    var tw = el('div', 'tw'); var t = el('table'); var th = '<thead><tr><th>Median projection</th>' + years.map(function (y) { return '<th>' + y + '</th>'; }).join('') + '</tr></thead><tbody>';
    ['Federal funds rate', 'Core PCE inflation', 'PCE inflation', 'Unemployment rate', 'Change in real GDP'].forEach(function (k) {
      var r = S.medians[k]; if (!r) return;
      th += '<tr><td>' + k + '</td>' + years.map(function (y, j) {
        var a = r.now[j], b = r.prev ? r.prev[j] : null;
        var arrow = a != null && b != null && +a !== +b ? ' <span class="' + (+a > +b ? 'up' : 'dn') + '">(' + b + ')</span>' : '';
        return '<td>' + (a == null ? '' : a + '%') + arrow + '</td>';
      }).join('') + '</tr>';
    });
    t.innerHTML = th + '</tbody>'; tw.appendChild(t); box.appendChild(tw);
    box.appendChild(el('div', 'note', 'In brackets: the previous round' + (P ? ' (' + day(P.date) + ')' : '') + ', where it differs. Projections are made 4 times a year.'));
    return box;
  }

  function curveCard(F) {
    var c = el('div', 'card');
    c.appendChild(el('div', 'lab', 'Market path from Treasury yields'));
    var Y = F.yields || {}, keys = Object.keys(Y);
    var t = el('table'), h = '<thead><tr><th>Maturity</th><th>Yield</th><th>vs today\'s rate</th></tr></thead><tbody>';
    keys.forEach(function (k) { var d = Y[k].value - F.mid; h += '<tr><td>' + k + '</td><td>' + Y[k].value.toFixed(2) + '%</td><td class="' + (d > 0.05 ? 'up' : d < -0.05 ? 'dn' : '') + '">' + (d >= 0 ? '+' : '−') + Math.abs(d).toFixed(2) + '</td></tr>'; });
    t.innerHTML = h + '</tbody>'; c.appendChild(t);
    c.appendChild(el('div', 'note', 'Yields above the midpoint of the Fed\'s range (' + (F.mid != null ? F.mid.toFixed(3) + '%' : 'n/a') + ') mean markets price higher rates over that horizon; below, cuts. Bills also carry a small term premium. CME FedWatch blocks automated access, so meeting-by-meeting odds are not shown.'));
    return c;
  }

  function fedCard(F, CAL) {
    var c = el('div', 'card');
    c.appendChild(el('div', 'lab', 'Fed policy and calendar'));
    var ul = el('ul', 'list');
    var add = function (h) { var li = el('li'); li.innerHTML = h; ul.appendChild(li); };
    add('<b>Target range:</b> ' + F.target[0].toFixed(2) + ' to ' + F.target[1].toFixed(2) + '%');
    if (F.last_move) add('<b>Last move:</b> ' + (F.last_move.chg < 0 ? 'cut' : 'hike') + ' of ' + Math.round(Math.abs(F.last_move.chg) * 100) + ' bp on ' + day(F.last_move.date) + ' · past 12 months: ' + F.cuts_12m + ' cuts, ' + F.hikes_12m + ' hikes');
    (CAL && CAL.meetings || F.next_meetings || []).slice(0, 3).forEach(function (m, k) {
      var dd = Math.round((Date.parse(m.date + 'T19:00:00Z') - Date.now()) / 864e5);
      add((k === 0 ? '<b>Next meeting:</b> ' : '<b>Then:</b> ') + day(m.date) + (m.sep ? ' · with new projections (dot plot)' : '') + (k === 0 ? ' · in ' + dd + ' days' : ''));
    });
    (CAL && CAL.releases || []).forEach(function (r) { add('<b>' + r.name + ':</b> ' + (r.next ? 'next ' + day(r.next) : 'next date not posted yet') + (r.last ? ' · last ' + day(r.last) : '')); });
    c.appendChild(ul);
    c.appendChild(el('div', 'note', 'US releases come out at 8:30 New York time (17:30 Dubai in winter); this page refreshes at 18:37 Dubai.'));
    return c;
  }

  function statementCard(St) {
    var c = el('div', 'card wide');
    c.appendChild(el('div', 'lab', 'Latest FOMC statement, ' + day(St.date) + ', with changes since ' + day(St.prev_date)));
    if (St.vote) c.appendChild(el('div', 'cap', St.vote.replace(/:$/, '.')));
    var d = el('div', 'diff'); var p = el('p');
    St.diff.forEach(function (x) {
      var parts = x[1].split('¶');
      parts.forEach(function (txt, k) {
        if (k > 0) { d.appendChild(p); p = el('p'); }
        txt = txt.trim(); if (!txt) return;
        var node = x[0] === '+' ? el('ins', null, txt) : x[0] === '-' ? el('del', null, txt) : document.createTextNode(txt);
        if (p.childNodes.length) p.appendChild(document.createTextNode(' '));
        p.appendChild(node);
      });
    });
    d.appendChild(p); c.appendChild(d);
    var a = el('a', 'meta', 'Read it on federalreserve.gov'); a.href = St.url; a.target = '_blank'; a.rel = 'noopener'; c.appendChild(a);
    c.appendChild(el('div', 'note', 'Green: words added. Struck through: words removed. Compared word for word with the previous statement; no tone scoring.'));
    return c;
  }

  function feedCard(Fd) {
    var c = el('div', 'card wide');
    c.appendChild(el('div', 'lab', 'Recent Fed speeches and releases'));
    var ul = el('ul', 'list cols');
    (Fd.releases || []).slice(0, 3).concat(Fd.speeches || []).slice(0, 10).forEach(function (x) {
      var li = el('li'); var a = el('a', null, x.title); a.href = x.url; a.target = '_blank'; a.rel = 'noopener';
      li.appendChild(a); li.appendChild(el('div', 'meta', day(x.date) + (x.desc && x.desc !== x.title ? ' · ' + x.desc : ''))); ul.appendChild(li);
    });
    c.appendChild(ul); return c;
  }

  function nowcastCard(N) {
    var c = el('div', 'card');
    c.appendChild(el('div', 'lab', 'Inflation nowcast (Cleveland Fed)'));
    var ul = el('ul', 'list');
    [['year', 'Year-over-year'], ['month', 'Month-over-month']].forEach(function (k) {
      var x = N[k[0]]; if (!x) return;
      var v = Object.keys(x.values).map(function (n) { return n.replace(' Inflation', '') + ' ' + num(x.values[n], 2) + '%'; }).join(' · ');
      var li = el('li'); li.innerHTML = '<b>' + k[1] + ', ' + (x.period || '') + ':</b> ' + v; ul.appendChild(li);
    });
    c.appendChild(ul);
    c.appendChild(el('div', 'note', 'Estimates of the next CPI and PCE prints before release, updated daily' + (N.year && N.year.updated ? ' (last ' + day(N.year.updated) + ')' : '') + '. '));
    var a = el('a', 'meta', 'Cleveland Fed inflation nowcasting'); a.href = 'https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting'; a.target = '_blank'; a.rel = 'noopener'; c.appendChild(a);
    return c;
  }

  function tableCard(title, head, rows, note, wide) {
    var c = el('div', 'card' + (wide ? ' wide' : ''));
    c.appendChild(el('div', 'lab', title));
    var tw = el('div', 'tw'), t = el('table');
    t.innerHTML = '<thead><tr>' + head.map(function (h) { return '<th>' + h + '</th>'; }).join('') + '</tr></thead><tbody>' + rows.map(function (r) { return '<tr>' + r.map(function (x) { return '<td>' + x + '</td>'; }).join('') + '</tr>'; }).join('') + '</tbody>';
    tw.appendChild(t); c.appendChild(tw);
    if (note) c.appendChild(el('div', 'note', note));
    return c;
  }
  var pc = function (v) { return v == null ? '' : '<span class="' + (v > 0 ? 'up' : v < 0 ? 'dn' : '') + '">' + (v >= 0 ? '+' : '−') + num(Math.abs(v), 1) + '%</span>'; };

  function ladderCard(L, look) {
    var c = el('div', 'card wide');
    c.appendChild(el('div', 'lab', 'Dip rule: how much of the buffer our rule says to invest'));
    (L.rows || []).forEach(function (r) {
      var row = el('div', 'lrow');
      row.appendChild(el('div', 'nm', r.name + ': ' + num(Math.abs(r.dd), 1) + '% below its high of ' + num(r.high, r.high > 1000 ? 0 : 2) + ' (' + day(r.high_date) + ') · deploy ' + r.deploy + '% of the buffer'));
      var lad = el('div', 'ladder'); lad.appendChild(el('div', 'track'));
      var max = 50, f = el('div', 'fill'); f.style.width = Math.min(100, 100 * Math.abs(r.dd) / max) + '%'; lad.appendChild(f);
      L.ladder.forEach(function (x) { var mk = el('div', 'mk'); mk.style.left = (100 * x[0] / max) + '%'; mk.innerHTML = '<b>−' + x[0] + '%</b><span>' + x[1] + '%</span>'; lad.appendChild(mk); });
      row.appendChild(lad);
      if (r.next) row.appendChild(el('div', 'note', 'Next step: at ' + num(r.next.level, r.next.level > 1000 ? 0 : 2) + ' (down ' + r.next.fall + '%), the rule says ' + r.next.deploy + '% of the buffer.'));
      c.appendChild(row);
    });
    var so = look && look.pieces && look.pieces.selloff;
    var p = look && look.pieces;
    var txt = so && so.active ? 'Sell-off type: ' + so.label + '. ' : 'No sell-off of 10% or more is under way. ';
    if (p) txt += p.rescue_room === 'yes' ? 'If one started now, inflation is low enough that the Fed would have room to rescue it, so our rules say deploy at full speed.' : 'If one started now, inflation is high enough that the Fed could hold back, so our rules say deploy more gradually.';
    c.appendChild(el('div', 'read', txt));
    c.appendChild(el('div', 'note', 'Bar scale: 0 to 50% below the high. Marks: 25, 50, 75 and 100% of the buffer at falls of 10, 20, 30 and 40% (STE Foundations, part 4). The buffer floor of 5% and the 6-month sweep are not modelled here.'));
    return c;
  }

  function kpi(lab, v, sub, color, sm) {
    var c = el('div', 'card kpi'); c.appendChild(el('div', 'cap', lab));
    var x = el('div', 'v' + (sm ? ' sm' : ''), v); if (color) x.style.color = color; c.appendChild(x);
    c.appendChild(el('div', 'cap', sub || '')); return c;
  }

  fetch('data/macro.json', {cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (M) {
    var by = {}; M.indicators.forEach(function (i) { by[i.id] = i; });
    var L = M.look || {pieces: {}, insights: []}, P = L.pieces || {};
    $('headline').textContent = L.headline || '';
    var t = new Date(M.generated_at), fails = M.indicators.filter(function (i) { return i.status === 'carried' || i.status === 'failed'; }).length;
    $('fresh').textContent = 'Updated ' + t.toLocaleString('en-GB', {day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZoneName: 'short'}) + ' · ' + M.indicators.length + ' indicators, dated on each card' + (fails ? ' · ' + fails + ' carried forward or missing' : '');

    var K = $('kpis');
    var stCol = P.state === 'Normal times' ? 'var(--ok)' : 'var(--bad)';
    K.appendChild(kpi('Regime', P.state || 'n/a', P.growth ? 'Growth ' + P.growth + (P.stress ? ' · stress on' : ' · no financial stress') : '', stCol, true));
    var cp = by.core_pce || {};
    K.appendChild(kpi('Core PCE inflation', fmt(cp.value, '%', 1), (P.inflation || '') + (P.inflation_dir ? ', ' + P.inflation_dir : '') + ' · target 2%', cp.value > 3 ? 'var(--bad)' : cp.value > 2.5 ? 'var(--near)' : 'var(--ok)'));
    if (M.fed) K.appendChild(kpi('Fed funds target', M.fed.target[0].toFixed(2) + ' to ' + M.fed.target[1].toFixed(2) + '%', 'Fed ' + P.fed_move + (P.policy ? ' · policy ' + P.policy : ''), null, true));
    var sp = M.ladder && M.ladder.rows && M.ladder.rows.filter(function (r) { return r.key === 'spx'; })[0];
    if (sp) K.appendChild(kpi('Dip rule (S&P 500)', sp.deploy + '% of buffer', num(Math.abs(sp.dd), 1) + '% below the high' + (P.selloff && P.selloff.active ? ' · ' + P.selloff.label.toLowerCase() : ''), sp.deploy ? 'var(--c0)' : null));
    var rt = by.real_tbill || {};
    K.appendChild(kpi('Cash after inflation', fmt(rt.value, '%', 2), '3-month T-bill minus CPI', rt.value < 0 ? 'var(--bad)' : 'var(--ok)'));

    var ul = $('insights'); (L.insights || []).forEach(function (x) { ul.appendChild(el('li', null, x)); });

    var G = $('groups'), toc = $('toc');
    Object.keys(M.groups).forEach(function (g) {
      var a = el('a', null, M.groups[g]); a.href = '#g-' + g; toc.appendChild(a);
      var h = el('h2', null, M.groups[g]); h.id = 'g-' + g; G.appendChild(h);
      var grid = el('div', 'grid'); G.appendChild(grid);
      if (g === 'inflation' && M.regime) grid.appendChild(regimeChart(M.regime, M.rules.inflation_bands));
      if (g === 'inflation' && M.nowcast) grid.appendChild(nowcastCard(M.nowcast));
      if (g === 'fed' && M.fed && M.fed.sep) grid.appendChild(dotPlot(M.fed));
      if (g === 'fed' && M.fed) { grid.appendChild(fedCard(M.fed, M.calendar)); grid.appendChild(curveCard(M.fed)); }
      if (g === 'fed' && M.statement) grid.appendChild(statementCard(M.statement));
      if (g === 'fed' && M.feeds) grid.appendChild(feedCard(M.feeds));
      if (g === 'playbook' && M.ladder) grid.appendChild(ladderCard(M.ladder, L));
      M.indicators.filter(function (i) { return i.group === g; }).forEach(function (i) { grid.appendChild(indCard(i)); });
      if (g === 'scarce' && M.trend) grid.appendChild(tableCard('Trend scoreboard: above or below the 40-week average', ['Asset', 'Trend', 'vs average', 'Weeks'],
        M.trend.rows.map(function (r) { return [r.name, '<span class="' + (r.up ? 'up' : 'dn') + '">' + (r.up ? 'Up' : 'Down') + '</span>', pc(r.pct), r.weeks]; }),
        M.trend.up + ' of ' + M.trend.n + ' in an uptrend. Foundations: use trend-following and commodities for inflation shocks. Weekly closes; Twelve Data, FMP and FRED.', true));
      if (g === 'global' && M.world) grid.appendChild(tableCard('Central bank policy rates', ['Country', 'Rate', '12-month change', 'As of'],
        M.world.rows.map(function (r) { return [r.name, num(r.rate, 2) + '%', r.chg_12m == null ? '' : '<span class="' + (r.chg_12m > 0 ? 'up' : r.chg_12m < 0 ? 'dn' : '') + '">' + (r.chg_12m >= 0 ? '+' : '−') + num(Math.abs(r.chg_12m), 2) + '</span>', r.as_of]; }),
        M.world.cutting + ' cut over the year, ' + M.world.hiking + ' raised, ' + M.world.holding + ' held. Source: BIS central bank policy rates, end of month.', true));
      if (g === 'global' && M.fx) grid.appendChild(tableCard('Currencies, 12-month change', ['Currency', 'vs US dollar', 'vs gold'],
        M.fx.rows.map(function (r) { return [r.name, pc(r.vs_usd_1y), pc(r.vs_gold_1y)]; }),
        'Foundations: own across systems, and measure in more than one unit. Twelve Data.', true));
      if (g === 'playbook' && M.units) grid.appendChild(tableCard('Results in two units: dollars and gold', ['Asset', '1 yr $', '1 yr gold', '5 yr $', '5 yr gold', '10 yr $', '10 yr gold'],
        M.units.rows.map(function (r) { return [r.name, pc(r.usd_1), pc(r.gold_1), pc(r.usd_5), pc(r.gold_5), pc(r.usd_10), pc(r.gold_10)]; }),
        'Price returns, no dividends. Foundations: we report results in dollars and in gold against a global benchmark.', true));
    });

    var dl = $('rulelist');
    var R = M.rules, add = function (k, v) { dl.appendChild(el('dt', null, k)); dl.appendChild(el('dd', null, v)); };
    add('Regime', R.state); add('Inflation level', R.inflation_bands.map(function (b) { return b[2] + ': ' + (b[0] == null ? 'under ' + b[1] : b[1] == null ? b[0] + ' or more' : b[0] + ' to ' + b[1]) + '%'; }).join(' · ') + ' (core PCE, 12 months).');
    add('Inflation direction', R.inflation_direction); add('Policy stance', R.policy_stance); add('Growth', R.growth); add('Financial stress', R.stress);
    add('Sell-off type', R.selloff); add('Dip rule', R.ladder.map(function (x) { return x[1] + '% of the buffer at a ' + x[0] + '% fall'; }).join(' · ') + '.'); add('Taylor rule', R.taylor);

    var chips = $('pri');
    chips.addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      [].forEach.call(chips.querySelectorAll('button'), function (x) { x.classList.toggle('on', x === b); });
      var p = b.dataset.p;
      [].forEach.call(document.querySelectorAll('.ind'), function (c) { c.style.display = p.indexOf(c.dataset.pri) >= 0 ? '' : 'none'; });
    });
  }).catch(function (e) { $('headline').textContent = 'Data failed to load. Try again in a minute.'; $('headline').className = 'lede err'; console.error(e); });
})();
