(function () {
  var $ = function (id) { return document.getElementById(id); };
  var el = function (tag, cls, txt) { var e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
  var SVG = 'http://www.w3.org/2000/svg';
  var s = function (tag, attrs) { var e = document.createElementNS(SVG, tag); for (var k in attrs) e.setAttribute(k, attrs[k]); return e; };
  var day = function (d) { return d ? new Date(d.slice(0, 10) + 'T12:00:00Z').toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC'}) : ''; };
  var period = function (d, f) {
    if (!d) return '';
    var t = new Date(d.slice(0, 10) + (d.length === 7 ? '-01' : '') + 'T12:00:00Z');
    if (f === 'm') return t.toLocaleDateString('en-US', {month: 'short', year: 'numeric', timeZone: 'UTC'});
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
  var ABS = {vix: 1, payrolls: 1, fed_bs: 1, discount: 1, homes_gold: 1};
  function chg(i, ref) {
    if (i.value == null || ref == null) return null;
    if (ABS[i.id] || ref <= 0 || i.value <= 0) {
      var a = i.value - ref; if (Math.abs(a) < Math.pow(10, -(i.dec || 0)) / 2) return 'unchanged';
      return (a >= 0 ? '+' : '−') + fmt(Math.abs(a), i.unit === '%' ? 'pts' : i.unit, i.dec) + (i.unit === '%' ? ' pts' : '');
    }
    if (i.unit === '%' || i.unit === 'pts' || i.unit === 'index' && Math.abs(ref) < 20) { var d = i.value - ref; if (Math.abs(d) < Math.pow(10, -Math.min(2, Math.max(1, i.dec))) / 2) return 'unchanged'; return (d >= 0 ? '+' : '−') + num(Math.abs(d), Math.min(2, Math.max(1, i.dec))) + ' pts'; }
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
    ['Taylor', /\bTaylor rule\b/, 'A formula (John Taylor, 1993) for where the policy rate would be, given inflation and slack in the economy. Our version is in the notes at the foot of the page.'],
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
    ['40w', /\b40-week average\b/, 'The average of the last 40 weekly closes, a common trend line. Above it means an uptrend.'],
    ['Stablecoin', /\b[Ss]tablecoins?\b/, 'Crypto tokens pegged to the dollar, mostly backed by T-bills, which makes their issuers big buyers of short-term US debt.'],
    ['NFCI', /\bFinancial conditions\b/, 'Chicago Fed index of credit, risk and leverage. Zero is average; above zero is tighter than usual.'],
    ['STLFSI', /\bFinancial stress\b/, 'St. Louis Fed index built from 18 rates and spreads. Zero is normal; above 1 is clear stress.'],
    ['GPR', /\bGeopolitical risk\b/, 'Caldara and Iacoviello index that counts newspaper articles about wars, terrorism and tensions between countries.'],
    ['Refunding', /\b[Rr]efunding\b/, 'The Treasury\'s quarterly announcement of how much it will borrow over the next three months and in which maturities.'],
    ['TGA', /\bTGA\b/, 'Treasury General Account: the government\'s checking account at the Fed. Money parked there is out of the banking system.'],
    ['Bid-to-cover', /\b[Bb]id-to-cover\b/, 'Dollars bid at a Treasury auction for each dollar sold. Higher means stronger demand.'],
    ['Regime', /\b[Rr]egime\b/, 'The label our rules give to inflation, the Fed, growth and stress right now. The rules are in the notes at the foot of the page.']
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
  // Title Case for every title (Al): small words stay lower case unless first or after a colon; words with capitals keep them
  var SMALL = /^(a|an|the|and|or|but|nor|of|in|on|at|to|for|by|from|with|as|vs|per|via)$/;
  function tc(t) { return String(t).split(' ').map(function (w, i, a) { if (!w || /[A-Z]/.test(w)) return w; if (i && !/:$/.test(a[i - 1]) && SMALL.test(w)) return w; return w.charAt(0).toUpperCase() + w.slice(1); }).join(' '); }
  function lab(title, tip) { var d = el('div', 'lab', tc(title)); if (tip) d.appendChild(info(tip)); return d; }

  // ---------- inflation bands (the same rule as the regime label)
  var BANDS = [[null, 2, 'Below target'], [2, 3, 'Near target'], [3, 5, 'Elevated'], [5, null, 'High']];
  var BCOL = {'Below target': 'var(--chart-2)', 'Near target': 'var(--positive)', 'Elevated': 'var(--chart-4)', 'High': 'var(--danger)'};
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
        if (runBand) { var x0 = x(pts[runStart][0]), x1 = k < pts.length ? x(pts[k][0]) : endX; svg.appendChild(s('rect', {x: x0.toFixed(1), y: top, width: Math.max(0.5, x1 - x0).toFixed(1), height: h, fill: BCOL[runBand], 'fill-opacity': 0.14})); }
        runStart = k; runBand = b;
      }
    }
  }

  // the 5-year line beside each row's number
  function spark(rows) {
    var W = 300, H = 40, svg = s('svg', {viewBox: '0 0 ' + W + ' ' + H, class: 'spark', preserveAspectRatio: 'none', 'aria-hidden': 'true'});
    rows = (rows || []).filter(function (r) { return r[1] != null; });
    if (rows.length < 2) return svg;
    var t1 = Date.parse(rows[rows.length - 1][0]); rows = rows.filter(function (r) { return Date.parse(r[0]) >= t1 - 5 * 365.25 * 864e5; });
    var v = rows.map(function (r) { return r[1]; }), lo = Math.min.apply(null, v), hi = Math.max.apply(null, v), t0 = Date.parse(rows[0][0]);
    svg.appendChild(s('path', {d: rows.map(function (r, k) { return (k ? 'L' : 'M') + (2 + (Date.parse(r[0]) - t0) / ((t1 - t0) || 1) * (W - 4)).toFixed(1) + ',' + (3 + (hi - r[1]) / ((hi - lo) || 1) * (H - 6)).toFixed(1); }).join(''), fill: 'none', stroke: 'var(--chart-1)', 'stroke-width': 2, 'stroke-linejoin': 'round', 'vector-effect': 'non-scaling-stroke'}));
    return svg;
  }

  var REF = {core_pce: 2, core_pce_3m: 2, pce: 2, cpi: 2, core_cpi: 2, median_cpi: 2, trim_pce: 2, be5: 2, fwd5y5: 2, sticky: 2, openings: 1, sahm: 0.5, stlfsi: 1, nfci: 0, interest_defense: 1};
  // inflation rates whose charts are shaded by the same bands as the regime label
  var INF = {cpi: 1, core_pce: 1, core_pce_3m: 1, pce: 1, core_cpi: 1, median_cpi: 1, trim_pce: 1, sticky: 1, shelter: 1, supercore: 1, be5: 1, fwd5y5: 1, mich: 1, expinf1: 1, expinf10: 1};
  var STATUS = {ok: '', stale: 'older than usual', carried: 'source failed, last value carried', failed: 'no data yet'};
  var CHECKMSG = 'flagged by our data check, being verified';

  // "BLS via FRED (CPIAUCSL)" shows as "BLS via FRED"; the series codes stay in the link's title.
  function srcLabel(t) {
    t = String(t || '').split(';')[0].replace(/\s*\([^)]*\)/g, '').trim();
    return /^Calculated/.test(t) ? 'Calculated from FRED' : t;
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
    box.appendChild(chips);
    var lastYear = +R.cpi[R.cpi.length - 1][0].slice(0, 4);
    var m2 = el('span'); var mi = el('i', 'sw'); mi.style.background = 'var(--chart-8)'; m2.appendChild(mi); m2.appendChild(document.createTextNode('Money supply (M2) shrank'));
    var lc = el('span'); var li = el('i'); li.style.background = 'var(--chart-2)'; lc.appendChild(li); lc.appendChild(document.createTextNode('CPI'));
    var lp = el('span'); var lpi = el('i'); lpi.style.background = 'var(--chart-1)'; lp.appendChild(lpi); lp.appendChild(document.createTextNode('Core PCE'));
    box.appendChild(gloss(bandLegend([lp, lc, m2])));
    box.appendChild(holder); box.appendChild(read);
    var pceAt = {}; R.core_pce.forEach(function (p) { pceAt[p[0]] = p[1]; });
    function draw(key) {
      [].forEach.call(chips.children, function (b) { b.classList.toggle('on', b.dataset.k === key); });
      var from = key === 'all' ? '1914-01' : (lastYear - (+key)) + R.cpi[R.cpi.length - 1][0].slice(4);
      var pts = R.cpi.filter(function (p) { return p[0] >= from; }), pce = R.core_pce.filter(function (p) { return p[0] >= from; });
      var narrow = innerWidth < 700, W = narrow ? 400 : 1000, H = narrow ? 250 : (opt.h || 300), m = {t: 16, r: narrow ? 34 : 48, b: 28, l: 0};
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
        svg.appendChild(s('rect', {x: xa, y: 2, width: Math.max(3, xb - xa), height: 8, fill: 'var(--chart-8)', rx: 2}));
      });
      for (var g = Math.ceil(lo / step) * step; g <= hi; g += step) {
        svg.appendChild(s('line', {x1: m.l, x2: W, y1: y(g), y2: y(g), stroke: g === 0 ? 'var(--chart-baseline)' : 'var(--chart-grid)', 'stroke-width': g === 0 ? 1.5 : 1}));
        if (y(g) - 5 > 10) { var tx = s('text', {x: W, y: y(g) - 5, 'text-anchor': 'end', class: 'val'}); tx.textContent = g + '%'; svg.appendChild(tx); }
      }
      var span = lastYear - +pts[0][0].slice(0, 4), ys = span > 60 ? (narrow ? 20 : 10) : span > 20 ? (narrow ? 10 : 5) : (narrow ? 2 : 1);
      for (var yr = Math.ceil(+pts[0][0].slice(0, 4) / ys) * ys; yr <= lastYear; yr += ys) { if (yr + '-01' < pts[0][0]) continue; var xy = x(yr + '-01'); if (xy < 16 || xy > W - 16) continue; svg.appendChild(s('line', {x1: xy, x2: xy, y1: H - m.b, y2: H - m.b + 5, stroke: 'var(--chart-baseline)'})); var tx2 = s('text', {x: xy, y: H - 6, 'text-anchor': 'middle', class: 'yr'}); tx2.textContent = yr; svg.appendChild(tx2); }
      svg.appendChild(s('line', {x1: m.l, x2: W, y1: H - m.b, y2: H - m.b, stroke: 'var(--chart-baseline)', 'stroke-width': 1.5}));
      var line = function (arr, stroke, w) { var d = ''; arr.forEach(function (p) { d += (d ? 'L' : 'M') + x(p[0]).toFixed(1) + ',' + y(p[1]).toFixed(1); }); svg.appendChild(s('path', {d: d, fill: 'none', stroke: stroke, 'stroke-width': w, 'stroke-linejoin': 'round'})); };
      line(pts, 'var(--chart-2)', key === 'all' ? 1.5 : narrow ? 2 : 2.5);
      line(pce, 'var(--chart-1)', key === 'all' ? 2 : narrow ? 2.5 : 3);
      var cur = s('line', {y1: m.t, y2: H - m.b, stroke: 'var(--chart-baseline)', 'stroke-width': 1, 'stroke-dasharray': '3 3', visibility: 'hidden'}); svg.appendChild(cur);
      var dot = s('circle', {r: 4.5, fill: 'var(--chart-2)', stroke: 'var(--chart-dot-ring)', 'stroke-width': 2}); svg.appendChild(dot);
      var dot2 = s('circle', {r: 4.5, fill: 'var(--chart-1)', stroke: 'var(--chart-dot-ring)', 'stroke-width': 2}); svg.appendChild(dot2);
      function at(k) {
        var p = pts[k]; dot.setAttribute('cx', x(p[0])); dot.setAttribute('cy', y(p[1]));
        cur.setAttribute('x1', x(p[0])); cur.setAttribute('x2', x(p[0]));
        var c = pceAt[p[0]];
        dot2.setAttribute('visibility', c != null ? 'visible' : 'hidden'); if (c != null) { dot2.setAttribute('cx', x(p[0])); dot2.setAttribute('cy', y(c)); }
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
    var years = S.years, W = 1000, H = 300, m = {t: 14, r: 48, b: 30, l: 0};
    var all = []; years.forEach(function (yv) { (S.dots[yv] || []).forEach(function (d) { all.push(d[0]); }); });
    if (F.mid != null) all.push(F.mid);
    var lo = Math.floor(Math.min.apply(null, all) * 2) / 2 - 0.25, hi = Math.ceil(Math.max.apply(null, all) * 2) / 2 + 0.25;
    var cw = (W - m.l - m.r) / years.length;
    var y = function (v) { return m.t + (hi - v) / (hi - lo) * (H - m.t - m.b); };
    var svg = s('svg', {viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': 'FOMC dot plot'});
    for (var g = Math.ceil(lo * 2) / 2; g <= hi; g += 0.5) {
      svg.appendChild(s('line', {x1: m.l, x2: W, y1: y(g), y2: y(g), stroke: 'var(--chart-grid)'}));
      var tx = s('text', {x: W, y: y(g) - 5, 'text-anchor': 'end', class: 'val'}); tx.textContent = g.toFixed(1) + '%'; svg.appendChild(tx);
    }
    if (F.mid != null) {
      svg.appendChild(s('line', {x1: m.l, x2: W - m.r, y1: y(F.mid), y2: y(F.mid), stroke: 'var(--muted)', 'stroke-dasharray': '5 4'}));
      var tt = s('text', {x: m.l + 4, y: y(F.mid) - 5}); tt.textContent = 'Today: ' + F.target[0].toFixed(2) + ' to ' + F.target[1].toFixed(2) + '%'; svg.appendChild(tt);
    }
    svg.appendChild(s('line', {x1: m.l, x2: W, y1: H - m.b, y2: H - m.b, stroke: 'var(--chart-baseline)', 'stroke-width': 1.5}));
    var med = (S.medians['Federal funds rate'] || {}).now || [], pmed = (S.medians['Federal funds rate'] || {}).prev || [];
    years.forEach(function (yv, k) {
      var cx = m.l + cw * (k + 0.5);
      var tx = s('text', {x: cx, y: H - 8, 'text-anchor': 'middle', class: 'yr'}); tx.textContent = yv; svg.appendChild(tx);
      (S.dots[yv] || []).forEach(function (d) {
        for (var j = 0; j < d[1]; j++) svg.appendChild(s('circle', {cx: cx + (j - (d[1] - 1) / 2) * 11, cy: y(d[0]), r: 4.5, fill: 'var(--chart-1)'}));
        var hit = s('rect', {x: cx - Math.max(14, d[1] * 5.5 + 6), y: y(d[0]) - 9, width: 2 * Math.max(14, d[1] * 5.5 + 6), height: 18, fill: 'transparent', class: 'hit', tabindex: 0});
        hit.dataset.tip = yv + ': ' + d[1] + (d[1] === 1 ? ' official expects ' : ' officials expect ') + num(d[0], 3) + '% at year end'; svg.appendChild(hit);
      });
      if (med[k] != null) { var yy = y(+med[k]); svg.appendChild(s('line', {x1: cx - cw * 0.42, x2: cx + cw * 0.42, y1: yy, y2: yy, stroke: 'var(--chart-baseline)', 'stroke-width': 3})); }
      if (pmed[k] != null) { var yp = y(+pmed[k]); svg.appendChild(s('line', {x1: cx - cw * 0.42, x2: cx + cw * 0.42, y1: yp, y2: yp, stroke: 'var(--chart-4)', 'stroke-width': 2.5, 'stroke-dasharray': '6 4'})); }
    });
    box.appendChild(svg);
    var lg = el('div', 'legend');
    lg.innerHTML = '<span><i style="background:var(--chart-1);height:9px;width:9px;border-radius:50%"></i>One official</span><span><i style="background:var(--chart-baseline)"></i>Median, ' + day(S.date) + '</span>' + (P ? '<span><i style="background:var(--chart-4)"></i>Median, ' + day(P.date) + '</span>' : '') + '<span><a href="' + S.url + '" target="_blank" rel="noopener">Fed projection tables</a></span>';
    box.insertBefore(lg, svg);
    var tw = el('div', 'tw'); var t = el('table', 'ste-table'); var th = '<thead><tr><th>Median (previous)</th>' + years.map(function (y) { return '<th>' + y + '</th>'; }).join('') + '</tr></thead><tbody>';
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
    var t = el('table', 'ste-table'), h = '<thead><tr><th>Maturity</th><th>Yield</th><th>vs today\'s rate</th></tr></thead><tbody>';
    keys.forEach(function (k) { var d = Y[k].value - F.mid; h += '<tr><td>' + k + '</td><td>' + Y[k].value.toFixed(2) + '%</td><td class="' + (d > 0.05 ? 'up' : d < -0.05 ? 'dn' : '') + '">' + (d >= 0 ? '+' : '−') + Math.abs(d).toFixed(2) + '</td></tr>'; });
    t.innerHTML = h + '</tbody>'; c.appendChild(t);
    return c;
  }

  function fedCard(F, CAL) {
    var c = el('div', 'card');
    c.appendChild(lab('Fed policy and calendar', 'US data releases come out at 8:30 AM New York time (1:30 PM UTC in winter).'));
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
    var tw = el('div', 'tw'), t = el('table', 'nc ste-table');
    var h = '<thead><tr><th>Measure</th><th class="desk">Month</th><th class="desk">Release</th><th class="r">Expected<br>m/m</th><th class="r">Expected<br>y/y</th><th class="r">Last<br>m/m</th><th class="r desk">Last<br>y/y</th></tr></thead><tbody>';
    N.measures.forEach(function (m) {
      var n = m.next, last = m.history[m.history.length - 1] || {};
      h += '<tr><td><b>' + m.name + '</b><div class="cap mob">' + (n ? mon(n.month).split(' ')[0] + ' data, ' + (n.release === todayLocal() ? 'out today' : n.release ? 'out ' + day(n.release).replace(/,? 20\d\d$/, '') : 'date not posted') : '') + '</div></td><td class="desk">' + (n ? mon(n.month) : '') + '</td><td class="desk">' + (n ? relDay(n.release) : 'n/a') + '</td><td class="num">' + (n ? p2(n.nowcast_m) : '') + '</td><td class="num">' + (n ? p2(n.nowcast_y) : '') + '</td><td class="num">' + p2(last.actual_m) + (last.month ? ' <span class="cap desk">' + mon(last.month).split(' ')[0] + '</span>' : '') + '</td><td class="num desk">' + p2(last.actual_y) + '</td></tr>';
    });
    t.innerHTML = h + '</tbody>'; tw.appendChild(t); c.appendChild(tw);
    var a = el('a', 'meta', 'Cleveland Fed inflation nowcasting'); a.href = NCURL; a.target = '_blank'; a.rel = 'noopener'; c.appendChild(a);
    return gloss(c);
  }
  function recordCard(N) {
    var c = el('div', 'card wide');
    c.appendChild(lab('Inflation prints vs the nowcast', 'Expected: the Cleveland Fed nowcast on the day before the release. Actual: the reading as first published. Surprise: actual minus expected, in percentage points. We call a print hotter or cooler than expected when the surprise is bigger than the nowcast\'s average miss for that measure over the last 2 years; otherwise it is in line. Hotter is shown in red.'));
    var chips = el('div', 'chips sm'), body = el('div');
    c.appendChild(chips); c.appendChild(body);
    var by = {}; N.measures.forEach(function (m) { by[m.key] = m; });
    function draw(u) {
      [].forEach.call(chips.children, function (b) { b.classList.toggle('on', b.dataset.k === u); });
      body.innerHTML = '';
      var wrap = el('div', 'pair');
      ['cpi', 'core_cpi', 'pce', 'core_pce'].forEach(function (k) {
        var m = by[k]; if (!m) return;
        var typ = typical(m, u), box = el('div');
        box.appendChild(el('div', 'sub', m.name));
        var tw = el('div', 'tw'), t = el('table', 'nc ste-table');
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
    var tw = el('div', 'tw'), t = el('table', 'ste-table');
    t.innerHTML = '<thead><tr>' + head.map(function (h) { return '<th>' + h + '</th>'; }).join('') + '</tr></thead><tbody>' + rows.map(function (r) { return '<tr>' + r.map(function (x) { return '<td>' + x + '</td>'; }).join('') + '</tr>'; }).join('') + '</tbody>';
    tw.appendChild(t); c.appendChild(tw);
    return c;
  }
  var pc = function (v) { return v == null ? '' : '<span class="' + (v > 0 ? 'up' : v < 0 ? 'dn' : '') + '">' + (v >= 0 ? '+' : '−') + num(Math.abs(v), 1) + '%</span>'; };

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
    if (T.buybacks) add('<b>Buybacks since ' + day(T.buybacks.since).replace(/,? 20\d\d$/, '') + ':</b> $' + num(T.buybacks.since_refunding_bn, 1) + ' billion accepted');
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
    var tw = el('div', 'tw'), t = el('table', 'nc ste-table');
    var h = '<thead><tr><th>Maturity</th><th class="desk">Date</th><th class="r desk">Size</th><th class="r">Bid-to-cover</th><th class="r">Foreign</th><th class="r">Dealers</th><th class="r desk">Yield</th></tr></thead><tbody>';
    T.auctions.latest.forEach(function (a) {
      h += '<tr><td><b>' + a.term + '-year</b><div class="cap mob">' + day(a.date).replace(/,? 20\d\d$/, '') + '</div></td><td class="desk">' + day(a.date) + '</td><td class="num desk">$' + num(a.size_bn, 0) + 'bn</td><td class="num">' + vsAvg(a.btc, a.btc_avg, a.n_prev, 'x', true) + '</td><td class="num">' + vsAvg(a.indirect, a.indirect_avg, a.n_prev, '%', true) + '</td><td class="num">' + vsAvg(a.dealers, a.dealers_avg, a.n_prev, '%', false) + '</td><td class="num desk">' + (a.yield == null ? '' : num(a.yield, 3) + '%') + '</td></tr>';
    });
    t.innerHTML = h + '</tbody>'; tw.appendChild(t); c.appendChild(tw);
    var a2 = el('a', 'meta', 'US Treasury Fiscal Data: auction results'); a2.href = 'https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/'; a2.target = '_blank'; a2.rel = 'noopener'; c.appendChild(a2);
    return gloss(c);
  }
  function buybacksCard(T) {
    var c = el('div', 'card');
    c.appendChild(lab('Recent buybacks', 'The Treasury buys back older, less traded bonds, for liquidity support (to make the market work better) or for cash management. Accepted: the amount bought, out of what dealers offered.'));
    var tw = el('div', 'tw'), t = el('table', 'nc ste-table');
    var h = '<thead><tr><th>Date</th><th>Bucket</th><th class="r">Accepted</th></tr></thead><tbody>';
    T.buybacks.recent.slice(0, 6).forEach(function (o) { h += '<tr><td>' + day(o.date).replace(/,? 20\d\d$/, '') + '</td><td>' + (o.bucket || '') + '<div class="cap">' + (o.type || '') + '</div></td><td class="num">$' + num(o.accepted_bn, 2) + 'bn <span class="cap">of ' + num(o.offered_bn, 1) + '</span></td></tr>'; });
    t.innerHTML = h + '</tbody>'; tw.appendChild(t); c.appendChild(tw);
    return c;
  }

  // ---------- the chart inside an open line: one indicator, large
  function bigChart(box, i) {
    box.innerHTML = '';
    var pts = (i.spark || []).filter(function (r) { return r[1] != null; }), W = Math.round(box.clientWidth);
    if (pts.length < 2 || !W) return;
    var narrow = W < 500, H = narrow ? 210 : 270, m = {t: 20, r: narrow ? 50 : 58, b: 28};
    var v = pts.map(function (r) { return r[1]; }), lo = Math.min.apply(null, v), hi = Math.max.apply(null, v);
    if (hi === lo) { hi += 1; lo -= 1; }
    var raw = (hi - lo) / 4, mag = Math.pow(10, Math.floor(Math.log10(raw))), step = [1, 2, 2.5, 5, 10].map(function (k) { return k * mag; }).filter(function (k) { return k >= raw * 0.999; })[0];
    lo = Math.floor(lo / step + 1e-9) * step; hi = Math.ceil(hi / step - 1e-9) * step;
    var dec = Math.max(0, Math.min(3, step >= 1 && step % 1 === 0 ? 0 : Math.ceil(-Math.log10(step)) + (/^2\.?5/.test((step / mag).toString()) ? 1 : 0)));
    var t0 = Date.parse(pts[0][0]), t1 = Date.parse(pts[pts.length - 1][0]);
    var x = function (d) { return (Date.parse(d) - t0) / (t1 - t0) * (W - m.r); }, y = function (q) { return m.t + (hi - q) / (hi - lo) * (H - m.t - m.b); };
    var svg = s('svg', {viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': i.name + ', latest ' + fmt(i.value, i.unit, i.dec)});
    if (INF[i.id]) shade(svg, pts, x, m.t, H - m.t - m.b, W - m.r);
    for (var g = lo; g <= hi + step / 9; g += step) {
      svg.appendChild(s('line', {x1: 0, x2: W, y1: y(g), y2: y(g), stroke: 'var(--chart-grid)'}));
      var tx = s('text', {x: W, y: y(g) - 5, 'text-anchor': 'end', class: 'val'}); tx.textContent = fmt(Math.abs(g) < step / 1e6 ? 0 : g, i.unit, dec).replace(/ oz$| t$/, ''); svg.appendChild(tx);
    }
    var ref = REF[i.id]; if (ref != null && ref > lo && ref < hi) svg.appendChild(s('line', {x1: 0, x2: W - m.r, y1: y(ref), y2: y(ref), stroke: 'var(--muted)', 'stroke-dasharray': '4 4'}));
    var y0 = +pts[0][0].slice(0, 4), y1 = +pts[pts.length - 1][0].slice(0, 4), span = (t1 - t0) / (365.25 * 864e5);
    var ys = span > 20 ? 5 : span > 9 ? (narrow ? 5 : 3) : span > 5.5 ? 2 : 1;
    var tick = function (iso, txt) { var xx = x(iso); if (xx < 16 || xx > W - m.r - 8) return; var t = s('text', {x: xx, y: H - 7, 'text-anchor': 'middle', class: 'yr'}); t.textContent = txt; svg.appendChild(t); };
    if (span < 1.6) for (var q = 0; q < 24; q += 3) { var mo = ('0' + (q % 12 + 1)).slice(-2), iso = (y0 + Math.floor(q / 12)) + '-' + mo + '-01'; if (Date.parse(iso) >= t0 && Date.parse(iso) <= t1) tick(iso, period(iso, 'm')); }
    else for (var yr = Math.ceil(y0 / ys) * ys; yr <= y1; yr += ys) if (Date.parse(yr + '-01-01') >= t0) tick(yr + '-01-01', yr);
    svg.appendChild(s('line', {x1: 0, x2: W, y1: H - m.b, y2: H - m.b, stroke: 'var(--chart-baseline)', 'stroke-width': 1.5}));
    svg.appendChild(s('path', {d: pts.map(function (r, k) { return (k ? 'L' : 'M') + x(r[0]).toFixed(1) + ',' + y(r[1]).toFixed(1); }).join(''), fill: 'none', stroke: 'var(--chart-1)', 'stroke-width': 2.5, 'stroke-linejoin': 'round'}));
    var L = pts[pts.length - 1]; svg.appendChild(s('circle', {cx: x(L[0]), cy: y(L[1]), r: 4, fill: 'var(--chart-1)'}));
    box.appendChild(svg);
    window.STEScrub(svg, W, H, pts.length, function (k) { var r = pts[k]; return {x: x(r[0]), dots: [[y(r[1]), 'var(--chart-1)']], text: period(r[0], i.freq) + ': ' + fmt(r[1], i.unit, i.dec)}; });
  }
  function aboutIndicator(i, extra) {
    var c = el('div'), p = el('p', 'what', i.what + (extra ? ' ' + extra : '')); c.appendChild(p);
    var z = surprise(i); if (z && z.rank <= 0.1) p.appendChild(document.createTextNode(' Its 1-year change is bigger than ' + Math.min(99, Math.round(100 * (1 - z.rank))) + '% of those since ' + z.since + '.'));
    var m = el('p', 'meta', i.date ? period(i.date, i.freq) + ' · ' : ''), a = el('a', null, srcLabel(i.src)); a.title = i.src; a.href = i.url; a.target = '_blank'; a.rel = 'noopener'; m.appendChild(a);
    var add = function (cls, txt, tipTxt) { m.appendChild(document.createTextNode(' · ')); var x = el('span', cls, txt); if (tipTxt) { x.tabIndex = 0; x.dataset.tip = tipTxt; } m.appendChild(x); };
    if (i.filled && i.filled.length) add('g', 'base month filled', 'No data was published for ' + i.filled.map(function (x) { return period(x + '-01', 'm'); }).join(', ') + ' (US government shutdown). It is filled with the geometric mean of the months either side, the same rule the odds pipeline uses.');
    if (i.status && i.status !== 'ok') add('st-' + i.status, STATUS[i.status]);
    if (i.checks && i.checks.length) add('st-stale g', CHECKMSG, i.checks.join('. '));
    c.appendChild(m); return gloss(c);
  }

  // ---------- market moves: 1 week, 1 month and 1 year
  var sgn = function (v, n, unit) { return (v > 0 ? '+' : v < 0 ? '−' : '') + num(Math.abs(v), n) + (unit || ''); };
  function crossChg(r, v) {
    if (v == null) return '';
    if (r.kind === 'bp') return sgn(Math.round(v), 0, ' bp');
    return sgn(v, 1, r.kind === 'pts' ? '' : '%');
  }
  var UNUSUAL = 0.1;
  // prices: green up, red down; the VIX and credit spreads: red up; yields and the dollar stay neutral
  var RISKUP = {vix: 1, hy: 1}, PRICE = {spx: 1, acwi: 1, gold: 1, btc: 1, oil: 1};
  function toneCls(r, v) {
    if (v == null || Math.abs(v) < (r.kind === 'bp' ? 1 : 0.05)) return '';
    if (PRICE[r.key]) return v > 0 ? 'up' : 'dn';
    if (RISKUP[r.key]) return v > 0 ? 'dn' : 'up';
    return '';
  }
  function movesCard(X) {
    var cell = function (r, v) { return '<span class="' + toneCls(r, v) + '">' + crossChg(r, v) + '</span>'; };
    return gloss(tableCard('Market moves', ['', '1 week', '1 month', '1 year'], X.rows.map(function (r) {
      var odd = r.m1_rank != null && r.m1_rank <= UNUSUAL;
      return [r.name + (odd ? '<div class="cap">1-month move bigger than ' + Math.round(100 * (1 - r.m1_rank)) + '% of months</div>' : ''), cell(r, r.w1), odd ? '<b>' + cell(r, r.m1) + '</b>' : cell(r, r.m1), cell(r, r.y1)];
    }), 'A 1-month move is called out when it is bigger than 90% of 1-month moves over the past 10 years.'));
  }

  // ---------- the eight lines
  var cap1 = function (t) { return t ? t.charAt(0).toUpperCase() + t.slice(1) : ''; };
  var short = function (d) { return day(d).replace(/,? 20\d\d$/, ''); };
  // the S&P 500, global stocks and the VIX come from the market moves, as indicators like the others
  function marketIndicators(M) {
    var X = {}, D = {}; ((M.cross || {}).rows || []).forEach(function (r) { X[r.key] = r; }); ((M.ladder || {}).rows || []).forEach(function (r) { D[r.key] = r; });
    var make = function (k, name, what, dec, src, url) {
      var r = X[k]; if (!r) return null;
      var ago = r.y1 == null ? null : r.kind === 'pct' ? r.value / (1 + r.y1 / 100) : r.value - r.y1, d = D[k];
      return {id: k, name: name, what: what + (d ? ' ' + num(Math.abs(d.dd), 1) + '% below its high of ' + num(d.high, dec) + ' on ' + day(d.high_date) + '.' : ''), value: r.value, unit: '', dec: dec, freq: 'd', year_ago: ago, date: r.as_of, spark: r.spark, src: src, url: url, status: 'ok', checks: []};
    };
    return [make('spx', 'S&P 500', 'Price only, without dividends.', 0, 'Financial Modeling Prep', 'https://site.financialmodelingprep.com/'),
      make('acwi', 'Global stocks (ACWI)', 'An index fund of stocks from developed and emerging markets. Price only.', 1, 'Twelve Data', 'https://twelvedata.com/'),
      make('vix', 'VIX', 'Expected S&P 500 volatility over the next 30 days.', 1, 'Cboe via FRED', 'https://fred.stlouisfed.org/series/VIXCLS')].filter(Boolean);
  }
  // state word, tone, key number and its label for each line. The words come from the same rules as before (RULES in macro.py)
  function reading(key, M, by) {
    var P = (M.look || {}).pieces || {}, F = M.fed || {}, last = ((M.look || {}).changes || {}).last || {};
    var val = function (id) { return by[id] ? by[id].value : null; }, show = function (id) { return by[id] ? fmt(by[id].value, by[id].unit, by[id].dec) : ''; };
    var since = function (k) { var c = last[k]; return c && Date.now() - Date.parse(c.date) < 31 * 864e5 ? 'since ' + short(c.date) : ''; };
    switch (key) {
      case 'inflation': return {word: P.inflation && P.inflation + (P.inflation_dir ? ', ' + P.inflation_dir : ''), tone: {'Below target': 'ok', 'Near target': 'ok', 'Elevated': 'warn', 'High': 'bad'}[P.inflation], since: since('inflation'), n: show('core_pce'), l: 'core PCE, target 2%'};
      case 'fed': var t = F.target, lm = F.last_move; return {word: cap1(P.fed_move), tone: {cutting: 'ok', hiking: 'warn'}[P.fed_move], since: since('fed_move'), n: t ? num(t[0], 2) + ' to ' + num(t[1], 2) + '%' : show('effr'), l: lm ? (lm.chg > 0 ? 'raised ' : 'cut ') + num(Math.abs(lm.chg), 2) + ' points on ' + short(lm.date) : 'fed funds'};
      case 'growth': return {word: cap1(P.growth), tone: {expanding: 'ok', slowing: 'warn', 'recession warning': 'bad'}[P.growth], since: since('growth'), n: show('unrate'), l: 'unemployment'};
      case 'stress': var v = P.vix, nerv = v != null && v >= 20; return {word: P.stress ? 'Stress' : nerv ? 'Nervous' : 'Calm', tone: P.stress ? 'bad' : nerv ? 'warn' : 'ok', since: since('stress'), n: show('hy'), l: 'high-yield spread'};
      case 'stocks': var r = ((M.ladder || {}).rows || []).filter(function (x) { return x.key === 'spx'; })[0], so = P.selloff || {}, d = r ? r.dd : null;
        return {word: so.active ? so.label : d == null ? '' : d > -5 ? 'Near the high' : 'Pullback', tone: d == null ? '' : d > -5 ? 'ok' : d > -10 ? '' : d > -20 ? 'warn' : 'bad', since: since('fall'), n: d == null ? show('spx') : num(d, 1).replace('-', '−') + '%', l: 'S&P 500 from its high'};
      case 'liquidity': return {n: (val('m2') > 0 ? '+' : '') + show('m2'), l: 'money supply in a year'};
      case 'debt': return {n: show('interest_receipts'), l: 'of tax receipts go to interest'};
      default: var g = by.gold, y = g && chg(g, g.year_ago); return {n: show('gold'), l: y ? y + ' in a year' : 'an ounce'};
    }
  }
  // the tables that belong to each line, closed until asked for
  function extras(key, M) {
    var T = M.treasury || {}, F = M.fed || {}, N = M.nowcast, o = [], add = function (ok, title, make) { if (ok) o.push([title, make]); };
    if (key === 'inflation') {
      add(M.regime, 'Inflation since 1914', function () { return regimeChart(M.regime, {range: 'all'}); });
      add(N && N.measures, 'Forecasts for the next releases', function () { return nextCard(N, true); });
      add(N && N.measures, 'Past releases against forecasts', function () { return recordCard(N); });
    } else if (key === 'fed') {
      add(F.sep, 'Fed projections', function () { return dotPlot(F); });
      add(F.yields, 'Rates implied by Treasury yields', function () { return curveCard(F); });
      add(F.target, 'Meetings and data releases', function () { return fedCard(F, M.calendar); });
      add(M.statement, 'What changed in the statement', function () { return statementCard(M.statement); });
      add(M.feeds, 'Speeches and press releases', function () { return feedCard(M.feeds); });
    } else if (key === 'stress') {
      add(M.cross, 'Market moves', function () { return movesCard(M.cross); });
    } else if (key === 'stocks') {
      add(M.trend, 'Assets above their 40-week average', function () { return gloss(tableCard('Trend', ['Asset', 'Trend', 'vs average', 'Weeks'],
        M.trend.rows.map(function (r) { return [r.name, '<span class="' + (r.up ? 'up' : 'dn') + '">' + (r.up ? 'Up' : 'Down') + '</span>', pc(r.pct), r.weeks]; }),
        M.trend.up + ' of ' + M.trend.n + ' in an uptrend. Weeks: how long the current trend has lasted. Weekly closes from Twelve Data, FMP and FRED.')); });
    } else if (key === 'liquidity') {
      add(M.world, 'Central bank rates', function () { return tableCard('Rates', ['Country', 'Rate', '12-month change', 'As of'],
        M.world.rows.map(function (r) { return [r.name, num(r.rate, 2) + '%', r.chg_12m == null ? '' : '<span class="' + (r.chg_12m > 0 ? 'up' : r.chg_12m < 0 ? 'dn' : '') + '">' + (r.chg_12m >= 0 ? '+' : '−') + num(Math.abs(r.chg_12m), 2) + '</span>', r.as_of]; }),
        M.world.cutting + ' cut over the year, ' + M.world.hiking + ' raised, ' + M.world.holding + ' held. Source: BIS central bank policy rates, end of month.'); });
      add(M.fx, 'Currencies', function () { return tableCard('Currencies', ['12-month change', 'vs US dollar', 'vs gold'],
        M.fx.rows.map(function (r) { return [r.name, pc(r.vs_usd_1y), pc(r.vs_gold_1y)]; }), 'Each currency\'s change against the dollar and against gold. Twelve Data.'); });
    } else if (key === 'debt') {
      add(T.auctions && T.auctions.latest.length, 'Treasury auctions', function () { return auctionsCard(T); });
      add(T.refunding, 'Quarterly refunding', function () { return refundingCard(T); });
      add(T.buybacks && T.buybacks.recent.length, 'Treasury buybacks', function () { return buybacksCard(T); });
    } else if (key === 'gold') {
      add(M.units, 'Returns in dollars and in gold', function () { return tableCard('Returns', ['Asset', '1 yr $', '1 yr gold', '5 yr $', '5 yr gold', '10 yr $', '10 yr gold'],
        M.units.rows.map(function (r) { return [r.name, pc(r.usd_1), pc(r.gold_1), pc(r.usd_5), pc(r.gold_5), pc(r.usd_10), pc(r.gold_10)]; }), 'Price returns, without dividends.'); });
    }
    return o;
  }
  function caret() { var c = s('svg', {viewBox: '0 0 16 16', class: 'caret', 'aria-hidden': 'true'}); c.appendChild(s('path', {d: 'M3.5 6 8 10.5 12.5 6', fill: 'none', stroke: 'currentColor', 'stroke-width': 1.8, 'stroke-linecap': 'round', 'stroke-linejoin': 'round'})); return c; }
  function fold(title, make) {
    var d = el('details', 'fold'), h = el('summary'); h.appendChild(el('span', null, title)); h.appendChild(caret()); d.appendChild(h);
    d.addEventListener('toggle', function () {
      if (!d.open || d.children.length > 1) return;
      var n = make(), l = n.querySelector('.lab'), b = l && l.querySelector('button.i');
      n.className = n.className.replace(/\b(card|wide)\b/g, '').trim() + ' foldin';
      // the fold already says the title; its explanation stays one tap away
      if (l) { if (b) { var g = el('span', 'g', 'How to read this'); g.tabIndex = 0; g.dataset.tip = b.dataset.tip; var p = el('p', 'meta'); p.appendChild(g); l.replaceWith(p); } else l.remove(); }
      d.appendChild(n);
    });
    return d;
  }
  function lineRow(L, M, by) {
    var R = reading(L.key, M, by), main = by[L.main], d = el('details', 'line'); d.id = L.key;
    var h = el('summary');
    h.appendChild(el('b', 'ln', L.name));
    var st = el('span', 'ls t-' + (R.tone || 'neu')); if (R.word) st.appendChild(el('b', null, R.word)); if (R.since) st.appendChild(el('small', null, R.since)); h.appendChild(st);
    var k = el('span', 'lk'); k.appendChild(el('b', null, R.n)); k.appendChild(el('small', null, R.l + (main && main.checks && main.checks.length ? ', being verified' : ''))); h.appendChild(k);
    var g = el('span', 'lg'); g.appendChild(spark(main && main.spark)); h.appendChild(g); h.appendChild(caret()); d.appendChild(h);
    var show = null, stance = ((M.look || {}).pieces || {}).policy;
    function build() {
      var body = el('div', 'lbody'), two = el('div', 'ltwo'), fig = el('div', 'lfig'), side = el('div'), ttl = el('h2'), box = el('div', 'chartbox'), about = el('div');
      fig.appendChild(ttl); fig.appendChild(box); fig.appendChild(about); two.appendChild(fig); two.appendChild(side); body.appendChild(two);
      var t = el('table', 'ste-table itab'), tb = el('tbody'), cur = null; t.innerHTML = '<thead><tr><th><span class="sr-only">Indicator</span></th><th class="num">Latest</th><th class="num">1 year</th></tr></thead>'; t.appendChild(tb); side.appendChild(t);
      var rows = {};
      show = function (id, scroll) {
        var i = by[id]; if (!i) return; cur = i;
        if (rows[id] && rows[id].hidden) all();
        Object.keys(rows).forEach(function (x) { rows[x].classList.toggle('on', x === id); rows[x].querySelector('button').setAttribute('aria-pressed', x === id); });
        ttl.textContent = i.name; about.innerHTML = ''; about.appendChild(aboutIndicator(i, id === 'real_policy' && stance ? 'By our rule, policy is ' + stance + '.' : '')); bigChart(box, i);
        if (scroll && (fig.getBoundingClientRect().top < 0 || fig.getBoundingClientRect().top > innerHeight * 0.6)) fig.scrollIntoView({block: 'start', behavior: scroll === 'now' ? 'auto' : 'smooth'});
      };
      L.first.concat(L.rest).forEach(function (id) {
        var i = by[id]; if (!i) return;
        var tr = el('tr'), td = el('td'), b = el('button', null, i.name); b.type = 'button'; td.appendChild(b);
        if (i.status === 'carried' || i.status === 'failed' || i.checks && i.checks.length) td.appendChild(el('div', 'cap st-stale', i.checks && i.checks.length ? 'being verified' : STATUS[i.status]));
        tr.appendChild(td); tr.appendChild(el('td', 'num', fmt(i.value, i.unit, i.dec))); tr.appendChild(el('td', 'num cap', (chg(i, i.year_ago) || '').replace('unchanged', 'no change')));
        tr.hidden = L.first.indexOf(id) < 0; rows[id] = tr; tb.appendChild(tr);
        tr.addEventListener('click', function () { show(id, true); });
      });
      var n = Object.keys(rows).length, more = el('button', 'morebtn', 'All ' + n + ' indicators'); more.type = 'button';
      function all() { Object.keys(rows).forEach(function (x) { rows[x].hidden = false; }); more.remove(); }
      more.addEventListener('click', all); if (L.rest.some(function (x) { return rows[x]; })) side.appendChild(more);
      var X = extras(L.key, M); if (X.length) { var f = el('div', 'folds'); X.forEach(function (x) { f.appendChild(fold(x[0], x[1])); }); body.appendChild(f); }
      d.appendChild(body); show(L.main);
      var w = innerWidth; addEventListener('resize', function () { if (innerWidth === w || !d.open) return; w = innerWidth; bigChart(box, cur); });
    }
    d.addEventListener('toggle', function () { if (d.open && !show) build(); });
    d.openAt = function (id) { d.open = true; if (!show) build(); if (id && by[id]) show(id, 'now'); else d.scrollIntoView({block: 'start'}); };
    return d;
  }

  // ---------- next releases and the odds
  function nextList(M) {
    var t0 = todayLocal(), lim = new Date(Date.now() + 14 * 864e5).toISOString().slice(0, 10), C = M.calendar || {}, ev = [], nc = {};
    ((M.nowcast || {}).measures || []).forEach(function (m) { nc[m.key] = m; });
    var exp = function (k) { var x = nc[k] && nc[k].next; return x && x.nowcast_m != null ? new Date(x.month + '-15T12:00:00Z').toLocaleDateString('en-US', {month: 'long', timeZone: 'UTC'}) + ' core, ' + p2(x.nowcast_m) + ' expected' : ''; };
    (C.releases || []).forEach(function (r) {
      if (!r.next || r.next < t0 || r.next > lim) return;
      ev.push({d: r.next, name: r.name.replace(/ \(.*\)/, ''), note: /^CPI/.test(r.name) ? exp('core_cpi') : /^PCE/.test(r.name) ? exp('core_pce') : ''});
    });
    var fm = (C.meetings || []).filter(function (m) { return m.date >= t0; })[0]; if (fm) ev.push({d: fm.date, name: 'Fed decision', note: fm.sep ? 'with new projections' : ''});
    var RF = (M.treasury || {}).refunding; if (RF && RF.next >= t0 && RF.next <= lim) ev.push({d: RF.next, name: 'Treasury quarterly refunding', note: ''});
    ev.sort(function (a, b) { return a.d < b.d ? -1 : a.d > b.d ? 1 : 0; });
    var ul = el('ul', 'ahead');
    ev.forEach(function (e) { var li = el('li'); li.appendChild(el('span', 'ad', e.d === t0 ? 'Today' : short(e.d))); var b = el('span', null, e.name); if (e.note) b.appendChild(el('small', null, e.note)); li.appendChild(b); ul.appendChild(li); });
    return ul;
  }
  var WORDS = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine'];
  // The outlook: a line for each asset whose odds stand out, then one row that shows the rest
  function outlook(O) {
    var K = O.kpis || {}, box = el('div', 'lines'), rest = [], rows = {};
    var inK = function (k, a) { return (K[k] || []).indexOf(a.name) >= 0; };
    O.assets.forEach(function (a) {
      var top = inK('tops', a), up = inK('elevated', a), r = rows[a.key] = assetRow(a, top, up);
      if (!top && !up) { r.hidden = true; rest.push(r); }
    });
    O.assets.forEach(function (a) { if (!rows[a.key].hidden) box.appendChild(rows[a.key]); });
    var out = box.children.length, more = el('button', 'restrow'), n = rest.length;
    if (n) {
      more.type = 'button'; more.setAttribute('aria-expanded', 'false');
      more.appendChild(el('b', 'ln', out ? (WORDS[n] || n) + ' other' + (n > 1 ? 's' : '') + ' near normal' : 'All ' + n + ' assets near normal'));
      more.appendChild(el('span', 'names', O.assets.filter(function (a) { return rows[a.key].hidden; }).map(function (a) { return a.name; }).join(', ')));
      more.appendChild(caret()); box.appendChild(more);
      more.addEventListener('click', function () { setRest(more.getAttribute('aria-expanded') !== 'true'); });
    }
    rest.forEach(function (r) { box.appendChild(r); });
    function setRest(on) { more.setAttribute('aria-expanded', on); rest.forEach(function (r) { r.hidden = !on; }); }
    box.openAt = function (key) { var r = rows[key]; if (!r) return; if (rest.indexOf(r) >= 0) setRest(true); r.open = true; r.scrollIntoView({block: 'start'}); };
    return box;
  }
  var pc = function (v) { return Math.round(100 * v) + '%'; };
  var within = function (h) { return {'52 weeks': 'in a year', '26 weeks': 'in 6 months', '13 weeks': 'in 3 months'}[h] || 'in ' + h; };
  function oddsBar(o, tone) {
    var bar = el('div', 'bar'), f = el('span'), r = el('b'), t = el('i');
    f.style.width = 100 * o.est + '%'; f.style.background = tone; r.style.left = 100 * o.lo + '%'; r.style.width = 100 * (o.hi - o.lo) + '%'; t.style.left = 'calc(' + 100 * o.base + '% - 1px)';
    bar.appendChild(f); bar.appendChild(r); bar.appendChild(t); return bar;
  }
  function assetRow(a, top, up) {
    var o = top ? a.top : a.bottom, d = el('details', 'line'); d.id = 'outlook-' + a.key;
    var h = el('summary'), n = el('b', 'ln', a.name), sub = a.sub ? a.sub.split(' ')[0] : ''; if (sub) n.appendChild(el('small', null, sub)); h.appendChild(n);
    var st = el('span', 'ls t-' + (top ? 'bad' : up ? 'ok' : 'off')); st.appendChild(el('b', null, o ? o.read : 'No odds')); if (o) st.appendChild(el('small', null, top ? 'top odds' : 'bottom odds')); h.appendChild(st);
    var k = el('span', 'lk'); if (o) { k.appendChild(el('b', null, pc(o.est))); k.appendChild(el('small', null, 'odds it’s ' + (top ? 'lower ' : 'higher ') + within(o.horizon) + ', normally ' + pc(o.base))); } h.appendChild(k);
    var g = el('span', 'lg'); if (o) g.appendChild(oddsBar(o, top ? 'var(--danger)' : up ? 'var(--positive)' : 'var(--border-strong)')); h.appendChild(g); h.appendChild(caret()); d.appendChild(h);
    d.addEventListener('toggle', function () { if (d.open && d.children.length < 2) d.appendChild(assetBody(a, top)); });
    return d;
  }
  function assetBody(a, top) {
    var c = el('div', 'lbody obody'), q = a.quote, o = top ? a.bottom : a.top, bits = [];
    var price = function (v) { return (a.key === 'spx' ? '' : '$') + num(v, v >= 1000 ? 0 : 2); };
    var off = function (v, what) { return num(Math.abs(v), 0) + '% ' + (v < 0 ? 'below' : 'above') + ' its ' + what; };
    if (q) bits.push(price(q.price) + ', ' + (q.chg_pct < 0 ? 'down ' : 'up ') + num(Math.abs(q.chg_pct), 2) + '% on ' + short(q.as_of)); else if (a.price != null) bits.push(price(a.price) + ' on ' + short(a.price_as_of));
    if (a.dd) bits.push(Math.round(a.dd.pct) ? off(a.dd.pct, a.dd.basis) : 'at its ' + a.dd.basis);
    if (a.trend) bits.push(off(a.trend.pct, a.ma + ' average'));
    var p = el('p', 'what', bits.join('. ').replace(/\. (\d)/, '. It is $1').replace(/\. (?=\d+% (?:above|below) its \d)/, ' and ') + '.'); c.appendChild(p);
    if (o) c.appendChild(el('p', 'what', (top ? 'Bottom' : 'Top') + ' odds are ' + o.read.toLowerCase() + ': ' + pc(o.est) + ' that it’s ' + (top ? 'higher ' : 'lower ') + within(o.horizon) + ', normally ' + pc(o.base) + '.'));
    var pace = a.pacing; if (pace && pace.in_corr) c.appendChild(el('p', 'what', 'A correction began on ' + short(pace.corr_start) + (pace.confirmed ? ' and the rebound is confirmed.' : '. The rebound isn’t confirmed: it needs a follow-through day or a close above ' + num(pace.need, 0) + '.')));
    var t = el('table', 'ste-table itab sigtab'), tb = el('tbody'), ord = {on: 0, near: 1, off: 2}; t.innerHTML = '<thead><tr><th>Signal</th><th class="num">Now</th><th class="num"><span class="sr-only">Status</span></th></tr></thead>'; t.appendChild(tb);
    a.signals.slice().sort(function (x, y) { return ord[x.status] - ord[y.status] || (x.side === 'top') - (y.side === 'top'); }).forEach(function (x) {
      var tr = el('tr', x.status), n = el('td', null, x.name); if (x.edge) n.appendChild(el('span', 'edge', 'Edge'));
      n.appendChild(el('small', null, (x.side === 'top' ? 'Top' : 'Bottom') + ' signal: ' + x.trigger.replace(/ \(while on\)/, '').replace(/(\d)-(\d)/g, '$1 to $2').replace(/(^|\s)-(?=\d)/g, '$1−'))); tr.appendChild(n);
      var v = el('td', /\d/.test(x.value) ? 'num' : 'num words', String(x.value || '').replace(/ \(.*\)$/, '').replace(/^-/, '−')); v.title = x.value || ''; tr.appendChild(v);
      tr.appendChild(el('td', 'num st', {on: 'On', near: 'Near', off: 'Off'}[x.status])); tb.appendChild(tr);
    });
    c.appendChild(t); return c;
  }
  // one line on top: each label in a short sentence (the same as read_line() in pipeline/prerender.py)
  function readLine(P) {
    var o = [];
    if (P.state && P.state !== 'Normal times' && !P.stress) o.push(P.state + '.');
    if (P.stress) o.push('Markets are under stress.');
    if (P.selloff && P.selloff.active) o.push('Stocks are in a sell-off.');
    if (P.inflation) o.push('Inflation is ' + P.inflation.toLowerCase() + (P.inflation_dir ? ' and ' + P.inflation_dir : '') + '.');
    if (P.fed_move) o.push('The Fed is ' + P.fed_move + '.');
    if (P.growth) o.push(P.growth === 'recession warning' ? 'Growth shows a recession warning.' : 'Growth is ' + P.growth + '.');
    return o.join(' ');
  }

  // footnotes, like the Briefing's: a few short lines whose terms open the rule on hover or tap
  function notes(M, O) {
    var box = $('notes'); if (!box) return;
    var R = M.rules || {};
    var term = function (word, tipTxt) { var sp = el('span', 'g', word); sp.tabIndex = 0; sp.dataset.tip = tipTxt; return sp; };
    var line = function (lead, items, tail) {
      var p = el('p'); p.appendChild(document.createTextNode(lead));
      items.filter(function (x) { return x[1]; }).forEach(function (x, k, a) { p.appendChild(term(x[0], x[1])); p.appendChild(document.createTextNode(k < a.length - 1 ? ', ' : '.')); });
      if (tail) p.appendChild(tail);
      box.appendChild(p);
    };
    var bands = (R.inflation_bands || []).map(function (b) { return b[2] + ': ' + (b[0] == null ? 'under ' + b[1] : b[1] == null ? b[0] + ' or more' : b[0] + ' to ' + b[1]) + '%'; }).join('. ');
    box.innerHTML = '';
    line('Labels follow rules written in advance: ', [
      ['regime', R.state], ['inflation', bands ? bands + ' (core PCE over 12 months). Inflation charts are shaded with the same bands.' : ''], ['direction', R.inflation_direction],
      ['policy', R.policy_stance], ['growth', R.growth], ['stress', R.stress], ['sell-offs', R.selloff], ['Taylor rule', R.taylor],
      ['stocks and bonds', R.stock_bond]]);
    if (O && O.assets) line('Outlook odds are past frequencies, not forecasts: ', [
      ['odds', 'How often the asset was higher (bottom odds) or lower (top odds) over the same period after past readings like today\'s, adjusted for sample size.'],
      ['bar', 'The fill is today\'s odds, the tick is the normal rate on any day, and the thin line is the range the odds fall in 80% of the time.'],
      ['signals', 'Each tested signal is on (firing), near (close to firing) or off. Edge: it held up after correcting for all 270 tests run.'],
      ['sources', 'FRED, CFTC, Coin Metrics, Checkonchain, Twelve Data, FMP and Yahoo Finance.' + ((O.data_notes || {}).carried || []).concat((O.data_notes || {}).failed || []).slice(0, 1).map(function () { return ' Some inputs are carried forward today.'; }).join('')]]);
    var fails = M.indicators.filter(function (i) { return i.status === 'carried' || i.status === 'failed'; }), flg = M.indicators.filter(function (i) { return i.checks && i.checks.length; });
    // only say something about today's data when something is wrong: a failed source or a flagged value
    // (a reading that is merely late says so under its own chart)
    var bad = fails.concat(flg), tail = null;
    if (bad.length) {
      tail = document.createTextNode(' ');
      var sp = document.createElement('span'); sp.appendChild(document.createTextNode(' Today: '));
      sp.appendChild(term([fails.length ? fails.length + ' carried forward' : '', flg.length ? flg.length + ' flagged' : ''].filter(Boolean).join(', '),
        bad.map(function (i) { return i.name + ': ' + (i.checks && i.checks.length ? CHECKMSG : STATUS[i.status]); }).join('. ') + '.'));
      sp.appendChild(document.createTextNode('.')); tail = sp;
    }
    line('Data comes straight from each publisher at 2:37 AM and 2:37 PM UTC. Checks: ', [
      ['freshness', 'A reading is "older than usual" when its date is further back than its schedule allows: 10 days for daily data, 16 for weekly, 75 for monthly and 200 for quarterly, plus the normal publishing lag.'],
      ['failures', 'If a source fails, the last good value is kept and marked "carried". Nothing is estimated or filled in.'],
      ['sudden jumps', 'A change more than 1.5 times the largest in the series\' history, or a value far outside its range, is flagged until checked.']], tail);
    var ev = el('a', null, 'Evidence'); ev.href = 'evidence'; var last = box.lastChild; last.appendChild(document.createTextNode(' ')); last.appendChild(ev);
  }

  var get = function (u) { return fetch(u, {cache: 'no-store'}).then(function (r) { if (!r.ok) throw new Error(u + ' ' + r.status); return r.json(); }); };
  Promise.all([get('data/macro.json'), get('assets/lines.json'), get('data/latest.json').catch(function () { return null; })]).then(function (res) {
    var M = res[0], C = res[1], O = res[2], by = {}, home = {}, line = {}, Q = $('panels');
    M.indicators.concat(marketIndicators(M)).forEach(function (i) { if (C.hidden.indexOf(i.id) < 0) by[i.id] = i; });
    C.lines.forEach(function (L) { line[L.key] = L; L.first.concat(L.rest).forEach(function (id) { home[id] = L.key; }); });
    // an indicator added to macro.py without a line yet goes to its group's line, so it never disappears
    M.indicators.forEach(function (i) { if (by[i.id] && !home[i.id]) { var k = C.groups[i.group] || 'gold'; line[k].rest.push(i.id); home[i.id] = k; } });
    if (M.rules && M.rules.inflation_bands) BANDS = M.rules.inflation_bands;
    $('headline').textContent = readLine((M.look || {}).pieces || {});
    $('fresh').textContent = 'Updated ' + new Date(M.generated_at).toLocaleString('en-US', {month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZone: 'UTC'}) + ' UTC';
    var rows = {}, box = el('div', 'lines');
    C.lines.forEach(function (L) { box.appendChild(rows[L.key] = lineRow(L, M, by)); });
    Q.appendChild(box);
    var look = null;
    if (O && O.assets) { var oh = el('h2', null, 'Outlook'); oh.id = 'outlook'; Q.appendChild(oh); Q.appendChild(look = outlook(O)); }
    Q.appendChild(el('h2', null, 'Next')); Q.appendChild(nextList(M));
    notes(M, O);
    var sn = $('snapshot'); if (sn) sn.remove(); // the plain-text readings for crawlers (pipeline/prerender.py)

    // #fed opens a line, #fed/i-effr opens it at that indicator; the old tab names (#treasury, #money, #scarce...) still work
    function go() {
      var h = location.hash.slice(1).split('/'), id = (h[1] || '').replace(/^i-/, '');
      if (h[0] === 'notes' || h[0] === 'method') { $('notes').scrollIntoView(); return; }
      if (h[0] === 'outlook') { if (look) { $('outlook').scrollIntoView(); if (h[1]) look.openAt(h[1]); } return; }
      var r = rows[home[id]] || rows[h[0]] || rows[C.groups[h[0]]]; if (r) r.openAt(id);
    }
    C.lines.forEach(function (L) { rows[L.key].querySelector('summary').addEventListener('click', function () { var opening = !rows[L.key].open; history.replaceState(null, '', opening ? '#' + L.key : location.pathname + location.search); }); });
    go(); addEventListener('hashchange', go);
  }).catch(function (e) { document.documentElement.classList.remove('js'); $('headline').textContent = 'Data failed to load. Try again in a minute.'; $('headline').className = 'lede err'; console.error(e); });
})();
