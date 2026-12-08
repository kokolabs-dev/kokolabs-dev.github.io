/* MishMish FR feature waitlist (/mm-fr/).
 * Runs entirely in the browser: no network requests, no storage, no cookies.
 * 1. Per-channel attribution: ?src=<channel> (letters, digits, dash; max 32).
 * 2. The sign-up button points either to the brand mailbox's Google Form (once the coordinator
 *    has filled data-form / data-entry-* on #mmfr-cta) with the choice and src pre-filled, or,
 *    until then, to an e-mail whose subject is fixed for counting:
 *    "mm-fr liste [choix=A|B|AB|non-choisi] [src=...]".
 * 3. The App Store link carries the campaign token ct=mmfr-<src>.
 */
(function () {
  'use strict';

  var m = /[?&]src=([A-Za-z0-9-]{1,32})(?:&|$)/.exec(window.location.search);
  var src = m ? m[1].toLowerCase() : 'direct';

  function $(id) { return document.getElementById(id); }

  var cta = $('mmfr-cta');
  var note = $('mmfr-cta-note');
  var radios = document.querySelectorAll('input[name="mmfr-choice"]');

  var FORM_RE = /^https:\/\/docs\.google\.com\/forms\/d\/e\/[A-Za-z0-9_-]+\/viewform$/;
  var ENTRY_RE = /^entry\.[0-9]+$/;

  function chosen() {
    for (var i = 0; i < radios.length; i++) {
      if (radios[i].checked) return radios[i];
    }
    return null;
  }

  function update() {
    if (!cta) return;
    var c = chosen();
    var form = cta.getAttribute('data-form') || '';
    var eChoice = cta.getAttribute('data-entry-choice') || '';
    var eSrc = cta.getAttribute('data-entry-src') || '';

    if (FORM_RE.test(form)) {
      var q = '?usp=pp_url';
      if (ENTRY_RE.test(eSrc)) q += '&' + eSrc + '=' + encodeURIComponent(src);
      if (c && ENTRY_RE.test(eChoice)) q += '&' + eChoice + '=' + encodeURIComponent(c.getAttribute('data-form-value'));
      cta.setAttribute('href', form + q);
      cta.setAttribute('target', '_blank');
      cta.setAttribute('rel', 'noopener');
      if (note && note.getAttribute('data-form-note')) note.textContent = note.getAttribute('data-form-note');
    } else {
      var code = c ? c.value : 'non-choisi';
      var body = (cta.getAttribute('data-body') || '') + '\n[choix=' + code + '] [src=' + src + ']';
      cta.setAttribute('href', 'mailto:ope.kokolabs@gmail.com?subject=' +
        encodeURIComponent('mm-fr liste [choix=' + code + '] [src=' + src + ']') +
        '&body=' + encodeURIComponent(body));
    }
  }

  for (var i = 0; i < radios.length; i++) radios[i].addEventListener('change', update);
  update();

  var ios = $('mm-ios');
  if (ios) {
    ios.setAttribute('href', 'https://apps.apple.com/fr/app/mishmish-suivi-des-pri%C3%A8res/id6788795610?ct=' +
      encodeURIComponent('mmfr-' + src));
  }
})();
