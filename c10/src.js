/* C10 store-page test: first-party, no network requests, no storage, no cookies.
   Adds the visit source (?src=<platform>-<video>) and the page variant to the
   Google Form link as a pre-filled answer, so form responses can be attributed.
   Does nothing until the coordinator replaces the placeholders C10_FORM_URL and
   C10_FORM_SRC_ENTRY (the form's "entry.NNNN" id of the source question). */
(function () {
  var m = /[?&]src=([A-Za-z0-9_-]{1,40})(?:&|$)/.exec(window.location.search);
  var src = m ? m[1].toLowerCase() : "direct";
  var links = document.querySelectorAll("a[data-form]");
  for (var i = 0; i < links.length; i++) {
    var a = links[i];
    var href = a.getAttribute("href") || "";
    var entry = a.getAttribute("data-src-entry") || "";
    var variant = a.getAttribute("data-variant") || "a";
    if (href.indexOf("https://docs.google.com/forms/") !== 0) continue;
    if (!/^entry\.[0-9]+$/.test(entry)) continue;
    var sep = href.indexOf("?") === -1 ? "?" : "&";
    a.setAttribute("href", href + sep + "usp=pp_url&" + entry + "=" + encodeURIComponent(variant + "_" + src));
  }
})();
