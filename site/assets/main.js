(function () {
  var P = function (v) { return Math.round(100 * v) + '%'; };
  var el = function (tag, cls, txt) { var e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
  var $ = function (id) { return document.getElementById(id); };
  var fmtPrice = function (a) {
    if (a.price == null) return '';
    if (a.key === 'spx') return Math.round(a.price).toLocaleString('en-US');
    return '$' + (a.price >= 1000 ? Math.round(a.price).toLocaleString('en-US') : a.price.toFixed(2));
  };

  function oddsBlock(box, h, color, label, empty) {
    box.appendChild(el('div', 'lab', label));
    if (!h) { box.appendChild(el('div', 'cap', empty)); return; }
    var lift = h.est - h.base >= 0.10;
    var o = el('div', 'odds'); var b = el('span', 'big', P(h.est)); if (lift) b.style.color = color;
    o.appendChild(b); o.appendChild(el('span', 'cap', String(h.horizon).replace(' weeks', ' wk') + ' · normal ' + P(h.base))); box.appendChild(o);
    var bar = el('div', 'bar'); var s = el('span'); s.style.width = 100 * h.est + '%'; s.style.background = lift ? color : 'var(--muted)'; s.style.opacity = lift ? '1' : '.45';
    var rg = el('b'); rg.style.left = 100 * h.lo + '%'; rg.style.width = 100 * (h.hi - h.lo) + '%';
    var tk = el('i'); tk.style.left = 'calc(' + 100 * h.base + '% - 1px)'; bar.appendChild(s); bar.appendChild(rg); bar.appendChild(tk); box.appendChild(bar);
    var d = Math.round(100 * (h.est - h.base));
    var r = el('div', 'read', h.read + ' · ' + (d >= 0 ? '+' : '−') + Math.abs(d) + ' pts');
    r.style.color = h.read === 'Elevated' || h.read === 'Above normal' ? 'var(--ok)' : 'var(--muted)'; box.appendChild(r);
    box.title = h.basis + '. Adjusted ' + P(h.est) + ', 80% range ' + P(h.lo) + '–' + P(h.hi) + '.';
  }

  function card(a) {
    var c = el('div', 'card');
    var h = el('div', 'ac-h'); var n = el('div'); n.appendChild(el('span', 'ac-n', a.name)); if (a.sub) n.appendChild(el('span', 'cap', '  ' + a.sub)); h.appendChild(n);
    var meta = el('div', 'cap');
    var q = a.quote, day = function (d) { return d ? new Date(d + 'T12:00:00Z').toLocaleDateString('en-US', {month: 'short', day: 'numeric', timeZone: 'UTC'}) : ''; };
    if (q) {
      meta.appendChild(document.createTextNode(fmtPrice({key: a.key, price: q.price}) + ' '));
      var ch = el('span', null, (q.chg_pct >= 0 ? '▲ ' : '▼ ') + Math.abs(q.chg_pct).toFixed(2) + '% on day'); ch.style.color = q.chg_pct >= 0 ? 'var(--ok)' : 'var(--bad)'; meta.appendChild(ch);
      meta.appendChild(document.createTextNode(' · ' + day(q.as_of)));
      meta.title = 'Latest price and 1-day change from ' + q.src + ' (' + q.sym + '). Signals use closes to ' + day(a.price_as_of) + '.';
    } else {
      meta.appendChild(document.createTextNode(fmtPrice(a) + (a.price_as_of ? ' · close ' + day(a.price_as_of) : '')));
    }
    if (a.trend) { meta.appendChild(document.createTextNode(' · ')); var t = el('span', null, (a.trend.up ? '▲ ' : '▼ ') + Math.abs(a.trend.pct).toFixed(0) + '% ' + (a.trend.up ? 'above' : 'below') + ' ' + a.ma + ' avg'); t.style.color = a.trend.up ? 'var(--ok)' : 'var(--bad)'; meta.appendChild(t); }
    if (a.dd) meta.appendChild(document.createTextNode(' · ' + Math.round(a.dd.pct) + '% from ' + a.dd.basis));
    h.appendChild(meta); c.appendChild(h);
    var b = el('div', 'ac-b');
    var c1 = el('div'); oddsBlock(c1, a.bottom, 'var(--c0)', 'Bottom · odds higher', 'no tested odds'); b.appendChild(c1);
    var c2 = el('div'); oddsBlock(c2, a.top, 'var(--c1)', 'Top · odds lower', a.top_note || 'no tested top signal'); b.appendChild(c2);
    var c3 = el('div', 'sigs'); c3.appendChild(el('div', 'lab', 'Signals'));
    var ord = {on: 0, near: 1, off: 2};
    a.signals.slice().sort(function (x, y) { return ord[x.status] - ord[y.status] || (x.side === 'top') - (y.side === 'top'); }).forEach(function (s) {
      var row = el('div', 'sig ' + s.status); row.appendChild(el('span', 'dot'));
      var nm = el('span', 'sn', (s.side === 'top' ? 'Top · ' : '') + s.name); if (s.edge) nm.appendChild(el('span', 'edge', 'Edge'));
      row.appendChild(nm); row.appendChild(el('span', 'sv', s.value && s.value.length < 34 ? s.value : '')); row.appendChild(el('span', 'ss', s.status));
      row.title = s.value + '. Trigger: ' + s.trigger + '. Grade: ' + s.grade + '.';
      c3.appendChild(row);
    });
    if (a.pacing && a.pacing.in_corr) c3.appendChild(el('div', 'note', a.pacing.confirmed ? 'Correction confirmed' : 'Correction not confirmed: needs a follow-through day or a close above ' + Math.round(a.pacing.need).toLocaleString('en-US')));
    b.appendChild(c3); c.appendChild(b);
    return c;
  }

  fetch('data/latest.json', {cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (L) {
    $('takeaway').textContent = L.takeaway;
    var sn = $('snapshot'); if (sn) sn.remove(); // the plain-text readings for crawlers (pipeline/prerender.py)
    var t = new Date(L.generated_at);
    $('fresh').textContent = 'Updated ' + t.toLocaleString('en-US', {month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZone: 'UTC'}) + ' UTC' ;
    var fs = document.getElementById('fstatus'); if (fs && (L.data_notes.carried.length || L.data_notes.failed.length)) fs.textContent = ' Some inputs are carried forward today.';
    var A = L.assets;
    var elev = A.filter(function (a) { return a.bottom && a.bottom.est - a.bottom.base >= 0.095; });
    $('k-bot').textContent = elev.length + ' of ' + A.filter(function (a) { return a.bottom; }).length; if (elev.length) $('k-bot').style.color = 'var(--ok)';
    $('k-bot-sub').textContent = elev.length ? elev.map(function (a) { return a.name + ' ' + P(a.bottom.est) + ' vs ' + P(a.bottom.base); }).join(' · ') : 'all near normal';
    var tops = A.filter(function (a) { return a.top && a.top.est - a.top.base >= 0.10; });
    $('k-top').textContent = String(tops.length); if (tops.length) $('k-top').style.color = 'var(--bad)';
    var bt = A.filter(function (a) { return a.key === 'btc'; })[0];
    $('k-top-sub').textContent = bt && bt.top ? 'Bitcoin top odds ' + P(bt.top.est) + ' vs ' + P(bt.top.base) + ' normal' : '';
    $('k-vix').textContent = L.kpis.vix != null ? Number(L.kpis.vix).toFixed(1) : '—'; if (L.kpis.vix_on) $('k-vix').style.color = 'var(--ok)';
    $('k-vix-sub').textContent = 'Spike signal (30+) ' + (L.kpis.vix_on ? 'on' : 'off') + ' · variance risk premium ' + (L.kpis.vrp_on ? 'on' : 'off');
    var sp = A.filter(function (a) { return a.key === 'spx'; })[0];
    var pc = sp && sp.pacing;
    $('k-spx').textContent = pc && pc.dd52 != null ? (100 * pc.dd52).toFixed(1) + '%' : '—';
    $('k-spx-sub').textContent = !pc ? '' : pc.in_corr ? (pc.confirmed ? 'Correction since ' + pc.corr_start + ' · confirmed' : 'Correction since ' + pc.corr_start + ' · not confirmed') : 'No correction';
    var box = $('assets'); A.forEach(function (a) { box.appendChild(card(a)); });
  }).catch(function () { document.documentElement.classList.remove('js'); $('takeaway').textContent = 'Data failed to load. Try again in a minute.'; $('takeaway').className = 'lede err'; });
})();
