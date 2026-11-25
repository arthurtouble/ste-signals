// Light or dark: follows the device until the reader picks one; the choice is kept in this browser.
(function () {
  var root = document.documentElement, KEY = 'ste-theme';
  var saved = null; try { saved = localStorage.getItem(KEY); } catch (e) {}
  if (saved === 'light' || saved === 'dark') root.setAttribute('data-theme', saved);
  var mq = window.matchMedia ? matchMedia('(prefers-color-scheme: dark)') : null;
  function current() { return root.getAttribute('data-theme') || (mq && mq.matches ? 'dark' : 'light'); }
  var SUN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4.5"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';
  var MOON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>';
  function paint(b) { var d = current() === 'dark'; b.innerHTML = d ? SUN : MOON; b.title = d ? 'Switch to light' : 'Switch to dark'; }
  document.addEventListener('DOMContentLoaded', function () {
    var b = document.getElementById('theme'); if (!b) return;
    paint(b);
    b.addEventListener('click', function () {
      var next = current() === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      try { localStorage.setItem(KEY, next); } catch (e) {}
      paint(b);
    });
    if (mq && mq.addEventListener) mq.addEventListener('change', function () { paint(b); });
  });
})();
