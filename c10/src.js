/* C10 store-page test: channel attribution in the waitlist email subject. */
(function () {
  'use strict';

  function tagNotifyLink() {
    var m = /[?&]src=([A-Za-z0-9-]{1,32})(?:&|$)/.exec(window.location.search);
    var src = m ? m[1].toLowerCase() : 'direct';
    var href = 'mailto:ope.kokolabs@gmail.com?subject=' + encodeURIComponent('C10 waitlist ' + src);
    var links = document.querySelectorAll('a[data-notify]');
    for (var i = 0; i < links.length; i++) {
      links[i].setAttribute('href', href);
    }
  }

  tagNotifyLink();
})();
