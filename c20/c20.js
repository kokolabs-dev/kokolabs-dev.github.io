/* Kokolabs C20: oefentest maatschappelijke oriëntatie (MO), inburgering Vlaanderen (in het Nederlands).
 * Runs entirely in the browser: no network requests (CSP connect-src 'none'), no cookies, no storage.
 * Every question is based on an official text; sources are listed next to each question and in the
 * answer key in index.html (read 2026-12-08).
 * No pass/fail verdict: the official pass rules were not confirmed in a primary text we could read,
 * and 12 questions cannot predict the real result.
 */
(function () {
  'use strict';

  var BVR = 'Besluit Vlaamse Regering 29/01/2016 (inburgering), ';
  var KEY = {
    q1:  { a: 'a', src: BVR + 'art. 24, 2°, c): “gelijkheid van man en vrouw”.', e: 'Mannen en vrouwen hebben dezelfde rechten en kansen, ook op het werk.' },
    q2:  { a: 'b', src: BVR + 'art. 24, 2°, b) “neutraliteit van de overheid” en d) “scheiding tussen Kerk en Staat”.', e: 'De overheid is neutraal: ze behandelt iedereen op dezelfde manier, wat je godsdienst of overtuiging ook is.' },
    q3:  { a: 'c', src: BVR + 'art. 24, 2°, f): “vrijheid van meningsuiting”.', e: 'Je mag je mening uiten, ook kritiek op de regering, binnen de grenzen van de wet. Dat geldt niet alleen voor Belgen.' },
    q4:  { a: 'a', src: BVR + 'art. 24, 2°, g): “respect voor seksuele diversiteit”.', e: 'Mensen kiezen zelf van wie ze houden. Van jou wordt respect verwacht.' },
    q5:  { a: 'b', src: BVR + 'art. 24, 2°, e): “beginsel van non-discriminatie”.', e: 'Iemand weigeren omwille van zijn afkomst gaat in tegen het principe van non-discriminatie.' },
    q6:  { a: 'c', src: BVR + 'art. 24, 2°, a): “scheiding van de machten”.', e: 'De wetgevende, de uitvoerende en de rechterlijke macht zijn gescheiden. Niet de regering of de burgemeester, maar een onafhankelijke rechter oordeelt.' },
    q7:  { a: 'a', src: BVR + 'art. 24, 4°: bereid zijn “om dat gedrag aan te passen als het in tegenspraak is met de wetgeving”.', e: 'De wet geldt voor iedereen, ook thuis. Gedrag dat tegen de wet ingaat, pas je aan.' },
    q8:  { a: 'a', src: 'vlaanderen.be, Compulsory education: “A child becomes subject to compulsory education on 1 September of the calender year in which they become 5 years old.”', e: 'De leerplicht begint op 1 september van het jaar waarin je kind 5 wordt. Leerplicht is geen schoolplicht: huisonderwijs kan ook.' },
    q9:  { a: 'b', src: '112.be: “Bel 112 voor ziekenwagen & brandweer in België”.', e: 'Voor brandweer en ziekenwagen bel je 112. Het nummer is gratis.' },
    q10: { a: 'a', src: '112.be: “Bel 101 voor dringende politiehulp in België”.', e: 'Voor dringende politiehulp bel je 101.' },
    q11: { a: 'b', src: 'vlaanderen.be, Guidance for newcomers: “attend at least 80% of all classes”.', e: 'Wie verplicht is tot inburgering, moet minstens 80% van de lessen bijwonen.' },
    q12: { a: 'c', src: BVR + 'art. 27, § 1: “De gestandaardiseerde test maatschappelijke oriëntatie wordt aangeboden in de moeder- of contacttaal van de inburgeraar.”', e: 'De test is in je moedertaal of in een contacttaal die je goed begrijpt.' }
  };
  var IDS = Object.keys(KEY);

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  }
  function chosen(id) {
    var r = document.querySelector('input[name="' + id + '"]:checked');
    return r ? r.value : null;
  }

  var lastScore = null;

  function grade(ev) {
    if (ev) ev.preventDefault();
    var right = 0, unanswered = 0;

    IDS.forEach(function (id) {
      var k = KEY[id];
      var c = chosen(id);
      var ok = c === k.a;
      if (ok) right++;
      if (c === null) unanswered++;

      var box = $('fb-' + id);
      while (box.firstChild) box.removeChild(box.firstChild);
      box.className = 'result ' + (ok ? 'ok' : (c === null ? 'warn' : 'bad'));
      box.appendChild(el('div', 'tag', ok ? 'Juist' : (c === null ? 'Geen antwoord' : 'Fout')));
      if (!ok) {
        var lab = document.querySelector('label[for="' + id + k.a + '"]');
        box.appendChild(el('p', null, 'Juist antwoord: ' + (lab ? lab.textContent : k.a.toUpperCase())));
      }
      box.appendChild(el('p', null, k.e));
      box.appendChild(el('p', 'small', 'Bron: ' + k.src));
      box.hidden = false;
    });

    lastScore = right;
    var res = $('results');
    while (res.firstChild) res.removeChild(res.firstChild);
    res.appendChild(el('h2', null, 'Jouw resultaat'));
    var card = el('div', 'result info');
    card.appendChild(el('div', 'tag', 'Oefenscore'));
    card.appendChild(el('p', 'c20-score', right + ' / ' + IDS.length));
    card.appendChild(el('p', null, 'Je had ' + right + ' van de ' + IDS.length + ' vragen juist' +
      (unanswered ? ' (' + unanswered + ' zonder antwoord)' : '') + '. De uitleg en de bron staan nu onder elke vraag.'));
    card.appendChild(el('p', 'small', 'Dit is een oefening, geen voorspelling: de echte test heeft andere vragen, is in je eigen taal of een contacttaal, en telt ook de evaluatie tijdens de les mee.'));
    res.appendChild(card);
    res.hidden = false;
    tagNotifyLink();
    res.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // Per-channel attribution: ?src=<channel> (letters, digits, dash; max 32) goes into the mailto subject.
  // Answers are never sent; the score is only pre-filled in the e-mail body, which the visitor sees and can edit.
  function tagNotifyLink() {
    var m = /[?&]src=([A-Za-z0-9-]{1,32})(?:&|$)/.exec(window.location.search);
    var src = m ? m[1].toLowerCase() : 'direct';
    var body = 'Hallo,\n\nZet me op de wachtlijst voor meer oefensets maatschappelijke oriëntatie.\n\n' +
      (lastScore !== null ? 'Mijn score op de oefentest: ' + lastScore + '/' + IDS.length + '\n' : '') +
      'In welke taal leg ik de test af (niet verplicht):\n' +
      'Datum van mijn test (niet verplicht):\n';
    $('notify-link').setAttribute('href', 'mailto:ope.kokolabs@gmail.com?subject=' +
      encodeURIComponent('C20 wachtlijst [src=' + src + ']') + '&body=' + encodeURIComponent(body));
  }

  $('quiz').addEventListener('submit', grade);
  tagNotifyLink();
})();
