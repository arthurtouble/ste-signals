// Touch or hover a chart to read its values: a vertical line, a dot on each series and a label with the date and values.
// Works on any SVG drawn with a viewBox (also stretched sparklines), because the marks are HTML placed by percentage.
window.STEScrub = (function () {
  var open = null; // the chart showing a value after a tap
  document.addEventListener('pointerdown', function (e) { if (open && !open.wrap.contains(e.target)) { open.hide(); open = null; } });

  // svg: the chart; W, H: its viewBox size; n: number of points;
  // at(k) -> {x: viewBox x, dots: [[viewBox y, color], ...], text: 'label'}; rest: k to show when idle (or null to hide)
  return function (svg, W, H, n, at, rest) {
    if (!svg || n < 2) return;
    var wrap = document.createElement('div'); wrap.className = 'scrub';
    svg.parentNode.insertBefore(wrap, svg); wrap.appendChild(svg);
    var line = document.createElement('i'); line.className = 'sc-line';
    var lab = document.createElement('div'); lab.className = 'sc-lab';
    wrap.appendChild(line); wrap.appendChild(lab);
    var dots = [];
    var xs = []; for (var k = 0; k < n; k++) xs.push(at(k).x);
    function nearest(vx) { var lo = 0, hi = n - 1; while (hi - lo > 1) { var mid = (lo + hi) >> 1; if (xs[mid] < vx) lo = mid; else hi = mid; } return Math.abs(xs[lo] - vx) <= Math.abs(xs[hi] - vx) ? lo : hi; }
    function show(k) {
      var p = at(k), r = wrap.getBoundingClientRect();
      var fx = p.x / W;
      line.style.left = (100 * fx) + '%'; line.style.display = 'block';
      while (dots.length < p.dots.length) { var d = document.createElement('b'); d.className = 'sc-dot'; wrap.appendChild(d); dots.push(d); }
      dots.forEach(function (d, j) {
        var q = p.dots[j]; if (!q || q[0] == null) { d.style.display = 'none'; return; }
        d.style.display = 'block'; d.style.left = (100 * fx) + '%'; d.style.top = (100 * q[0] / H) + '%'; d.style.background = q[1];
      });
      lab.textContent = p.text; lab.style.display = 'block';
      var lw = lab.offsetWidth, px = fx * r.width;
      lab.style.left = Math.max(0, Math.min(r.width - lw, px - lw / 2)) + 'px';
    }
    function hide() {
      if (rest != null) { show(rest); line.style.display = 'none'; lab.style.display = 'none'; return; }
      line.style.display = 'none'; lab.style.display = 'none'; dots.forEach(function (d) { d.style.display = 'none'; });
    }
    var me = {wrap: wrap, hide: hide};
    function move(e) {
      var r = svg.getBoundingClientRect(); if (!r.width) return;
      show(nearest((e.clientX - r.left) / r.width * W));
    }
    wrap.addEventListener('pointermove', move);
    wrap.addEventListener('pointerdown', function (e) { move(e); if (e.pointerType !== 'mouse') { if (open && open !== me) open.hide(); open = me; } });
    wrap.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') hide(); });
    wrap.addEventListener('click', function (e) { e.stopPropagation(); });
    hide();
  };
})();
