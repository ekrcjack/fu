function toggleTheme() {
  var root = document.documentElement;
  var dark = root.dataset.theme ? root.dataset.theme === 'dark'
    : window.matchMedia('(prefers-color-scheme: dark)').matches;
  root.dataset.theme = dark ? 'light' : 'dark';
  try { localStorage.setItem('theme', root.dataset.theme); } catch (e) {}
}
function toggleAll(btn) {
  var list = btn.closest('section').querySelectorAll('details.lecture');
  var open = btn.textContent === '全部展開';
  list.forEach(function (d) { d.open = open; });
  btn.textContent = open ? '全部收合' : '全部展開';
}
// open the lecture targeted by #hash
(function () {
  if (location.hash) {
    var el = document.querySelector(location.hash);
    if (el && el.tagName === 'DETAILS') el.open = true;
  }
})();
