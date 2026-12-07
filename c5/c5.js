/* Kokolabs Ramadan 2027 planner (c5).
 * Runs entirely in the browser: no network requests, no storage, no cookies.
 * 1. Per-channel attribution: ?src=<channel> (lowercase letters, digits, dash; 1-40 chars;
 *    anything else counts as "direct") is added to the notify email subject, the MishMish
 *    store links (App Store ct=c5-<src>, Google Play utm_content=<src>; every other
 *    parameter such as pt= or mt=8 is kept) and the language links.
 *    With JavaScript off, the static links in the HTML (src=direct) are used unchanged.
 * 2. Shows the "Print / Save as PDF" button (hidden when JavaScript is off; the browser's
 *    own Print command produces the same result).
 */
(function () {
  'use strict';

  var m = /[?&]src=([a-z0-9-]{1,40})(?:&|$)/.exec(window.location.search);
  var src = m ? m[1] : 'direct';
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
  // Only the one value is replaced; the rest of each static href stays as written in the HTML.
  var play = $('mm-play');
  if (play) {
    play.setAttribute('href', play.getAttribute('href')
      .replace(/(utm_content%3D)[a-z0-9-]*/, '$1' + src));
  }
  var ios = $('mm-ios');
  if (ios) {
    ios.setAttribute('href', ios.getAttribute('href')
      .replace(/([?&]ct=)[^&#]*/, '$1c5-' + src));
  }

  // Keep the channel when switching language.
  if (m) {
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
