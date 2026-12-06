/* Kokolabs C19: CEB 2027 maths self-check for parents (FWB, in French).
 * Runs entirely in the browser: no network requests, no cookies, no storage.
 * Rule from June 2027 (enseignement.be, checked 2026-12-07): at least 50 % in each of the
 * 4 disciplines (français, mathématiques, sciences, formation historique et géographique)
 * AND an arithmetic average of at least 60 %. This page only tests maths, so it can only say
 * where a maths result sits against those two bars; it predicts nothing about the real exam.
 * Questions are original (Kokolabs), not copied from official tests.
 */
(function () {
  'use strict';

  var TOTAL = 10;
  var FLOOR = 5;   // 50 % of 10: the per-discipline minimum
  var AVERAGE = 6; // 60 % of 10: the overall average bar

  var KEY = {
    q1:  { a: 'a', area: 'Nombres', e: 'Après la virgule viennent les dixièmes, puis les centièmes. Dans 4 386,25, le 2 est le chiffre des dixièmes et le 5 celui des centièmes.' },
    q2:  { a: 'c', area: 'Nombres', e: 'Comparez chiffre par chiffre après la virgule : 0,7 = 0,700. Au rang des dixièmes, 7 est plus grand que 6, donc 0,7 est le plus grand, même s\'il a moins de chiffres.' },
    q3:  { a: 'a', area: 'Nombres (fractions)', e: '1/4 = 2/8. Ensemble, ils mangent 3/8 + 2/8 = 5/8. Il reste 8/8 − 5/8 = 3/8.' },
    q4:  { a: 'b', area: 'Nombres (pourcentages)', e: '25 % = un quart. Un quart de 240 € = 60 €, c\'est la réduction. On paie 240 − 60 = 180 €.' },
    q5:  { a: 'b', area: 'Grandeurs (proportionnalité)', e: 'Un cahier coûte 4,50 € ÷ 3 = 1,50 €. Sept cahiers : 7 × 1,50 € = 10,50 €.' },
    q6:  { a: 'b', area: 'Grandeurs (conversions)', e: '1 km = 1 000 m. Donc 2,5 km = 2,5 × 1 000 = 2 500 m.' },
    q7:  { a: 'c', area: 'Grandeurs (aire)', e: 'Aire d\'un rectangle = longueur × largeur = 8 × 5,5 = 44 m². (27 m serait le périmètre : 8 + 5,5 + 8 + 5,5.)' },
    q8:  { a: 'c', area: 'Solides et figures', e: 'Un cube a 6 faces, 8 sommets et 12 arêtes : 4 en haut, 4 en bas et 4 verticales.' },
    q9:  { a: 'b', area: 'Solides et figures', e: 'Un carré a 4 axes de symétrie : les 2 qui passent par le milieu des côtés opposés et les 2 diagonales.' },
    q10: { a: 'b', area: 'Traitement de données', e: 'Moyenne = somme ÷ nombre de notes = (12 + 15 + 9 + 14) ÷ 4 = 50 ÷ 4 = 12,5. C\'est le même calcul que la moyenne du CEB.' }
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

  function grade(ev) {
    if (ev) ev.preventDefault();
    var correct = 0, unanswered = 0;

    IDS.forEach(function (id) {
      var k = KEY[id];
      var c = chosen(id);
      var ok = c === k.a;
      if (ok) correct++;
      if (c === null) unanswered++;

      var box = $('fb-' + id);
      while (box.firstChild) box.removeChild(box.firstChild);
      box.className = 'result ' + (ok ? 'ok' : 'warn');
      box.appendChild(el('div', 'tag', ok ? 'Correct' : (c === null ? 'Sans réponse' : 'À revoir')));
      if (!ok) {
        var lab = document.querySelector('label[for="' + id + k.a + '"]');
        box.appendChild(el('p', null, 'Bonne réponse : ' + (lab ? lab.textContent : k.a.toUpperCase())));
      }
      box.appendChild(el('p', null, k.e));
      box.hidden = false;
    });

    var pct = Math.round(correct / TOTAL * 100);
    var cls, tag, why;
    if (correct >= AVERAGE) {
      cls = 'ok'; tag = 'Au niveau de la barre de 60 %';
      why = 'Sur ces 10 questions, votre enfant atteint au moins 60 %, la moyenne demandée au CEB 2027. Pour réussir, il faudra aussi au moins 50 % en français, en sciences et en histoire-géo, et 60 % de moyenne sur les quatre.';
    } else if (correct >= FLOOR) {
      cls = 'warn'; tag = 'Au-dessus de 50 %, sous 60 %';
      why = 'Ce résultat dépasse le minimum de 50 % demandé dans chaque discipline, mais reste sous la moyenne de 60 %. En 2027, il faudra alors des résultats plus élevés dans les autres disciplines pour que la moyenne atteigne 60 %.';
    } else {
      cls = 'bad'; tag = 'Sous 50 %';
      why = 'Ce résultat est sous le minimum de 50 % demandé dans chaque discipline. Au CEB 2027, un résultat sous 50 % en maths ne remplit pas les conditions, même avec une bonne moyenne ailleurs (le conseil de classe peut toutefois encore accorder le CEB sur dossier).';
    }

    var res = $('results');
    while (res.firstChild) res.removeChild(res.firstChild);
    res.appendChild(el('h2', null, 'Le résultat'));
    var card = el('div', 'result ' + cls);
    card.appendChild(el('div', 'tag', tag));
    card.appendChild(el('p', 'c19-score', correct + ' / ' + TOTAL + ' (' + pct + ' %)'));
    card.appendChild(el('p', null, why));
    card.appendChild(el('p', 'small',
      (unanswered ? unanswered + ' question(s) sans réponse, comptée(s) comme fausse(s). ' : '') +
      'Dix questions ne suffisent pas à prédire un résultat au CEB : utilisez ce score pour repérer les notions à revoir, pas comme un verdict.'));
    res.appendChild(card);
    res.appendChild(el('p', 'small', 'Les explications s\'affichent maintenant sous chaque question.'));
    res.hidden = false;
    res.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // Per-channel attribution, same pattern as /c16/: ?src=<channel> (letters, digits, dash; max 32)
  // goes into the mailto subject. Nothing about the child (answers, score) is put in the e-mail:
  // the waitlist is for parents only.
  function tagNotifyLink() {
    var m = /[?&]src=([A-Za-z0-9-]{1,32})(?:&|$)/.exec(window.location.search);
    var src = m ? m[1].toLowerCase() : 'direct';
    var body = 'Bonjour,\n\nPrévenez-moi quand l\'entraînement CEB 2027 pour les parents sera prêt.\n';
    $('notify-link').setAttribute('href', 'mailto:ope.kokolabs@gmail.com?subject=' +
      encodeURIComponent('C19 [src=' + src + ']') + '&body=' + encodeURIComponent(body));
  }

  $('quiz').addEventListener('submit', grade);
  tagNotifyLink();
})();
