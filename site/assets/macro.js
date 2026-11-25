(function () {
  var $ = function (id) { return document.getElementById(id); };
  var el = function (tag, cls, txt) { var e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
  var SVG = 'http://www.w3.org/2000/svg';
  var s = function (tag, attrs) { var e = document.createElementNS(SVG, tag); for (var k in attrs) e.setAttribute(k, attrs[k]); return e; };
  var day = function (d) { return d ? new Date(d.slice(0, 10) + 'T12:00:00Z').toLocaleDateString('en-GB', {day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC'}) : ''; };
  var period = function (d, f) {
    if (!d) return '';
    var t = new Date(d.slice(0, 10) + (d.length === 7 ? '-01' : '') + 'T12:00:00Z');
    if (f === 'm') return t.toLocaleDateString('en-GB', {month: 'short', year: 'numeric', timeZone: 'UTC'});
    if (f === 'q') return 'Q' + (Math.floor(t.getUTCMonth() / 3) + 1) + ' ' + t.getUTCFullYear();
    return day(d);
  };
  var num = function (v, n) { return Number(v).toLocaleString('en-US', {minimumFractionDigits: n, maximumFractionDigits: n}); };
  function fmt(v, unit, dec) {
    if (v == null) return 'n/a';
    var n = dec == null ? 1 : dec;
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
    var p = 100 * (i.value / ref - 1); if (Math.abs(p) < 0.05) return 'unchanged'; return (p >= 0 ? '+' : '−') + num(Math.abs(p), 1) + '%';
  }

  // ---------- glossary: dotted terms with a definition on hover (computer) or tap (phone)
  var GL = [
    ['Core PCE', /\b[Cc]ore PCE\b/, 'PCE prices without food and energy, whose prices swing the most. The Fed watches it for the underlying trend; its 2% target is set on overall PCE.'],
    ['Core CPI', /\b[Cc]ore CPI\b/, 'CPI without food and energy, whose prices swing the most.'],
    ['Median CPI', /\bMedian CPI\b/, 'Cleveland Fed: the middle price change across the CPI\'s components each month, so the extremes on both sides are ignored.'],
    ['Trimmed', /\bTrimmed-mean PCE\b/, 'Dallas Fed: PCE inflation after dropping the components with the most extreme price changes that month.'],
    ['Sticky', /\bSticky-price CPI\b/, 'Atlanta Fed: the part of the CPI whose prices change slowly, such as rent and insurance. Hard to reverse once it rises.'],
    ['PCE', /\bPCE\b/, 'Personal consumption expenditures price index, from the Commerce Department. It covers more spending than the CPI and allows for people switching products. The Fed\'s 2% target is set on it.'],
    ['CPI', /\bCPI\b/, 'Consumer Price Index: the price of a basket of goods and services bought by urban households, published monthly by the Bureau of Labor Statistics.'],
    ['Shelter', /\b[Ss]helter\b/, 'Rent and the rent owners would pay for their own homes: about a third of the CPI. It moves slowly and lags market rents by about a year.'],
    ['Supercore', /\bServices excluding shelter\b/, 'Service prices without housing. They track wages closely, so Fed officials watch them for lasting inflation.'],
    ['ECI', /\bEmployment cost index\b/, 'Quarterly government measure of pay and benefits that holds the mix of jobs fixed. The cleanest wage gauge.'],
    ['Breakeven', /\b[Bb]reakeven\b/, 'A normal Treasury yield minus the inflation-protected (TIPS) yield of the same maturity: roughly the inflation bond investors expect.'],
    ['5y5y', /\b5-year, 5-year forward\b/, 'The average inflation markets expect for the five years that start five years from now. A gauge of long-run trust in the Fed.'],
    ['TIPS', /\bTIPS\b/, 'Treasury Inflation-Protected Securities: US government bonds whose principal rises with the CPI.'],
    ['Nowcast', /\b[Nn]owcast\b/, 'An estimate of a figure before it is published, built from data already out.'],
    ['Fed funds', /\b[Ff]ed funds\b/, 'The overnight rate banks charge each other. The Fed sets a target range for it: its main policy tool.'],
    ['FOMC', /\bFOMC\b/, 'Federal Open Market Committee: the Fed body that sets US interest rates. It meets 8 times a year and 12 of its members vote.'],
    ['Dot plot', /\b[Dd]ot plot\b/, 'Each Fed official\'s projection of the fed funds rate at the end of each year, published 4 times a year with the Fed\'s economic projections.'],
    ['Taylor', /\bTaylor rule\b/, 'A formula (John Taylor, 1993) for where the policy rate would be, given inflation and slack in the economy. Our version is in the Method tab.'],
    ['Real', /\b[Rr]eal (?=policy rate|T-bill|10-year|money)/, 'After inflation: the rate or growth rate minus inflation over the same period.'],
    ['T-bill', /\bT-bill\b|\bTreasury bill\b/, 'A US government IOU that matures in a year or less. The usual stand-in for the return on cash.'],
    ['M2', /\bM2\b/, 'The money supply: cash, checking and savings deposits, small time deposits and retail money market funds.'],
    ['Net liquidity', /\b[Nn]et liquidity\b/, 'The Fed\'s balance sheet minus the Treasury\'s cash account at the Fed and the Fed\'s reverse repo facility: a rough gauge of the money the Fed has left in markets.'],
    ['Reserves', /\b[Bb]ank reserves\b/, 'Money banks keep in their accounts at the Fed.'],
    ['Sahm', /\bSahm rule\b/, 'Recession signal by Claudia Sahm: the 3-month average unemployment rate rises 0.5 points or more above its low of the past 12 months.'],
    ['GDPNow', /\bGDPNow\b/, 'The Atlanta Fed\'s running estimate of this quarter\'s real GDP growth, annualized, updated after each data release.'],
    ['High-yield', /\b[Hh]igh-yield\b/, 'Bonds of companies with low credit ratings ("junk"). Their spread is the extra yield they pay over Treasuries.'],
    ['EBP', /\b[Ee]xcess bond premium\b/, 'The part of corporate bond spreads that default risk does not explain: a gauge of lenders\' fear (Gilchrist and Zakrajšek, published by the Fed).'],
    ['VIX', /\bVIX\b/, 'Expected S&P 500 volatility over the next 30 days, taken from option prices. Above 30 usually means fear.'],
    ['Term premium', /\b[Tt]erm premium\b/, 'The extra yield investors want for holding a 10-year bond instead of rolling over short bills. A model estimate (Kim and Wright, Fed Board).'],
    ['Repression', /\b[Rr]epression\b/, 'Financial repression: keeping interest rates below inflation, so government debt shrinks in real terms at savers\' expense.'],
    ['ECY', /\b[Ee]xcess CAPE yield\b/, 'The earnings yield on CAPE (1 divided by CAPE) minus the real 10-year yield: how much more stocks earn than inflation-protected bonds.'],
    ['CAPE', /\bCAPE\b/, 'Shiller\'s cyclically adjusted P/E: the S&P 500 price over its average inflation-adjusted earnings of the past 10 years.'],
    ['bp', /\bbasis points?\b|\b\d+ bp\b/, 'A basis point is one hundredth of a percentage point: 25 bp is 0.25 points.'],
    ['Dip rule', /\b[Dd]ip rule\b/, 'STE\'s rule of thumb for adding to stocks in a fall: in four equal steps, at falls of 10, 20, 30 and 40% from the high (STE Foundations, part 4).'],
    ['40w', /\b40-week average\b/, 'The average of the last 40 weekly closes, a common trend line. Above it means an uptrend.'],
    ['Stablecoin', /\b[Ss]tablecoins?\b/, 'Crypto tokens pegged to the dollar, mostly backed by T-bills, which makes their issuers big buyers of short-term US debt.'],
    ['NFCI', /\bFinancial conditions\b/, 'Chicago Fed index of credit, risk and leverage. Zero is average; above zero is tighter than usual.'],
    ['STLFSI', /\bFinancial stress\b/, 'St. Louis Fed index built from 18 rates and spreads. Zero is normal; above 1 is clear stress.'],
    ['GPR', /\bGeopolitical risk\b/, 'Caldara and Iacoviello index that counts newspaper articles about wars, terrorism and tensions between countries.'],
    ['Refunding', /\b[Rr]efunding\b/, 'The Treasury\'s quarterly announcement of how much it will borrow over the next three months and in which maturities.'],
    ['TGA', /\bTGA\b/, 'Treasury General Account: the government\'s checking account at the Fed. Money parked there is out of the banking system.'],
    ['Bid-to-cover', /\b[Bb]id-to-cover\b/, 'Dollars bid at a Treasury auction for each dollar sold. Higher means stronger demand.'],
    ['Regime', /\b[Rr]egime\b/, 'The label our rules give to inflation, the Fed, growth and stress right now. The rules are in the Method tab.']
  ];
  function gloss(root) {
    var used = {}, nodes = [];
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {acceptNode: function (n) {
      for (var p = n.parentNode; p && p !== root.parentNode; p = p.parentNode) {
        if (p.nodeType === 1 && (/^(a|button|svg|text|script|th)$/i.test(p.nodeName) || p.classList.contains('g') || p.classList.contains('nog'))) return NodeFilter.FILTER_REJECT;
      }
      return NodeFilter.FILTER_ACCEPT;
    }});
    while (w.nextNode()) nodes.push(w.currentNode);
    nodes.forEach(function (n) {
      var q = [n];
      while (q.length) {
        var t = q.shift(), best = null;
        GL.forEach(function (g) { if (used[g[0]]) return; var m = g[1].exec(t.nodeValue); if (m && (!best || m.index < best.m.index)) best = {m: m, g: g}; });
        if (!best) continue;
        used[best.g[0]] = 1;
        var hit = t.splitText(best.m.index), rest = hit.splitText(best.m[0].length);
        var sp = el('span', 'g', hit.nodeValue); sp.tabIndex = 0; sp.dataset.tip = best.g[2];
        hit.parentNode.replaceChild(sp, hit); q.push(t, rest);
      }
    });
    return root;
  }
  function info(text) { var b = el('button', 'i', 'i'); b.type = 'button'; b.dataset.tip = text; b.setAttribute('aria-label', 'More about this'); return b; }
  function lab(title, tip) { var d = el('div', 'lab', title); if (tip) d.appendChild(info(tip)); return d; }

  // tooltip: hover with a mouse, tap or Enter elsewhere
  var tip = $('tip'), cur = null, pinned = false;
  function show(t) {
    cur = t; tip.textContent = t.dataset.tip; tip.hidden = false;
    tip.style.maxWidth = Math.min(320, innerWidth - 24) + 'px';
    var r = t.getBoundingClientRect(), tw = tip.offsetWidth, th = tip.offsetHeight;
    var left = Math.max(12, Math.min(innerWidth - tw - 12, r.left + r.width / 2 - tw / 2)), top = r.bottom + 8;
    if (top + th > innerHeight - 8 && r.top - th - 8 > 0) top = r.top - th - 8;
    tip.style.left = (left + scrollX) + 'px'; tip.style.top = (top + scrollY) + 'px';
  }
  function hide() { tip.hidden = true; cur = null; pinned = false; }
  document.addEventListener('pointerover', function (e) { if (e.pointerType !== 'mouse' || pinned) return; var t = e.target.closest('[data-tip]'); if (t) show(t); });
  document.addEventListener('pointerout', function (e) { if (e.pointerType !== 'mouse' || pinned) return; var t = e.target.closest('[data-tip]'); if (t && !t.contains(e.relatedTarget)) hide(); });
  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-tip]');
    if (t) { e.preventDefault(); e.stopPropagation(); if (cur === t && pinned) hide(); else { show(t); pinned = true; } return; }
    if (!e.target.closest('#tip')) hide();
  }, true);
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') hide();
    if ((e.key === 'Enter' || e.key === ' ') && e.target.classList && e.target.classList.contains('g')) { e.preventDefault(); show(e.target); pinned = true; }
  });
  document.addEventListener('focusin', function (e) { var t = e.target.closest && e.target.closest('[data-tip]'); if (t && !pinned) show(t); });
  document.addEventListener('focusout', function () { if (!pinned) hide(); });
  addEventListener('resize', hide);

  // ---------- inflation bands (the same rule as the regime label)
  var BANDS = [[null, 2, 'Below target'], [2, 3, 'Near target'], [3, 5, 'Elevated'], [5, null, 'High']];
  var BCOL = {'Below target': 'var(--c0)', 'Near target': 'var(--ok)', 'Elevated': 'var(--near)', 'High': 'var(--bad)'};
  var BTXT = {'Below target': 'Below 2%', 'Near target': '2 to 3%', 'Elevated': '3 to 5%', 'High': 'Over 5%'};
  function band(v) { for (var k = 0; k < BANDS.length; k++) { var b = BANDS[k]; if ((b[0] == null || v >= b[0]) && (b[1] == null || v < b[1])) return b[2]; } return null; }
  function bandLegend(extra) {
    var lg = el('div', 'legend');
    BANDS.forEach(function (b) { var sp = el('span'); var i = el('i', 'sw'); i.style.background = BCOL[b[2]]; sp.appendChild(i); sp.appendChild(document.createTextNode(BTXT[b[2]])); lg.appendChild(sp); });
    if (extra) extra.forEach(function (x) { lg.appendChild(x); });
    return lg;
  }
  // shade the background of a chart by the band each point falls in; returns nothing
  function shade(svg, pts, x, top, h, endX) {
    var runStart = null, runBand = null;
    for (var k = 0; k <= pts.length; k++) {
      var b = k < pts.length ? band(pts[k][1]) : null;
      if (b !== runBand) {
        if (runBand) { var x0 = x(pts[runStart][0]), x1 = k < pts.length ? x(pts[k][0]) : endX; svg.appendChild(s('rect', {x: x0.toFixed(1), y: top, width: Math.max(0.5, x1 - x0).toFixed(1), height: h, fill: BCOL[runBand], 'fill-opacity': 0.2})); }
        runStart = k; runBand = b;
      }
    }
  }

  function spark(rows, opts) {
    opts = opts || {};
    var W = 300, H = opts.h || 46, svg = s('svg', {viewBox: '0 0 ' + W + ' ' + H, class: 'spark', preserveAspectRatio: 'none', 'aria-hidden': 'true'});
    svg.style.height = H + 'px';
    if (!rows || rows.length < 2) return svg;
    var v = rows.map(function (r) { return r[1]; }).filter(function (x) { return x != null; });
    var lo = Math.min.apply(null, v), hi = Math.max.apply(null, v);
    if (hi === lo) { hi += 1; lo -= 1; }
    var t0 = Date.parse(rows[0][0]), t1 = Date.parse(rows[rows.length - 1][0]);
    var x = function (d) { return 2 + (Date.parse(d) - t0) / ((t1 - t0) || 1) * (W - 8); };
    var y = function (val) { return 3 + (hi - val) / (hi - lo) * (H - 6); };
    if (opts.bands) shade(svg, rows.filter(function (r) { return r[1] != null; }), x, 0, H, W);
    if (lo < 0 && hi > 0) svg.appendChild(s('line', {x1: 0, x2: W, y1: y(0), y2: y(0), stroke: 'var(--line)', 'stroke-width': 1, 'vector-effect': 'non-scaling-stroke'}));
    if (opts.ref != null && opts.ref > lo && opts.ref < hi) svg.appendChild(s('line', {x1: 0, x2: W, y1: y(opts.ref), y2: y(opts.ref), stroke: 'var(--muted)', 'stroke-dasharray': '3 3', 'stroke-width': 1, 'vector-effect': 'non-scaling-stroke'}));
    var d = ''; rows.forEach(function (r) { if (r[1] == null) return; d += (d ? 'L' : 'M') + x(r[0]).toFixed(1) + ',' + y(r[1]).toFixed(1); });
    svg.appendChild(s('path', {d: d, fill: 'none', stroke: opts.bands ? 'var(--fg)' : 'var(--c0)', 'stroke-width': 1.6, 'vector-effect': 'non-scaling-stroke'}));
    var L = rows[rows.length - 1];
    svg.appendChild(s('circle', {cx: x(L[0]), cy: y(L[1]), r: 2.6, fill: opts.bands ? 'var(--fg)' : 'var(--c0)'}));
    var holder = el('div'); holder.appendChild(svg);
    var pts = rows.filter(function (r) { return r[1] != null; });
    if (opts.label) STEScrub(svg, W, H, pts.length, function (k) { var r = pts[k]; return {x: x(r[0]), dots: [[y(r[1]), opts.bands ? 'var(--fg)' : 'var(--c0)']], text: opts.label(r)}; });
    return holder;
  }

  var REF = {core_pce: 2, core_pce_3m: 2, pce: 2, cpi: 2, core_cpi: 2, median_cpi: 2, trim_pce: 2, be5: 2, fwd5y5: 2, sticky: 2, openings: 1, sahm: 0.5, stlfsi: 1, nfci: 0, interest_defense: 1};
  // inflation rates whose charts are shaded by the same bands as the regime label
  var INF = {cpi: 1, core_pce: 1, core_pce_3m: 1, pce: 1, core_cpi: 1, median_cpi: 1, trim_pce: 1, sticky: 1, shelter: 1, supercore: 1, be5: 1, fwd5y5: 1, mich: 1, expinf1: 1, expinf10: 1};
  var STATUS = {ok: '', stale: 'older than usual', carried: 'source failed, last value carried', failed: 'no data yet'};
  var CHECKMSG = 'flagged by our data check, being verified';
  var PRI = {A: 'Priority A: central to the STE Foundations thesis.', B: 'Priority B: useful context for the thesis.', C: 'Priority C: background, checked less often.'};
  var HIDE = {cpi_long: 1};
  var NOMOVE = {gold_real: 1}; // same number as the gold price // drawn as the long regime chart instead of a card

  function changes(i) { var p = []; var a = chg(i, i.prev); if (a) p.push(a + ' on prior'); var b = chg(i, i.year_ago); if (b) p.push(b + ' on a year ago'); return p.join(' · '); }
  function nameRow(i, withPri) {
    var top = el('div', 'top'), nm = el('span', 'nm', i.name);
    nm.appendChild(info(i.what + (i.note && i.note.length > 8 ? ' ' + i.note : '')));
    top.appendChild(nm);
    if (withPri) { var p = el('span', 'pri ' + i.pri, i.pri); p.dataset.tip = PRI[i.pri]; p.tabIndex = 0; top.appendChild(p); }
    return top;
  }
  function indCard(i) {
    var c = el('div', 'card ind'); c.id = 'i-' + i.id;
    c.appendChild(nameRow(i, true));
    var vr = el('div', 'vrow'); vr.appendChild(el('span', 'val', fmt(i.value, i.unit, i.dec))); vr.appendChild(el('span', 'chg', changes(i))); c.appendChild(vr);
    if (i.spark && i.spark.length > 1) c.appendChild(spark(i.spark, {ref: REF[i.id], bands: INF[i.id], label: function (r) { return period(r[0], i.freq) + ': ' + fmt(r[1], i.unit, i.dec); }}));
    var m = el('div', 'meta');
    m.appendChild(document.createTextNode((i.date ? period(i.date, i.freq) + ' · ' : '')));
    var a2 = el('a', null, i.src); a2.href = i.url; a2.target = '_blank'; a2.rel = 'noopener'; m.appendChild(a2);
    if (i.filled && i.filled.length) { m.appendChild(document.createTextNode(' · ')); var f = el('span', 'g', 'base month filled'); f.tabIndex = 0; f.dataset.tip = 'No data was published for ' + i.filled.map(function (x) { return period(x + '-01', 'm'); }).join(', ') + ' (US government shutdown). It is filled with the geometric mean of the months either side, the same rule the odds pipeline uses.'; m.appendChild(f); }
    if (i.status && i.status !== 'ok') { m.appendChild(document.createTextNode(' · ')); m.appendChild(el('span', 'st-' + i.status, STATUS[i.status])); }
    if (i.checks && i.checks.length) { m.appendChild(document.createTextNode(' · ')); var fl = el('span', 'st-stale', CHECKMSG); fl.dataset.tip = i.checks.join('. '); fl.tabIndex = 0; m.appendChild(fl); }
    c.appendChild(m);
    return gloss(c);
  }
  // compact card for the quick look; tapping it opens the indicator in its tab
  function miniCard(i, go, why) {
    var c = el('div', 'card ind mini'); c.tabIndex = 0; c.setAttribute('role', 'link');
    c.appendChild(nameRow(i, false));
    var vr = el('div', 'vrow'); vr.appendChild(el('span', 'val', fmt(i.value, i.unit, i.dec)));
    var y = chg(i, i.year_ago); vr.appendChild(el('span', 'chg', y ? y + ' on a year ago' : (i.date ? period(i.date, i.freq) : '')));
    c.appendChild(vr);
    if (i.spark && i.spark.length > 1) c.appendChild(spark(i.spark, {ref: REF[i.id], bands: INF[i.id], h: 38, label: function (r) { return period(r[0], i.freq) + ': ' + fmt(r[1], i.unit, i.dec); }}));
    var m = el('div', 'meta', (i.date ? period(i.date, i.freq) : '') + (why ? ' · ' + why : '') + (i.status && i.status !== 'ok' ? ' · ' + STATUS[i.status] : '') + (i.checks && i.checks.length ? ' · ' + CHECKMSG : ''));
    c.appendChild(m);
    var open = function () { go(i.group, 'i-' + i.id); };
    c.addEventListener('click', open);
    c.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target === c) open(); });
    return gloss(c);
  }
  // how big the past year's change is against this indicator's own 1-year changes over its chart period
  function surprise(i) {
    var r = (i.spark || []).filter(function (p) { return p[1] != null; });
    if (r.length < 40 || i.status === 'failed' || i.status === 'carried' || (i.checks && i.checks.length)) return null;
    var logs = r.every(function (p) { return p[1] > 0; }) && i.unit !== '%' && i.unit !== 'pts' && i.unit !== 'index';
    var ch = [], j = 0;
    for (var k = 0; k < r.length; k++) {
      var tk = Date.parse(r[k][0]) - 365 * 864e5;
      while (j + 1 < k && Date.parse(r[j + 1][0]) <= tk) j++;
      if (Date.parse(r[j][0]) > tk) continue;
      ch.push(logs ? Math.log(r[k][1] / r[j][1]) : r[k][1] - r[j][1]);
    }
    if (ch.length < 20) return null;
    // the share of past 1-year moves at least as big as the latest one, by size in either direction
    var last = ch[ch.length - 1], rms = Math.sqrt(ch.reduce(function (a, b) { return a + b * b; }, 0) / ch.length);
    if (!rms) return null;
    var above = ch.filter(function (c) { return Math.abs(c) >= Math.abs(last); }).length;
    return {z: last / rms, rank: above / ch.length, since: r[0][0].slice(0, 4)};
  }

  // ---------- the long inflation chart, shaded by band month by month
  function regimeChart(R, opt) {
    opt = opt || {};
    var box = el('div', 'card wide chartbox');
    box.appendChild(lab('Inflation since 1914, shaded by regime', 'Each month\'s background shows the band inflation was in that month, with the same bands and the same measure as the regime label: core PCE, the Fed\'s measure, from 1960, and CPI before that, when core PCE did not exist. Bands: below 2%, 2 to 3%, 3 to 5% and over 5%. The grey marks at the top show the only time since 1960 that the money supply (M2) shrank over a year. The axis is cut at −12% and 20%; deflation in 1921 and inflation in 1917 to 1920 went beyond it.'));
    var RANGES = [['all', 'Since 1914', 1914], ['50', '50 years', null], ['10', '10 years', null]];
    var chips = el('div', 'chips sm'), holder = el('div'), read = el('div', 'readout');
    box.appendChild(chips); box.appendChild(holder); box.appendChild(read);
    var lastYear = +R.cpi[R.cpi.length - 1][0].slice(0, 4);
    var m2 = el('span'); var mi = el('i', 'sw'); mi.style.background = 'var(--muted)'; m2.appendChild(mi); m2.appendChild(document.createTextNode('Money supply (M2) shrank'));
    var lc = el('span'); var li = el('i'); li.style.background = 'var(--fg)'; lc.appendChild(li); lc.appendChild(document.createTextNode('CPI'));
    var lp = el('span'); var lpi = el('i'); lpi.style.background = 'var(--c1)'; lp.appendChild(lpi); lp.appendChild(document.createTextNode('Core PCE'));
    box.appendChild(gloss(bandLegend([lc, lp, m2])));
    var pceAt = {}; R.core_pce.forEach(function (p) { pceAt[p[0]] = p[1]; });
    function draw(key) {
      [].forEach.call(chips.children, function (b) { b.classList.toggle('on', b.dataset.k === key); });
      var from = key === 'all' ? '1914-01' : (lastYear - (+key)) + R.cpi[R.cpi.length - 1][0].slice(4);
      var pts = R.cpi.filter(function (p) { return p[0] >= from; }), pce = R.core_pce.filter(function (p) { return p[0] >= from; });
      var narrow = innerWidth < 700, W = narrow ? 400 : 1000, H = narrow ? 240 : (opt.h || 280), m = {t: 16, r: 8, b: 22, l: narrow ? 32 : 38};
      var t = function (ym) { return Date.UTC(+ym.slice(0, 4), +ym.slice(5, 7) - 1, 1); };
      var t0 = t(pts[0][0]), t1 = t(pts[pts.length - 1][0]) + 30 * 864e5;
      var x = function (ym) { return m.l + (t(ym) - t0) / (t1 - t0) * (W - m.l - m.r); };
      var vals = pts.map(function (p) { return p[1]; }).concat(pce.map(function (p) { return p[1]; }));
      var lo = Math.max(-12, Math.floor(Math.min(0, Math.min.apply(null, vals)) - 0.5)), hi = Math.min(20, Math.ceil(Math.max.apply(null, vals) + 0.5));
      var step = hi - lo > 20 ? 5 : hi - lo > 8 ? 2 : 1;
      var y = function (v) { return m.t + (hi - Math.max(lo, Math.min(hi, v))) / (hi - lo) * (H - m.t - m.b); };
      var svg = s('svg', {viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': 'US CPI inflation, yearly change, with each month shaded by its inflation band'});
      var reg = pts.map(function (p) { return [p[0], pceAt[p[0]] != null ? pceAt[p[0]] : p[1]]; });
      shade(svg, reg, x, m.t, H - m.t - m.b, W - m.r);
      (R.m2_falls || []).forEach(function (f) {
        var a = f.start.slice(0, 7), b = f.end.slice(0, 7); if (b < from) return;
        var xa = x(a < from ? from : a), xb = x(b);
        svg.appendChild(s('rect', {x: xa, y: 2, width: Math.max(3, xb - xa), height: 8, fill: 'var(--muted)', rx: 2}));
      });
      for (var g = Math.ceil(lo / step) * step; g <= hi; g += step) {
        svg.appendChild(s('line', {x1: m.l, x2: W - m.r, y1: y(g), y2: y(g), stroke: g === 0 ? 'var(--muted)' : 'var(--grid)', 'stroke-width': g === 0 ? 0.9 : 0.6}));
        var tx = s('text', {x: m.l - 5, y: y(g) + 4, 'text-anchor': 'end'}); tx.textContent = g + '%'; svg.appendChild(tx);
      }
      var span = lastYear - +pts[0][0].slice(0, 4), ys = span > 60 ? (narrow ? 20 : 10) : span > 20 ? (narrow ? 10 : 5) : (narrow ? 2 : 1);
      for (var yr = Math.ceil(+pts[0][0].slice(0, 4) / ys) * ys; yr <= lastYear; yr += ys) { if (yr + '-01' < pts[0][0]) continue; var tx2 = s('text', {x: x(yr + '-01'), y: H - 5, 'text-anchor': 'middle'}); tx2.textContent = yr; svg.appendChild(tx2); }
      var line = function (arr, stroke, w) { var d = ''; arr.forEach(function (p) { d += (d ? 'L' : 'M') + x(p[0]).toFixed(1) + ',' + y(p[1]).toFixed(1); }); svg.appendChild(s('path', {d: d, fill: 'none', stroke: stroke, 'stroke-width': w, 'stroke-linejoin': 'round'})); };
      line(pts, 'var(--fg)', key === 'all' ? 1.1 : 1.6);
      line(pce, 'var(--c1)', key === 'all' ? 1.3 : 1.8);
      var cur = s('line', {y1: m.t, y2: H - m.b, stroke: 'var(--fg)', 'stroke-width': 0.8, 'stroke-dasharray': '3 3', visibility: 'hidden'}); svg.appendChild(cur);
      var dot = s('circle', {r: 3.5, fill: 'var(--fg)'}); svg.appendChild(dot);
      function at(k) {
        var p = pts[k]; dot.setAttribute('cx', x(p[0])); dot.setAttribute('cy', y(p[1]));
        cur.setAttribute('x1', x(p[0])); cur.setAttribute('x2', x(p[0]));
        var c = pceAt[p[0]];
        read.textContent = period(p[0], 'm') + ': CPI ' + num(p[1], 1) + '%' + (c != null ? ' · core PCE ' + num(c, 1) + '%' : '') + ' · ' + BTXT[band(c != null ? c : p[1])];
      }
      at(pts.length - 1);
      var hit = s('rect', {x: m.l, y: 0, width: W - m.l - m.r, height: H, fill: 'transparent'});
      var track = function (e) {
        var r = svg.getBoundingClientRect(), xx = (e.clientX - r.left) / r.width * W;
        var tt = t0 + (xx - m.l) / (W - m.l - m.r) * (t1 - t0), k = 0, best = 1e18;
        for (var q = 0; q < pts.length; q++) { var dd = Math.abs(t(pts[q][0]) - tt); if (dd < best) { best = dd; k = q; } }
        cur.setAttribute('visibility', 'visible'); at(k);
      };
      hit.addEventListener('pointermove', track);
      hit.addEventListener('pointerdown', track);
      // with a mouse, leaving the chart goes back to the latest month; after a tap the chosen month stays
      hit.addEventListener('pointerleave', function (e) { if (e.pointerType !== 'mouse') return; cur.setAttribute('visibility', 'hidden'); at(pts.length - 1); });
      svg.appendChild(hit);
      holder.innerHTML = ''; holder.appendChild(svg);
    }
    RANGES.forEach(function (r) { var b = el('button', null, r[1]); b.type = 'button'; b.dataset.k = r[0]; b.addEventListener('click', function () { draw(r[0]); }); chips.appendChild(b); });
    draw(opt.range || 'all');
    return box;
  }

  function dotPlot(F) {
    var S = F.sep, P = F.sep_prev, box = el('div', 'card wide chartbox');
    box.appendChild(lab('Dot plot: where each Fed official expects the policy rate at year end', 'Each dot is one official\'s projection for the fed funds rate at the end of that year. The Fed publishes them 4 times a year. In the table, the previous round\'s median is in brackets where it differs.'));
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
        var hit = s('rect', {x: cx - Math.max(14, d[1] * 5.5 + 6), y: y(d[0]) - 9, width: 2 * Math.max(14, d[1] * 5.5 + 6), height: 18, fill: 'transparent', class: 'hit', tabindex: 0});
        hit.dataset.tip = yv + ': ' + d[1] + (d[1] === 1 ? ' official expects ' : ' officials expect ') + num(d[0], 3) + '% at year end'; svg.appendChild(hit);
      });
      if (med[k] != null) { var yy = y(+med[k]); svg.appendChild(s('line', {x1: cx - cw * 0.42, x2: cx + cw * 0.42, y1: yy, y2: yy, stroke: 'var(--fg)', 'stroke-width': 1.6})); }
      if (pmed[k] != null) { var yp = y(+pmed[k]); svg.appendChild(s('line', {x1: cx - cw * 0.42, x2: cx + cw * 0.42, y1: yp, y2: yp, stroke: 'var(--c1)', 'stroke-width': 1.4, 'stroke-dasharray': '4 3'})); }
    });
    box.appendChild(svg);
    var lg = el('div', 'legend');
    lg.innerHTML = '<span><i style="background:var(--c0);height:8px;width:8px;border-radius:50%"></i>One official</span><span><i style="background:var(--fg)"></i>Median, ' + day(S.date) + '</span>' + (P ? '<span><i style="background:var(--c1)"></i>Median, ' + day(P.date) + '</span>' : '') + '<span><a href="' + S.url + '" target="_blank" rel="noopener">Fed projection tables</a></span>';
    box.appendChild(lg);
    var tw = el('div', 'tw'); var t = el('table'); var th = '<thead><tr><th>Median (previous)</th>' + years.map(function (y) { return '<th>' + y + '</th>'; }).join('') + '</tr></thead><tbody>';
    ['Federal funds rate', 'Core PCE inflation', 'PCE inflation', 'Unemployment rate', 'Change in real GDP'].forEach(function (k) {
      var r = S.medians[k]; if (!r) return;
      th += '<tr><td>' + k + '</td>' + years.map(function (y, j) {
        var a = r.now[j], b = r.prev ? r.prev[j] : null;
        var arrow = a != null && b != null && +a !== +b ? ' <span class="' + (+a > +b ? 'up' : 'dn') + '">(' + b + ')</span>' : '';
        return '<td>' + (a == null ? '' : a + '%') + arrow + '</td>';
      }).join('') + '</tr>';
    });
    t.innerHTML = th + '</tbody>'; tw.appendChild(t); box.appendChild(tw);
    return gloss(box);
  }

  function curveCard(F) {
    var c = el('div', 'card');
    c.appendChild(lab('Market path from Treasury yields', 'Yields above the midpoint of the Fed\'s range (' + (F.mid != null ? F.mid.toFixed(3) + '%' : 'n/a') + ') mean markets price higher rates over that horizon; below it, cuts. Bills also carry a small term premium. CME FedWatch blocks automated access, so meeting-by-meeting odds are not shown.'));
    var Y = F.yields || {}, keys = Object.keys(Y);
    var t = el('table'), h = '<thead><tr><th>Maturity</th><th>Yield</th><th>vs today\'s rate</th></tr></thead><tbody>';
    keys.forEach(function (k) { var d = Y[k].value - F.mid; h += '<tr><td>' + k + '</td><td>' + Y[k].value.toFixed(2) + '%</td><td class="' + (d > 0.05 ? 'up' : d < -0.05 ? 'dn' : '') + '">' + (d >= 0 ? '+' : '−') + Math.abs(d).toFixed(2) + '</td></tr>'; });
    t.innerHTML = h + '</tbody>'; c.appendChild(t);
    return c;
  }

  function fedCard(F, CAL) {
    var c = el('div', 'card');
    c.appendChild(lab('Fed policy and calendar', 'US data releases come out at 8:30 New York time (17:30 Dubai in winter). This page refreshes at 18:37 Dubai.'));
    var ul = el('ul', 'list');
    var add = function (h) { var li = el('li'); li.innerHTML = h; ul.appendChild(li); };
    add('<b>Target range:</b> ' + F.target[0].toFixed(2) + ' to ' + F.target[1].toFixed(2) + '%');
    if (F.last_move) add('<b>Last move:</b> ' + (F.last_move.chg < 0 ? 'cut' : 'hike') + ' of ' + Math.round(Math.abs(F.last_move.chg) * 100) + ' bp on ' + day(F.last_move.date) + ' · past 12 months: ' + F.cuts_12m + ' cuts, ' + F.hikes_12m + ' hikes');
    (CAL && CAL.meetings || F.next_meetings || []).slice(0, 3).forEach(function (m, k) {
      var dd = Math.round((Date.parse(m.date + 'T19:00:00Z') - Date.now()) / 864e5);
      add((k === 0 ? '<b>Next meeting:</b> ' : '<b>Then:</b> ') + day(m.date) + (m.sep ? ' · with a new dot plot' : '') + (k === 0 ? ' · in ' + dd + ' days' : ''));
    });
    (CAL && CAL.releases || []).forEach(function (r) { add('<b>' + r.name + ':</b> ' + (r.next ? 'next ' + day(r.next) : 'next date not posted yet') + (r.last ? ' · last ' + day(r.last) : '')); });
    c.appendChild(ul);
    return gloss(c);
  }

  function statementCard(St) {
    var c = el('div', 'card wide');
    c.appendChild(lab('Latest FOMC statement, ' + day(St.date) + ', with changes since ' + day(St.prev_date), 'Green: words added. Struck through: words removed. Compared word for word with the previous statement, with no tone scoring.'));
    if (St.vote) c.appendChild(el('div', 'cap nog', St.vote.replace(/:$/, '.')));
    var d = el('div', 'diff nog'); var p = el('p');
    St.diff.forEach(function (x) {
      x[1].split('¶').forEach(function (txt, k) {
        if (k > 0) { d.appendChild(p); p = el('p'); }
        txt = txt.trim(); if (!txt) return;
        var node = x[0] === '+' ? el('ins', null, txt) : x[0] === '-' ? el('del', null, txt) : document.createTextNode(txt);
        if (p.childNodes.length) p.appendChild(document.createTextNode(' '));
        p.appendChild(node);
      });
    });
    d.appendChild(p); c.appendChild(d);
    var a = el('a', 'meta', 'Read it on federalreserve.gov'); a.href = St.url; a.target = '_blank'; a.rel = 'noopener'; c.appendChild(a);
    return gloss(c);
  }

  function feedCard(Fd) {
    var c = el('div', 'card wide');
    c.appendChild(lab('Recent Fed speeches and releases'));
    var ul = el('ul', 'list cols');
    (Fd.releases || []).slice(0, 3).concat(Fd.speeches || []).slice(0, 10).forEach(function (x) {
      var li = el('li'); var a = el('a', null, x.title); a.href = x.url; a.target = '_blank'; a.rel = 'noopener';
      li.appendChild(a); li.appendChild(el('div', 'meta', day(x.date) + (x.desc && x.desc !== x.title ? ' · ' + x.desc : ''))); ul.appendChild(li);
    });
    c.appendChild(ul); return c;
  }

  // ---------- inflation releases: what the nowcast expects next, and how past prints compared
  var NCURL = 'https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting';
  var mon = function (ym) { return period(ym + '-01', 'm'); };
  var p2 = function (v) { return v == null ? '' : fmt(v, '%', 2); };
  var todayLocal = function () { var d = new Date(); return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2); };
  function relDay(d) { if (!d) return 'date not posted'; var t = todayLocal(); return d === t ? 'Today, ' + day(d) : day(d); }
  function typical(m, u) { var x = m.history.filter(function (h) { return h['actual_' + u] != null && h['nowcast_' + u] != null; }); if (x.length < 6) return null; return x.reduce(function (a, h) { return a + Math.abs(h['actual_' + u] - h['nowcast_' + u]); }, 0) / x.length; }
  function surp(h, u, typ) {
    var a = h['actual_' + u], n = h['nowcast_' + u]; if (a == null || n == null) return {html: '', word: null};
    var d = a - n, word = typ != null && Math.abs(d) > typ ? (d > 0 ? 'hotter' : 'cooler') : 'in line';
    return {html: '<span class="' + (word === 'hotter' ? 'dn' : word === 'cooler' ? 'up' : '') + '">' + (Math.abs(d) < 0.005 ? '' : d > 0 ? '+' : '−') + num(Math.abs(d), 2) + (word !== 'in line' ? ' ' + word : '') + '</span>', word: word, d: d};
  }
  function nextCard(N, wide) {
    var c = el('div', 'card' + (wide ? ' wide' : ''));
    c.appendChild(lab('Next inflation releases: what the nowcast expects', 'The Cleveland Fed\'s nowcast estimates each CPI and PCE reading before it is published, from daily oil and gasoline prices and the latest monthly data. It is updated every working day' + (N.updated ? ' (last ' + day(N.updated) + ')' : '') + '. Economists\' consensus forecasts are not available free, so the nowcast stands in for "what people expect". Last print: the most recent published reading for that measure. Official releases round to one decimal.'));
    var tw = el('div', 'tw'), t = el('table', 'nc');
    var h = '<thead><tr><th>Measure</th><th class="desk">Month</th><th class="desk">Release</th><th class="r">Expected<br>m/m</th><th class="r">Expected<br>y/y</th><th class="r">Last<br>m/m</th><th class="r desk">Last<br>y/y</th></tr></thead><tbody>';
    N.measures.forEach(function (m) {
      var n = m.next, last = m.history[m.history.length - 1] || {};
      h += '<tr><td><b>' + m.name + '</b><div class="cap mob">' + (n ? mon(n.month).split(' ')[0] + ' data, ' + (n.release === todayLocal() ? 'out today' : n.release ? 'out ' + day(n.release).replace(/ 20\d\d$/, '') : 'date not posted') : '') + '</div></td><td class="desk">' + (n ? mon(n.month) : '') + '</td><td class="desk">' + (n ? relDay(n.release) : 'n/a') + '</td><td class="num">' + (n ? p2(n.nowcast_m) : '') + '</td><td class="num">' + (n ? p2(n.nowcast_y) : '') + '</td><td class="num">' + p2(last.actual_m) + (last.month ? ' <span class="cap desk">' + mon(last.month).split(' ')[0] + '</span>' : '') + '</td><td class="num desk">' + p2(last.actual_y) + '</td></tr>';
    });
    t.innerHTML = h + '</tbody>'; tw.appendChild(t); c.appendChild(tw);
    var a = el('a', 'meta', 'Cleveland Fed inflation nowcasting'); a.href = NCURL; a.target = '_blank'; a.rel = 'noopener'; c.appendChild(a);
    return gloss(c);
  }
  function recordCard(N) {
    var c = el('div', 'card wide');
    c.appendChild(lab('Inflation prints vs the nowcast', 'Expected: the Cleveland Fed nowcast on the day before the release. Actual: the reading as first published. Surprise: actual minus expected, in percentage points. We call a print hotter or cooler than expected when the surprise is bigger than the nowcast\'s average miss for that measure over the last 2 years; otherwise it is in line. Hotter is shown in red.'));
    var chips = el('div', 'chips sm'), body = el('div'), read = el('div', 'read');
    c.appendChild(read); c.appendChild(chips); c.appendChild(body);
    var by = {}; N.measures.forEach(function (m) { by[m.key] = m; });
    // one-line read of the latest CPI and PCE releases (month-over-month, the number markets react to)
    var lines = [];
    [['cpi', 'core_cpi', 'CPI'], ['pce', 'core_pce', 'PCE']].forEach(function (g) {
      var hm = by[g[0]], cm = by[g[1]]; if (!hm || !cm || !hm.history.length || !cm.history.length) return;
      var H = hm.history[hm.history.length - 1], C = cm.history[cm.history.length - 1], s = surp(C, 'm', typical(cm, 'm'));
      lines.push(mon(H.month).split(' ')[0] + ' ' + g[2] + ' (' + day(H.released) + '): ' + p2(H.actual_m) + ' vs ' + p2(H.nowcast_m) + ' expected; core ' + p2(C.actual_m) + ' vs ' + p2(C.nowcast_m) + (s.word ? ', ' + (s.word === 'in line' ? 'in line' : s.word + ' than expected') : '') + '.');
    });
    read.textContent = lines.join(' ');
    function draw(u) {
      [].forEach.call(chips.children, function (b) { b.classList.toggle('on', b.dataset.k === u); });
      body.innerHTML = '';
      var wrap = el('div', 'pair');
      ['cpi', 'core_cpi', 'pce', 'core_pce'].forEach(function (k) {
        var m = by[k]; if (!m) return;
        var typ = typical(m, u), box = el('div');
        box.appendChild(el('div', 'sub', m.name));
        var tw = el('div', 'tw'), t = el('table', 'nc');
        var h = '<thead><tr><th>Month</th><th class="r">Expected</th><th class="r">Actual</th><th class="r">Surprise</th></tr></thead><tbody>';
        m.history.slice(-6).reverse().forEach(function (x) {
          h += '<tr><td>' + mon(x.month) + '</td><td class="num">' + p2(x['nowcast_' + u]) + '</td><td class="num"><b>' + p2(x['actual_' + u]) + '</b></td><td class="num">' + surp(x, u, typ).html + '</td></tr>';
        });
        t.innerHTML = h + '</tbody>'; tw.appendChild(t); box.appendChild(tw);
        if (typ != null) box.appendChild(el('div', 'note', 'Average miss over 2 years: ' + num(typ, 2) + ' points.'));
        wrap.appendChild(box);
      });
      body.appendChild(wrap);
    }
    [['m', 'Month-over-month'], ['y', 'Year-over-year']].forEach(function (r) { var b = el('button', null, r[1]); b.type = 'button'; b.dataset.k = r[0]; b.addEventListener('click', function () { draw(r[0]); }); chips.appendChild(b); });
    draw('m');
    return gloss(c);
  }

  function tableCard(title, head, rows, note, wide) {
    var c = el('div', 'card' + (wide ? ' wide' : ''));
    c.appendChild(lab(title, note));
    var tw = el('div', 'tw'), t = el('table');
    t.innerHTML = '<thead><tr>' + head.map(function (h) { return '<th>' + h + '</th>'; }).join('') + '</tr></thead><tbody>' + rows.map(function (r) { return '<tr>' + r.map(function (x) { return '<td>' + x + '</td>'; }).join('') + '</tr>'; }).join('') + '</tbody>';
    tw.appendChild(t); c.appendChild(tw);
    return c;
  }
  var pc = function (v) { return v == null ? '' : '<span class="' + (v > 0 ? 'up' : v < 0 ? 'dn' : '') + '">' + (v >= 0 ? '+' : '−') + num(Math.abs(v), 1) + '%</span>'; };

  function ladderCard(L, look) {
    var c = el('div', 'card wide');
    c.appendChild(lab('Falls from the high, with STE\'s buying steps', 'STE Foundations (part 4) describes how we add to stocks in a fall: in four equal steps, at falls of 10, 20, 30 and 40% from the high. The bar runs from 0 to 50% below the high; the marks are the four steps. This shows where markets stand, not advice.'));
    (L.rows || []).forEach(function (r) {
      var row = el('div', 'lrow');
      row.appendChild(el('div', 'nm', r.name + ': ' + num(Math.abs(r.dd), 1) + '% below its high of ' + num(r.high, r.high > 1000 ? 0 : 2) + ' (' + day(r.high_date) + ')' + (r.deploy ? ' · ' + (r.deploy / 25) + ' of 4 steps reached' : '')));
      var lad = el('div', 'ladder'); lad.appendChild(el('div', 'track'));
      var max = 50, f = el('div', 'fill'); f.style.width = Math.min(100, 100 * Math.abs(r.dd) / max) + '%'; lad.appendChild(f);
      L.ladder.forEach(function (x, k) { var mk = el('div', 'mk'); mk.style.left = (100 * x[0] / max) + '%'; mk.innerHTML = '<b>−' + x[0] + '%</b><span>step ' + (k + 1) + '</span>'; lad.appendChild(mk); });
      row.appendChild(lad);
      if (r.next) row.appendChild(el('div', 'note', 'Next step at ' + num(r.next.level, r.next.level > 1000 ? 0 : 2) + ', ' + r.next.fall + '% below the high.'));
      c.appendChild(row);
    });
    var so = look && look.pieces && look.pieces.selloff, p = look && look.pieces;
    var txt = so && so.active ? 'Type of sell-off: ' + so.label + '. ' : 'No fall of 10% or more is under way. ';
    if (p) txt += p.rescue_room === 'yes' ? 'Inflation is low enough that the Fed would have room to step in if a panic started.' : 'Inflation is high enough that the Fed might hold back if a sell-off started, as in 2022.';
    c.appendChild(el('div', 'read', txt));
    return gloss(c);
  }

  function kpi(labTxt, v, sub, color, sm) {
    var c = el('div', 'card kpi'); c.appendChild(el('div', 'cap', labTxt));
    var x = el('div', 'v nog' + (sm ? ' sm' : ''), v); if (color) x.style.color = color; c.appendChild(x);
    c.appendChild(el('div', 'cap', sub || '')); return gloss(c);
  }



  // ---------- Treasury watch
  function refundingCard(T) {
    var R = T.refunding, c = el('div', 'card');
    c.appendChild(lab('Quarterly refunding', 'Four times a year the Treasury says how much it will borrow and in which maturities. More long bonds than expected tends to push long yields up; fewer, down. Next date and key lines from the latest statement.'));
    var dd = Math.round((Date.parse(R.next + 'T13:30:00Z') - Date.now()) / 864e5);
    var ul = el('ul', 'list');
    var add = function (h) { var li = el('li'); li.innerHTML = h; ul.appendChild(li); };
    add('<b>Next refunding:</b> ' + day(R.next) + (dd >= 0 ? ' · in ' + dd + ' days' : ''));
    R.lines.forEach(function (x) { add(x); });
    if (T.debt_limit) { var L = T.debt_limit; add('<b>Debt limit:</b> $' + num(L.limit_tn, 3) + ' trillion; $' + num(L.headroom_tn, 2) + ' trillion of room left on ' + day(L.as_of)); }
    if (T.buybacks) add('<b>Buybacks since ' + day(T.buybacks.since).replace(/ 20\d\d$/, '') + ':</b> $' + num(T.buybacks.since_refunding_bn, 1) + ' billion accepted');
    c.appendChild(ul);
    var a = el('a', 'more', 'Statement of ' + day(R.last)); a.href = R.url; a.target = '_blank'; a.rel = 'noopener'; c.appendChild(a);
    return gloss(c);
  }
  function vsAvg(v, a, n, unit, hiGood) {
    if (v == null) return '';
    var s = num(v, unit === 'x' ? 2 : 1) + (unit === 'x' ? 'x' : '%');
    if (a == null) return s;
    var d = v - a, cls = Math.abs(d) < (unit === 'x' ? 0.05 : 2) ? '' : (d > 0) === hiGood ? 'up' : 'dn';
    return s + ' <span class="cap ' + cls + '">(' + num(a, unit === 'x' ? 2 : 1) + ')</span>';
  }
  function auctionsCard(T) {
    var c = el('div', 'card wide');
    c.appendChild(lab('Auction demand: the latest auction of each maturity', 'Bid-to-cover: bids received for each dollar sold; higher is stronger. Foreign: the share bought by indirect bidders, mostly foreign central banks and funds bidding through dealers. Dealers: the share left with the primary dealers, who must bid and absorb what others don\'t want; higher means weaker demand. In brackets: the average of the previous 6 auctions of the same maturity, green when today is stronger, red when weaker. Reopenings count with the original maturity. TIPS and floating-rate notes are left out. The usual "tail" against the pre-auction yield needs paid data, so dealers\' share stands in for it. Results come from Treasury\'s Fiscal Data service, which posts them a few weeks after each auction.'));
    var tw = el('div', 'tw'), t = el('table', 'nc');
    var h = '<thead><tr><th>Maturity</th><th class="desk">Date</th><th class="r desk">Size</th><th class="r">Bid-to-cover</th><th class="r">Foreign</th><th class="r">Dealers</th><th class="r desk">Yield</th></tr></thead><tbody>';
    T.auctions.latest.forEach(function (a) {
      h += '<tr><td><b>' + a.term + '-year</b><div class="cap mob">' + day(a.date).replace(/ 20\d\d$/, '') + '</div></td><td class="desk">' + day(a.date) + '</td><td class="num desk">$' + num(a.size_bn, 0) + 'bn</td><td class="num">' + vsAvg(a.btc, a.btc_avg, a.n_prev, 'x', true) + '</td><td class="num">' + vsAvg(a.indirect, a.indirect_avg, a.n_prev, '%', true) + '</td><td class="num">' + vsAvg(a.dealers, a.dealers_avg, a.n_prev, '%', false) + '</td><td class="num desk">' + (a.yield == null ? '' : num(a.yield, 3) + '%') + '</td></tr>';
    });
    t.innerHTML = h + '</tbody>'; tw.appendChild(t); c.appendChild(tw);
    var a2 = el('a', 'meta', 'US Treasury Fiscal Data: auction results'); a2.href = 'https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/'; a2.target = '_blank'; a2.rel = 'noopener'; c.appendChild(a2);
    return gloss(c);
  }
  function buybacksCard(T) {
    var c = el('div', 'card');
    c.appendChild(lab('Recent buybacks', 'The Treasury buys back older, less traded bonds, for liquidity support (to make the market work better) or for cash management. Accepted: the amount bought, out of what dealers offered.'));
    var tw = el('div', 'tw'), t = el('table', 'nc');
    var h = '<thead><tr><th>Date</th><th>Bucket</th><th class="r">Accepted</th></tr></thead><tbody>';
    T.buybacks.recent.slice(0, 6).forEach(function (o) { h += '<tr><td>' + day(o.date).replace(/ 20\d\d$/, '') + '</td><td>' + (o.bucket || '') + '<div class="cap">' + (o.type || '') + '</div></td><td class="num">$' + num(o.accepted_bn, 2) + 'bn <span class="cap">of ' + num(o.offered_bn, 1) + '</span></td></tr>'; });
    t.innerHTML = h + '</tbody>'; tw.appendChild(t); c.appendChild(tw);
    return c;
  }

  // ---------- front page (index.html): what changed, odds and tested signals, markets, the macro picture, the next 14 days
  var sgn = function (v, n, unit) { return (v > 0 ? '+' : v < 0 ? '−' : '') + num(Math.abs(v), n) + (unit || ''); };
  function crossFmt(r, v) {
    if (r.kind === 'bp') return num(v, 2) + '%';
    if (r.key === 'vix') return num(v, 1);
    if (r.key === 'oil') return '$' + num(v, 2);
    return num(v, v >= 1000 ? 0 : 2);
  }
  function crossChg(r, v) {
    if (v == null) return '';
    if (r.kind === 'bp') return sgn(Math.round(v), 0, ' bp');
    if (r.kind === 'pts') return sgn(v, 1);
    return sgn(v, 1, '%');
  }
  var UNUSUAL = 0.1;
  // green for good news for an investor in stocks, red for bad; yields, the dollar and oil stay neutral (good or bad depends on why)
  var RISKUP = {vix: 1, hy: 1}, PRICE = {spx: 1, acwi: 1, gold: 1, btc: 1};
  function toneCls(r, v) {
    if (v == null || Math.abs(v) < (r.kind === 'bp' ? 1 : 0.05)) return '';
    if (PRICE[r.key]) return v > 0 ? 'up' : 'dn';
    if (RISKUP[r.key]) return v > 0 ? 'dn' : 'up';
    return '';
  }
  var MKTS = ['spx', 'acwi', 'y10', 'hy', 'dollar', 'gold', 'btc', 'oil', 'vix'];
  function crossCard(X, compact) {
    var c = el('div', 'card wide cross' + (compact ? ' compact' : ''));
    c.appendChild(lab('Markets', 'Level: latest close. Changes over 1 week, 1 month and 1 year: percent for prices, basis points for yields and spreads, points for the VIX. A dot marks a 1-month move bigger than 90% of 1-month moves over the past 10 years. Range: where today sits between the low and the high, over 52 weeks for prices and 10 years for yields, spreads, the dollar, the VIX and oil (3 years for the high-yield spread, all FRED publishes). Green and red: good or bad for stocks (rises in stocks, gold and Bitcoin; falls in the VIX and the high-yield spread). Yields, the dollar and oil stay uncoloured, because a rise can be good or bad. Sources: FRED, Twelve Data and the S&P 500 closes used for the odds.'));
    var tw = el('div', 'tw'), t = el('table', 'xt');
    t.innerHTML = '<thead><tr><th>Market</th><th class="r">Level</th><th class="r desk">1 week</th><th class="r">1 month</th><th class="r">1 year</th>' + (compact ? '' : '<th class="desk">Range</th>') + '<th class="desk">Past year</th></tr></thead>';
    var tb = el('tbody');
    X.rows.filter(function (r) { return !compact || MKTS.indexOf(r.key) >= 0; }).forEach(function (r) {
      var tr = el('tr'), odd = r.m1_rank != null && r.m1_rank <= UNUSUAL;
      var nm = el('td'); nm.appendChild(el('span', 'nog', r.name)); nm.appendChild(el('div', 'cap', day(r.as_of).replace(/ 20\d\d$/, ''))); tr.appendChild(nm);
      var lv = el('td', 'num', crossFmt(r, r.value)); tr.appendChild(lv);
      tr.appendChild(el('td', 'num desk ' + toneCls(r, r.w1), crossChg(r, r.w1)));
      var m = el('td', 'num ' + toneCls(r, r.m1) + (odd ? ' odd' : ''), crossChg(r, r.m1));
      if (odd) { m.dataset.tip = 'Bigger than ' + Math.round(100 * (1 - r.m1_rank)) + '% of 1-month moves over the past 10 years.'; m.tabIndex = 0; }
      tr.appendChild(m);
      tr.appendChild(el('td', 'num ' + toneCls(r, r.y1), crossChg(r, r.y1)));
      var rg = el('td', 'desk'), bar = el('div', 'rng'), dot = el('i');
      var pos = r.hi > r.lo ? (r.value - r.lo) / (r.hi - r.lo) : 0.5; dot.style.left = (100 * pos) + '%'; bar.appendChild(dot); rg.appendChild(bar);
      var yrs = Math.round((Date.parse(r.as_of) - Date.parse(r.from)) / 3.156e10); rg.dataset.tip = (yrs <= 1 ? '52-week' : yrs + '-year') + ' range: low ' + crossFmt(r, r.lo) + ', high ' + crossFmt(r, r.hi) + '. Today is above ' + Math.round(100 * r.pctile) + '% of daily closes since ' + day(r.from) + '.';
      if (compact) { lv.dataset.tip = rg.dataset.tip; lv.tabIndex = 0; } else tr.appendChild(rg);
      var sk = el('td', 'desk skc'); if (r.spark && r.spark.length > 1) sk.appendChild(spark(r.spark, {h: 26, label: function (q) { return day(q[0]) + ': ' + crossFmt(r, q[1]); }})); tr.appendChild(sk);
      tb.appendChild(tr);
    });
    t.appendChild(tb); tw.appendChild(t); c.appendChild(tw);
    return c;
  }

  function oddsCard(O) {
    var c = el('div', 'card oddsc');
    c.appendChild(lab('Top and bottom odds', 'How often each asset was higher (bottom odds) or lower (top odds) over the next year after past readings like today\'s, next to its normal rate. Highlighted: 10 points or more above normal. Details and every signal are on the Odds page.'));
    c.appendChild(el('div', 'read', O.takeaway || ''));
    var t = el('table', 'nc'), h = '<thead><tr><th>Asset</th><th class="r">Bottom <span class="cap">vs normal</span></th><th class="r">Top <span class="cap">vs normal</span></th></tr></thead><tbody>';
    var cell = function (x, col) {
      if (!x) return '<td class="num cap">no tested signal</td>';
      var lift = x.est - x.base >= 0.10;
      return '<td class="num"><b' + (lift ? ' style="color:' + col + '"' : '') + '>' + Math.round(100 * x.est) + '%</b> <span class="cap">vs ' + Math.round(100 * x.base) + '%</span></td>';
    };
    (O.assets || []).forEach(function (a) { h += '<tr><td>' + a.name + '</td>' + cell(a.bottom, 'var(--ok)') + cell(a.top, 'var(--bad)') + '</tr>'; });
    t.innerHTML = h + '</tbody>'; var tw = el('div', 'tw'); tw.appendChild(t); c.appendChild(tw);
    var on = 0, near = 0, seen = {};
    (O.assets || []).forEach(function (x) { (x.signals || []).forEach(function (s) { var k = s.name.replace(/\(.*\)/, '').trim() + s.side; if (seen[k]) return; seen[k] = 1; if (s.status === 'on') on++; else if (s.status === 'near') near++; }); });
    if (on + near) c.appendChild(el('div', 'cap sigline', on + ' tested signal' + (on === 1 ? ' is' : 's are') + ' on and ' + near + ' near their trigger.'));
    var a = el('a', 'more', 'All odds and signals'); a.href = 'odds'; c.appendChild(a);
    return c;
  }

  function aheadCard(M) {
    var c = el('div', 'card');
    c.appendChild(lab('Next 14 days', 'US releases come out at 8:30 New York time (17:30 Dubai in winter). Expected: the Cleveland Fed nowcast for CPI and PCE (month over month). Fed meetings end with a statement at 14:00 New York time.'));
    var t0 = todayLocal(), lim = new Date(Date.now() + 14 * 864e5).toISOString().slice(0, 10), ev = [];
    var nc = {}; ((M.nowcast || {}).measures || []).forEach(function (m) { nc[m.key] = m; });
    var exp = function (a, b) { var x = nc[a] && nc[a].next, y = nc[b] && nc[b].next; return x ? 'Expected ' + p2(x.nowcast_m) + (y ? ', core ' + p2(y.nowcast_m) : '') + ' m/m (' + mon(x.month).split(' ')[0] + ' data)' : ''; };
    ((M.calendar || {}).releases || []).forEach(function (r) {
      if (!r.next || r.next < t0 || r.next > lim) return;
      var note = /^CPI/.test(r.name) ? exp('cpi', 'core_cpi') : /^PCE/.test(r.name) ? exp('pce', 'core_pce') : '';
      ev.push({d: r.next, name: r.name, note: note});
    });
    ((M.calendar || {}).meetings || []).forEach(function (m) { if (m.date >= t0 && m.date <= lim) ev.push({d: m.date, name: 'Fed decision', note: m.sep ? 'With new projections and dot plot' : ''}); });
    var RF = M.treasury && M.treasury.refunding;
    if (RF && RF.next >= t0 && RF.next <= lim) ev.push({d: RF.next, name: 'Treasury quarterly refunding', note: 'How much long debt comes next quarter'});
    ev.sort(function (a, b) { return a.d < b.d ? -1 : a.d > b.d ? 1 : 0; });
    var ul = el('ul', 'ahead');
    if (!ev.length) ul.appendChild(el('li', 'cap', 'No scheduled releases we track in the next 14 days.'));
    ev.forEach(function (e) {
      var li = el('li'); var dd = new Date(e.d + 'T12:00:00Z');
      li.appendChild(el('span', 'ad', e.d === t0 ? 'Today' : dd.toLocaleDateString('en-GB', {weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC'})));
      var b = el('span', 'an'); b.appendChild(el('b', null, e.name)); if (e.note) b.appendChild(el('div', 'cap', e.note)); li.appendChild(b); ul.appendChild(li);
    });
    c.appendChild(ul);
    return gloss(c);
  }

  // ---------- the five regime tiles at the top of the front page
  var cap1 = function (s) { return s ? s.charAt(0).toUpperCase() + s.slice(1) : ''; };
  var short = function (d) { return day(d).replace(/ 20\d\d$/, ''); };
  function tilesCard(M, by, L) {
    var P = L.pieces || {}, last = (L.changes || {}).last || {}, F = M.fed || {};
    var val = function (id) { return by[id] ? by[id].value : null; };
    var g = el('div', 'tiles');
    var tile = function (key, title, tone, label, value, sub, tip) {
      var t = el('div', 'tile t-' + tone);
      var h = el('div', 'tk', title); if (tip) h.appendChild(info(tip)); t.appendChild(h);
      t.appendChild(el('div', 'tl', label));
      if (value) { var v = el('div', 'tv'); v.innerHTML = value; t.appendChild(v); }
      if (sub) { var s = el('div', 'ts'); s.innerHTML = sub; t.appendChild(s); }
      var ch = key && last[key];
      if (ch && Date.now() - Date.parse(ch.date) < 31 * 864e5) t.appendChild(el('div', 'tc', 'Changed ' + short(ch.date) + ', was ' + ch.from));
      g.appendChild(gloss(t));
    };
    // inflation
    var core = val('core_pce'), c3 = val('core_pce_3m');
    tile('inflation', 'Inflation', {'Below target': 'ok', 'Near target': 'ok', 'Elevated': 'warn', 'High': 'bad'}[P.inflation] || 'neu',
      (P.inflation || 'n/a'),
      core != null ? 'Core PCE <b>' + num(core, 2) + '%</b>' + (P.inflation_dir ? ', ' + P.inflation_dir : '') : '',
      (c3 != null ? '3-month pace ' + num(c3, 1) + '% annualized' : '') + ' · target 2%',
      'Core PCE (the Fed\'s preferred measure) over 12 months. Below 2%: below target; 2 to 3%: near target; 3 to 5%: elevated; over 5%: high. Steady, rising or falling compares the last 3 months, annualized, with the 12-month rate.');
    // the Fed
    var tg = F.target, lm = F.last_move;
    tile('fed_move', 'The Fed', {cutting: 'ok', 'on hold': 'neu', hiking: 'warn'}[P.fed_move] || 'neu', cap1(P.fed_move || 'n/a'),
      tg ? 'Rate <b>' + num(tg[0], 2) + ' to ' + num(tg[1], 2) + '%</b>' : '',
      (P.policy ? 'Policy ' + P.policy : '') + (lm ? ' · last move ' + (lm.chg > 0 ? '+' : '−') + Math.round(Math.abs(lm.chg) * 100) + ' bp on ' + short(lm.date) : ''),
      'Hiking: a rate rise in the last 6 months; cutting: a cut in the last 3 months. Policy tight, neutral or loose compares the real policy rate with the Fed\'s own estimate of neutral.');
    // growth
    var ur = val('unrate'), pay = val('payrolls'), gn = val('gdpnow');
    tile('growth', 'Growth and jobs', {expanding: 'ok', slowing: 'warn', 'recession warning': 'bad'}[P.growth] || 'neu', cap1(P.growth || 'n/a'),
      ur != null ? 'Unemployment <b>' + num(ur, 1) + '%</b>' : '',
      (pay != null ? 'Jobs ' + sgn(pay, 0, 'k') + ' a month' : '') + (gn != null ? ' · GDP nowcast ' + num(gn, 1) + '%' : ''),
      'Jobs: payroll growth, 3-month average. GDP nowcast: the Atlanta Fed GDPNow estimate for this quarter, annualized. Slowing if jobs grow under 50k a month or GDPNow is under 1%; a recession warning if unemployment rises fast (the Sahm rule).');
    // stress
    var vix = P.vix, hy = val('hy');
    tile('stress', 'Market stress', P.stress ? 'bad' : vix != null && vix >= 20 ? 'warn' : 'ok', P.stress ? 'Stress' : vix != null && vix >= 20 ? 'Nervous' : 'Calm',
      vix != null ? 'VIX <b>' + num(vix, 1) + '</b>' : '',
      (hy != null ? 'High-yield spread ' + num(hy, 2) + '%' : '') + (P.stress ? '' : ' · no financial stress'),
      'Stress: the St. Louis Fed stress index above 1, the high-yield spread above 6% or the VIX at 30 or more. Nervous: the VIX between 20 and 30 with none of those. Calm: the VIX under 20.');
    // stocks
    var sp = ((M.ladder || {}).rows || []).filter(function (r) { return r.key === 'spx'; })[0], gl = ((M.ladder || {}).rows || []).filter(function (r) { return r.key === 'acwi'; })[0];
    var so = P.selloff || {}, dd = sp ? sp.dd : null;
    tile('fall', 'Stocks', dd == null ? 'neu' : dd > -5 ? 'ok' : dd > -10 ? 'neu' : dd > -20 ? 'warn' : 'bad',
      so.active ? so.label : dd != null && dd > -5 ? 'Near the high' : 'Pullback',
      dd != null ? 'S&amp;P 500 <b>' + num(dd, 1).replace('-', '−') + '%</b> from high' : '',
      (gl ? 'Global stocks ' + num(gl.dd, 1).replace('-', '−') + '%' : '') + (so.active ? '' : ' · a sell-off starts at −10%'),
      'The fall from the all-time closing high. A sell-off starts at a 10% fall; we then label it a panic, an inflation sell-off or an ordinary correction (Method tab on the Macro page).');
    return g;
  }

  // ---------- what's new: the latest inflation prints against the nowcast, today's releases, unusual moves, label changes
  function newsCard(M, L) {
    var c = el('div', 'card wide news'), X = M.cross, N = M.nowcast, ch = L.changes || {};
    c.appendChild(lab('What\'s new', 'Inflation: the latest CPI and PCE releases against the Cleveland Fed nowcast made just before them, month on month. Jobs: the latest jobs report and weekly jobless claims. Fed: the next decision, and where the 2-year yield sits against fed funds (more than 0.25 points either way counts as a lean). Hotter or cooler when the miss is bigger than the nowcast\'s average miss over 2 years; red means hotter, green cooler. Unusual moves: markets whose 1-month move is bigger than 90% of 1-month moves over the past 10 years. Changes: our regime labels against a week earlier.'));
    var ul = el('ul', 'nl');
    var add = function (k, h) { var li = el('li'); li.appendChild(el('span', 'nk', k)); var b = el('span', 'nb'); b.innerHTML = h; li.appendChild(b); ul.appendChild(li); };
    if (N && N.measures) {
      var by = {}; N.measures.forEach(function (m) { by[m.key] = m; });
      [['cpi', 'core_cpi', 'CPI'], ['pce', 'core_pce', 'PCE']].forEach(function (g) {
        var hm = by[g[0]], cm = by[g[1]]; if (!hm || !cm || !hm.history.length || !cm.history.length) return;
        var H = hm.history[hm.history.length - 1], C = cm.history[cm.history.length - 1];
        var sh = surp(H, 'm', typical(hm, 'm')), sc = surp(C, 'm', typical(cm, 'm'));
        var badge = function (s) { return s.word ? '<span class="pill ' + (s.word === 'hotter' ? 'p-bad' : s.word === 'cooler' ? 'p-ok' : 'p-neu') + '">' + cap1(s.word) + '</span>' : ''; };
        add(mon(H.month).split(' ')[0] + ' ' + g[2],
          '<span class="nn">Core <b>' + p2(C.actual_m) + '</b> vs ' + p2(C.nowcast_m) + ' expected ' + badge(sc) + '</span>' +
          '<span class="nn">Headline <b>' + p2(H.actual_m) + '</b> vs ' + p2(H.nowcast_m) + ' ' + badge(sh) + '</span>' +
          '<span class="cap">month on month · ' + num(H.actual_y, 1) + '% over a year · out ' + short(H.released) + '</span>');
      });
    }
    var I = {}; (M.indicators || []).forEach(function (i) { I[i.id] = i; });
    var ur = I.unrate, py = I.payrolls, cl = I.claims;
    if (ur && py) add(mon(ur.date.slice(0, 7)).split(' ')[0] + ' jobs',
      '<span class="nn">Unemployment <b>' + num(ur.value, 1) + '%</b> <span class="cap">from ' + num(ur.prev, 1) + '%</span></span>' +
      '<span class="nn">Jobs added <b>' + sgn(py.value, 0, 'k') + '</b> a month <span class="cap">3-month average, from ' + sgn(py.prev, 0, 'k') + '</span></span>' +
      (cl ? '<span class="nn">Jobless claims <b>' + num(cl.value, 0) + 'k</b> <span class="cap">4-week average, week of ' + short(cl.date) + '</span></span>' : ''));
    var nm = ((M.fed || {}).next_meetings || [])[0], mp = I.mkt_path;
    if (nm) {
      var dd = Math.round((Date.parse(nm.date + 'T19:00:00Z') - Date.now()) / 864e5);
      add('Next Fed decision', '<span class="nn"><b>' + short(nm.date) + '</b>' + (dd >= 0 ? ' <span class="cap">in ' + dd + ' day' + (dd === 1 ? '' : 's') + (nm.sep ? ', with new projections' : '') + '</span>' : '') + '</span>' +
        (mp ? '<span class="nn">Markets lean toward <b>' + (mp.value > 0.25 ? 'hikes' : mp.value < -0.25 ? 'cuts' : 'no change') + '</b> <span class="cap">2-year yield ' + num(Math.abs(mp.value), 2) + ' points ' + (mp.value >= 0 ? 'above' : 'below') + ' fed funds</span></span>' : ''));
    }
    var t0 = todayLocal(), today = ((M.calendar || {}).releases || []).filter(function (r) { return r.next === t0; }).map(function (r) { return r.name; });
    ((M.calendar || {}).meetings || []).forEach(function (m) { if (m.date === t0) today.push('Fed decision'); });
    if (today.length) add('Out today', today.join(' · ') + ' <span class="cap">8:30 New York, 17:30 Dubai</span>');
    var odd = ((X || {}).rows || []).filter(function (r) { return r.m1_rank != null && r.m1_rank <= UNUSUAL; }).sort(function (a, b) { return a.m1_rank - b.m1_rank; });
    if (odd.length) add('Unusual moves', odd.map(function (r) { return '<span class="nn">' + r.name + ' <b class="' + toneCls(r, r.m1) + '">' + crossChg(r, r.m1) + '</b> in a month <span class="cap">(bigger than ' + Math.round(100 * (1 - r.m1_rank)) + '% of months over 10 years)</span></span>'; }).join(''));
    if (ch.since && ch.items.length) add('Changes this week', ch.items.map(function (x) { return '<span class="nn">' + x.what + ': ' + x.from + ' → <b>' + x.to + '</b></span>'; }).join(''));
    c.appendChild(ul);
    return gloss(c);
  }

  // the macro indicators shown on the front page, chosen for a general reader: inflation, the Fed, jobs, money, real rates, stocks in gold
  var FRONT = ['core_pce', 'cpi', 'fwd5y5', 'mkt_path', 'unrate', 'payrolls', 'real10', 'term_premium', 'm2', 'net_liq', 'interest_receipts', 'spx_gold'];
  function frontPage(M, O, by, L) {
    var Q = $('panels');
    Q.appendChild(tilesCard(M, by, L));
    Q.appendChild(newsCard(M, L));
    var g1 = el('div', 'grid mk2'); Q.appendChild(g1);
    if (M.cross && M.cross.rows && M.cross.rows.length) g1.appendChild(crossCard(M.cross, true));
    if (O) g1.appendChild(oddsCard(O));
    var go = function (g, id) { location.href = 'macro#' + g + '/' + id; };
    var h1 = el('h2', null, 'The macro picture'); h1.appendChild(info('The readings that best describe the economic regime: inflation and what markets expect of it, the Fed and jobs, real rates and the term premium, money and liquidity, the cost of the debt, and stocks measured in gold. Tap a card to open it with the rest of its section on the Macro page.')); Q.appendChild(h1);
    if (M.regime) { var gr = el('div', 'grid'); gr.appendChild(regimeChart(M.regime, {range: '50', h: 240})); Q.appendChild(gr); }
    var kg = el('div', 'grid mini-grid'); kg.style.marginTop = '12px'; Q.appendChild(kg);
    FRONT.forEach(function (id) { if (by[id]) kg.appendChild(miniCard(by[id], go)); });
    var g3 = el('div', 'grid ahead2'); Q.appendChild(g3);
    g3.appendChild(aheadCard(M));
    if (M.nowcast && M.nowcast.measures) g3.appendChild(nextCard(M.nowcast));
    var mv = M.indicators.filter(function (i) { return FRONT.indexOf(i.id) < 0 && !HIDE[i.id] && !NOMOVE[i.id]; }).map(function (i) { return {i: i, z: surprise(i)}; })
      .filter(function (x) { return x.z && x.z.rank <= 0.1; }).sort(function (a, b) { return a.z.rank - b.z.rank || Math.abs(b.z.z) - Math.abs(a.z.z); }).slice(0, 4);
    if (mv.length) {
      var h2 = el('h2', null, 'Biggest moves in the macro data'); h2.appendChild(info('Other indicators whose change over the past year, up or down, is bigger than 90% of their own 1-year changes since the year shown. Ranked by how rare the move is.')); Q.appendChild(h2);
      var mg = el('div', 'grid mini-grid'); Q.appendChild(mg);
      mv.forEach(function (x) { mg.appendChild(miniCard(x.i, go, '1-year move bigger than ' + Math.round(100 * (1 - x.z.rank)) + '% of those since ' + x.z.since)); });
    }
    var more = el('p', 'cap'); more.innerHTML = 'More: the <a href="macro">Macro page</a> has about 80 indicators by theme, the <a href="odds">Odds page</a> every tested signal, and the <a href="evidence">Evidence page</a> how each one was tested.'; Q.appendChild(more);
  }


  // ---------- page
  var KEY = ['core_pce', 'cpi', 'fwd5y5', 'unrate', 'mkt_path', 'm2', 'net_liq', 'hy', 'real10', 'interest_receipts', 'spx_gold', 'gold'];
  var SHORT = {inflation: 'Inflation', fed: 'The Fed', treasury: 'Treasury', money: 'Money and credit', debt: 'Debt and repression', scarce: 'Scarce assets', global: 'Dollar and global', playbook: 'Playbook'};

  fetch('data/macro.json', {cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (M) {
    var by = {}; M.indicators.forEach(function (i) { by[i.id] = i; });
    var L = M.look || {pieces: {}, insights: []}, P = L.pieces || {};
    if (M.rules && M.rules.inflation_bands) BANDS = M.rules.inflation_bands;
    $('headline').textContent = L.headline || ''; gloss($('headline'));
    var t = new Date(M.generated_at), cnt = function (f) { return M.indicators.filter(f).length; };
    var fails = cnt(function (i) { return i.status === 'carried' || i.status === 'failed'; }), old = cnt(function (i) { return i.status === 'stale'; }), flg = cnt(function (i) { return i.checks && i.checks.length; });
    $('fresh').innerHTML = 'Updated ' + t.toLocaleString('en-GB', {day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZoneName: 'short'}) + ', twice a day · ' + (M.indicators.length - fails - old - flg) + ' of ' + M.indicators.length + ' indicators pass our data checks' + (fails ? ' · ' + fails + ' carried forward' : '') + (old ? ' · ' + old + ' older than usual' : '') + (flg ? ' · ' + flg + ' flagged' : '') + ' · <a href="macro#method">how we check</a>';

    if (document.body.dataset.page === 'today') {
      fetch('data/latest.json', {cache: 'no-store'}).then(function (r) { return r.json(); }).catch(function () { return null; }).then(function (O) { frontPage(M, O, by, L); });
      return;
    }
    var tabs = $('tabs'), panels = $('panels'), PAN = {};
    function addTab(k, name) {
      var b = el('button', null, name); b.type = 'button'; b.dataset.k = k; b.setAttribute('role', 'tab'); tabs.appendChild(b);
      var p = el('section', 'panel'); p.id = 't-' + k; p.hidden = true; panels.appendChild(p); PAN[k] = p;
      b.addEventListener('click', function () { open(k); });
      return p;
    }
    function open(k, target) {
      if (!PAN[k]) k = 'inflation';
      hide();
      [].forEach.call(tabs.children, function (b) { var on = b.dataset.k === k; b.classList.toggle('on', on); b.setAttribute('aria-selected', on); if (on && b.scrollIntoView) b.scrollIntoView({block: 'nearest', inline: 'nearest'}); });
      Object.keys(PAN).forEach(function (x) { PAN[x].hidden = x !== k; });
      try { history.replaceState(null, '', '#' + k); } catch (e) {}
      if (target) { var e2 = $(target); if (e2) { e2.scrollIntoView({block: 'center'}); e2.classList.remove('flash'); void e2.offsetWidth; e2.classList.add('flash'); } }
      else if (tabs.getBoundingClientRect().top < 0) tabs.scrollIntoView();
    }

    // one tab per section
    Object.keys(M.groups).forEach(function (g) {
      var p = addTab(g, SHORT[g] || M.groups[g]);
      p.appendChild(el('h2', 'ptitle', M.groups[g]));
      var grid = el('div', 'grid'); p.appendChild(grid);
      if (g === 'inflation' && M.regime) grid.appendChild(regimeChart(M.regime, {range: 'all'}));
      if (g === 'inflation' && M.nowcast && M.nowcast.measures) { grid.appendChild(nextCard(M.nowcast, true)); grid.appendChild(recordCard(M.nowcast)); }
      if (g === 'fed' && M.fed && M.fed.sep) grid.appendChild(dotPlot(M.fed));
      if (g === 'fed' && M.fed) { grid.appendChild(fedCard(M.fed, M.calendar)); grid.appendChild(curveCard(M.fed)); }
      if (g === 'fed' && M.statement) grid.appendChild(statementCard(M.statement));
      if (g === 'fed' && M.feeds) grid.appendChild(feedCard(M.feeds));
      if (g === 'playbook' && M.ladder) grid.appendChild(ladderCard(M.ladder, L));
      if (g === 'treasury' && M.treasury) {
        grid.appendChild(refundingCard(M.treasury));
        if (M.treasury.buybacks && M.treasury.buybacks.recent.length) grid.appendChild(buybacksCard(M.treasury));
        if (M.treasury.auctions && M.treasury.auctions.latest.length) grid.appendChild(auctionsCard(M.treasury));
      }
      var order = {A: 0, B: 1, C: 2};
      M.indicators.filter(function (i) { return i.group === g && !HIDE[i.id]; }).sort(function (a, b) { return order[a.pri] - order[b.pri]; }).forEach(function (i) { grid.appendChild(indCard(i)); });
      if (g === 'scarce' && M.trend) grid.appendChild(gloss(tableCard('Trend scoreboard: above or below the 40-week average', ['Asset', 'Trend', 'vs average', 'Weeks'],
        M.trend.rows.map(function (r) { return [r.name, '<span class="' + (r.up ? 'up' : 'dn') + '">' + (r.up ? 'Up' : 'Down') + '</span>', pc(r.pct), r.weeks]; }),
        M.trend.up + ' of ' + M.trend.n + ' in an uptrend. Weeks: how long the current trend has lasted. Weekly closes from Twelve Data, FMP and FRED.', true)));
      if (g === 'global' && M.world) grid.appendChild(tableCard('Central bank policy rates', ['Country', 'Rate', '12-month change', 'As of'],
        M.world.rows.map(function (r) { return [r.name, num(r.rate, 2) + '%', r.chg_12m == null ? '' : '<span class="' + (r.chg_12m > 0 ? 'up' : r.chg_12m < 0 ? 'dn' : '') + '">' + (r.chg_12m >= 0 ? '+' : '−') + num(Math.abs(r.chg_12m), 2) + '</span>', r.as_of]; }),
        M.world.cutting + ' cut over the year, ' + M.world.hiking + ' raised, ' + M.world.holding + ' held. Source: BIS central bank policy rates, end of month.', true));
      if (g === 'global' && M.fx) grid.appendChild(tableCard('Currencies, 12-month change', ['Currency', 'vs US dollar', 'vs gold'],
        M.fx.rows.map(function (r) { return [r.name, pc(r.vs_usd_1y), pc(r.vs_gold_1y)]; }), 'Each currency\'s change against the dollar and against gold. Twelve Data.', true));
      if (g === 'playbook' && M.units) grid.appendChild(tableCard('Results in two units: dollars and gold', ['Asset', '1 yr $', '1 yr gold', '5 yr $', '5 yr gold', '10 yr $', '10 yr gold'],
        M.units.rows.map(function (r) { return [r.name, pc(r.usd_1), pc(r.gold_1), pc(r.usd_5), pc(r.gold_5), pc(r.usd_10), pc(r.gold_10)]; }),
        'Price returns, without dividends. We report results in dollars and in gold against a global benchmark.', true));
    });

    // Method
    var Mt = addTab('method', 'Method');
    Mt.appendChild(el('h2', 'ptitle', 'How the labels are set'));
    var mc = el('div', 'card'); mc.appendChild(el('p', 'cap', 'These rules were written before the page was built and are applied mechanically. They describe the current regime; they are not tested signals and do not change the odds. Each card has a priority: A is central to the STE Foundations thesis, B is useful context, C is background.'));
    var dl = el('dl', 'rules'); mc.appendChild(dl); Mt.appendChild(mc);
    var R = M.rules, add = function (k, v) { dl.appendChild(el('dt', null, k)); dl.appendChild(el('dd', null, v)); };
    add('Regime', R.state); add('Inflation level', R.inflation_bands.map(function (b) { return b[2] + ': ' + (b[0] == null ? 'under ' + b[1] : b[1] == null ? b[0] + ' or more' : b[0] + ' to ' + b[1]) + '%'; }).join(' · ') + ' (core PCE, 12 months). Charts of inflation rates are shaded with the same bands.');
    add('Inflation direction', R.inflation_direction); add('Policy stance', R.policy_stance); add('Growth', R.growth); add('Financial stress', R.stress);
    add('Sell-off type', R.selloff); add('Buying steps', 'STE adds to stocks in four equal steps, at falls of ' + R.ladder.map(function (x) { return x[0] + '%'; }).join(', ') + ' from the high (STE Foundations, part 4).'); add('Taylor rule', R.taylor);
    add('Stocks and bonds', R.stock_bond || '');
    add('Signals on the front page', 'Only signals from the odds engine that passed our tests, with their grade. See the Evidence page.');
    add('Biggest moves', 'On the front page: indicators whose 1-year change, up or down, is bigger than 90% of their own 1-year changes over the period on their chart (shown on each card), largest first.');

    Mt.appendChild(el('h2', 'ptitle', 'How the data is checked'));
    var qc = el('div', 'card'); var qd = el('dl', 'rules'); qc.appendChild(qd); Mt.appendChild(qc);
    var q = function (k, v) { qd.appendChild(el('dt', null, k)); qd.appendChild(el('dd', null, v)); };
    q('When', 'Every indicator is fetched again twice a day, at 06:37 and 18:37 Dubai time, straight from the publisher (FRED, the Fed, the Treasury, the Cleveland Fed and others listed on each card). Releases come out monthly, weekly or daily, so a value only changes when its publisher posts a new one.');
    q('Freshness', 'Each reading is marked "older than usual" when its latest date is further back than its schedule allows: 10 days for daily data, 16 for weekly, 75 for monthly and 200 for quarterly, plus the normal publishing lag.');
    q('Failures', 'If a source fails, the last good value is kept and marked "carried". Nothing is ever estimated or filled in.');
    q('Sudden jumps', 'Each new value is compared with the series\' own history. A change more than 1.5 times the largest change in its history, or a value far outside its historical range, is flagged on the card and kept out of the biggest moves until it is checked.');
    q('Labels', 'The regime labels and the colours of the tiles come from the written rules above, never from judgement on the day.');
    var bad = M.indicators.filter(function (i) { return i.status !== 'ok' || (i.checks && i.checks.length); });
    q('Today', bad.length ? bad.map(function (i) { return i.name + ': ' + (i.checks && i.checks.length ? CHECKMSG : STATUS[i.status]) + ' (latest ' + period(i.date, i.freq) + ')'; }).join(' · ') : 'Every indicator is fresh and passed the checks.');

    var hs = (location.hash || '').slice(1).split('/');
    open(hs[0] || 'inflation', hs[1]);
  }).catch(function (e) { $('headline').textContent = 'Data failed to load. Try again in a minute.'; $('headline').className = 'lede err'; console.error(e); });
})();
