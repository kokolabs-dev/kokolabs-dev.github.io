/* Kokolabs Hajj 2027 calendar (c22).
 * Runs entirely in the browser: no network requests, no storage, no cookies.
 * Per-channel attribution: ?src=<channel> (letters, digits, dash; max 32) is put into the
 * reminder email subject ("C22 rappel [src=<src>]", fixed format for counting, same in FR and EN)
 * and kept on the language link. Without JavaScript the link still works with src=direct.
 */
(function () {
  'use strict';

  var m = /[?&]src=([A-Za-z0-9-]{1,32})(?:&|$)/.exec(window.location.search);
  var src = m ? m[1].toLowerCase() : 'direct';
  var lang = (document.documentElement.getAttribute('lang') || 'fr').slice(0, 2);

  var notify = document.getElementById('notify-link');
  if (notify) {
    var body = notify.getAttribute('data-body') || '';
    notify.setAttribute('href', 'mailto:ope.kokolabs@gmail.com?subject=' +
      encodeURIComponent('C22 rappel [src=' + src + ']') +
      '&body=' + encodeURIComponent(body + ' [lang=' + lang + ']'));
  }

  if (m) {
    var links = document.querySelectorAll('a.keep-src');
    for (var i = 0; i < links.length; i++) {
      var href = links[i].getAttribute('href');
      if (href.indexOf('?') === -1) links[i].setAttribute('href', href + '?src=' + src);
    }
  }
})();
