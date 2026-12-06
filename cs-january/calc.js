/* Kokolabs alcohol-free January calculator (/cs-january/, /cs-january/fr/).
 * Runs entirely in the browser: no network requests, no storage, no cookies, no trackers.
 * Estimate over 31 days: drinks not bought = drinks per week x 31 / 7;
 * money not spent = drinks not bought x price per drink.
 * All visible text comes from data-* attributes on #cs-result, so one script serves both languages.
 */
(function () {
  'use strict';

  var drinksEl = document.getElementById('cs-drinks');
  var priceEl = document.getElementById('cs-price');
  var out = document.getElementById('cs-result');
  if (!drinksEl || !priceEl || !out) return;

  var lang = document.documentElement.getAttribute('lang') || 'en';
  var fmtMoney, fmtDrinks;
  try {
    fmtMoney = new Intl.NumberFormat(lang, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    fmtDrinks = new Intl.NumberFormat(lang, { maximumFractionDigits: 0 });
  } catch (e) {
    fmtMoney = { format: function (n) { return n.toFixed(2); } };
    fmtDrinks = { format: function (n) { return String(Math.round(n)); } };
  }

  function read(el, max) {
    var raw = String(el.value).trim().replace(',', '.');
    if (raw === '') return NaN;
    var n = Number(raw);
    if (!isFinite(n) || n < 0 || n > max) return NaN;
    return n;
  }

  function update() {
    var perWeek = read(drinksEl, 200);
    var price = read(priceEl, 1000);
    if (isNaN(perWeek) || isNaN(price)) {
      out.textContent = out.getAttribute('data-invalid');
      return;
    }
    var drinks = perWeek * 31 / 7;
    var money = drinks * price;
    var shown = Math.round(drinks);
    var tpl = out.getAttribute(shown === 1 ? 'data-ok-one' : 'data-ok');
    out.textContent = tpl
      .replace('{drinks}', fmtDrinks.format(shown))
      .replace('{money}', fmtMoney.format(money));
  }

  drinksEl.addEventListener('input', update);
  priceEl.addEventListener('input', update);
  drinksEl.addEventListener('change', update);
  priceEl.addEventListener('change', update);
  update();
})();
