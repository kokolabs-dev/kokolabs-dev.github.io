/* Kokolabs Ramadan 2027 planner (c5).
 * Runs entirely in the browser: no network requests, no storage, no cookies.
 * 1. Per-channel attribution: ?src=<channel> (letters, digits, dash; max 32) is added to
 *    the notify email subject, the MishMish store links and the language links.
 *    Without ?src=, the channel comes from the referrer's host (see srcFromReferrer).
 * 2. Shows the "Print / Save as PDF" button (hidden when JavaScript is off; the browser's
 *    own Print command produces the same result).
 */
(function () {
  'use strict';

  // Cookie-free fallback when no ?src= is given: derive the channel from document.referrer's
  // host only (search-google, search-bing, search-duckduckgo, other-<host>, or direct).
  // Nothing is stored or sent; the value only ends up in links the visitor chooses to open.
  function srcFromReferrer() {
    var r = /^[a-z][a-z0-9+.-]*:\/\/([^\/?#:]+)/i.exec(document.referrer || '');
    if (!r) return 'direct';
    var host = r[1].toLowerCase().replace(/^www\./, '');
    if (/(^|\.)google\.[a-z.]+$/.test(host) || /^com\.google\.android\./.test(host)) return 'search-google';
    if (/(^|\.)bing\.com$/.test(host)) return 'search-bing';
    if (/(^|\.)duckduckgo\.com$/.test(host)) return 'search-duckduckgo';
    var h = host.replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 26).replace(/-+$/, '');
    return h ? 'other-' + h : 'direct';
  }

  var m = /[?&]src=([A-Za-z0-9-]{1,32})(?:&|$)/.exec(window.location.search);
  var src = m ? m[1].toLowerCase() : srcFromReferrer();
  var lang = (document.documentElement.getAttribute('lang') || 'en').slice(0, 2);

  function $(id) { return document.getElementById(id); }

  // Notify email: subject format is fixed for counting ("c5 get notified [src=...]").
  var notify = $('notify-link');
  if (notify) {
    var body = notify.getAttribute('data-body') || '';
    notify.setAttribute('href', 'mailto:ope.kokolabs@gmail.com?subject=' +
      encodeURIComponent('c5 get notified [src=' + src + ']') +
      '&body=' + encodeURIComponent(body + ' [lang=' + lang + ']'));
  }

  // MishMish links: Google Play install referrer (UTM) and App Store campaign token.
  var play = $('mm-play');
  if (play) {
    play.setAttribute('href', 'https://play.google.com/store/apps/details?id=com.sahar.app&referrer=' +
      encodeURIComponent('utm_source=kokolabs&utm_medium=web&utm_campaign=c5-planner&utm_content=' + src));
  }
  var ios = $('mm-ios');
  if (ios) {
    ios.setAttribute('href', 'https://apps.apple.com/app/mishmish-prayer-tracker/id6788795610?ct=' +
      encodeURIComponent('c5-' + src));
  }

  // Keep the channel when switching language (also a referrer-derived one, so the next page
  // does not record its own site as the referrer).
  if (src !== 'direct') {
    var links = document.querySelectorAll('a.keep-src');
    for (var i = 0; i < links.length; i++) {
      var href = links[i].getAttribute('href');
      if (href.indexOf('?') === -1) links[i].setAttribute('href', href + '?src=' + src);
    }
  }

  var btn = $('print-btn');
  if (btn && typeof window.print === 'function') {
    btn.hidden = false;
    btn.addEventListener('click', function () { window.print(); });
  }
})();
