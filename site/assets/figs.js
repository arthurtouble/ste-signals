// Figures use Satoshi, words use Charter (Al, December 23, 2026). Marks each table cell that holds only a number or
// a date with the class "fig". Numeric columns already have the class "num".
window.steFigs = function (root) {
  var NUM = /^[<>~()+\-−–—$€£▲▼\s\d.,:%×xkKMTbnpts·]*(?:(?:vs|of) [\d.,%$]+)?$/;
  var DATE = /^(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,? )?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,4}(?:, \d{4})?$/;
  [].forEach.call((root || document).querySelectorAll('table td'), function (td) {
    var t = td.textContent.trim();
    if ((/\d/.test(t) && NUM.test(t)) || DATE.test(t)) td.classList.add('fig');
  });
};
