// Footnote and glossary tooltips for every Signals page: any element with data-tip shows its text on hover (mouse),
// tap, focus or Enter. The page needs <div class="tip" id="tip" role="tooltip" hidden></div>. Terms use the shared
// footnote term style (class "g", the help cursor).
(function () {
  if (!document.getElementById('tip')) { var d = document.createElement('div'); d.className = 'tip'; d.id = 'tip'; d.setAttribute('role', 'tooltip'); d.hidden = true; document.body.appendChild(d); }
  var tip = document.getElementById('tip'), cur = null, pinned = false;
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
  window.steTips = {hide: hide, show: show};
})();
