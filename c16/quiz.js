/* Kokolabs C16: mini examen blanc (permis B, Belgique, en français).
 * Runs entirely in the browser: no network requests, no cookies, no storage.
 * Scoring mirrors the official rule, scaled from 50 to 20 questions (see SCORING below and index.html).
 * Official sources checked on 2026-12-06 (listed in index.html and sources.md).
 */
(function () {
  'use strict';

  // Official rule (50 questions): max 50 points, pass at 41 or more.
  // A wrong answer costs 1 point; a wrong answer on a serious infraction (3rd or 4th degree,
  // or exceeding the speed limit) costs 5 points (be.brussels). Two wrong answers on such
  // questions mean failure regardless of the score (be.brussels; AR 23/03/1998, annexe 4, as on Wallex).
  //
  // SCALING to 20 questions (factor 20/50 = 0.4):
  //   pass mark   41/50 = 82 %  -> 0.82 x 20 = 16.4 -> 17/20 (rounded up, because 16/20 = 80 % is below 82 %)
  //   serious     5/50  = 10 %  -> 0.10 x 20 = 2 points
  //   ordinary    1 point (kept: one question is one point in both formats)
  //   2 serious mistakes = fail (kept as is: it is a count of mistakes, not a share of points)
  var SCORING = { total: 20, pass: 17, ordinary: 1, serious: 2, seriousFailCount: 2 };

  var BASE = 'AR du 1er décembre 1975 (Code de la route), ';
  var KEY = {
    q1:  { a: 'b', s: false, art: 'art. 12.3.1', e: 'Sans signalisation, on cède le passage à celui qui vient de droite. La largeur de la route ne change rien.' },
    q2:  { a: 'b', s: true,  art: 'art. 11.1', e: 'En agglomération, la vitesse est limitée à 50 km/h, sauf panneau contraire (par exemple une zone 30, très fréquente, notamment à Bruxelles).' },
    q3:  { a: 'b', s: false, art: 'art. 12.4', e: 'Celui qui quitte une place de stationnement doit céder le passage aux autres usagers. Le clignoteur annonce la manœuvre, il ne donne pas la priorité.' },
    q4:  { a: 'b', s: true,  art: 'art. 40.4.2', e: 'Sans feux ni agent, vous approchez du passage à allure modérée et cédez le passage aux piétons qui y sont engagés ou sur le point de s\'y engager.' },
    q5:  { a: 'b', s: false, art: 'art. 8.4', e: 'Sauf à l\'arrêt ou en stationnement, le conducteur ne peut pas utiliser un téléphone en le tenant en main.' },
    q6:  { a: 'a', s: false, art: 'art. 2.39 et art. 67.3 (signal B1)', e: 'Les accès d\'un rond-point portent un signal B1 ou B5 : celui qui entre cède le passage à ceux qui circulent sur l\'anneau. La priorité de droite ne joue pas ici.' },
    q7:  { a: 'b', s: true,  art: 'art. 11.2, 1° a)', e: 'Sur autoroute, la limite générale pour une voiture est de 120 km/h, sauf panneau contraire.' },
    q8:  { a: 'b', s: false, art: 'art. 35.1.1', e: 'Le conducteur et les passagers portent la ceinture à toutes les places qui en sont équipées, à l\'avant comme à l\'arrière.' },
    q9:  { a: 'b', s: true,  art: 'art. 61.1, 1°', e: 'Le feu rouge interdit de franchir la ligne d\'arrêt, à toute heure et même sans aucune circulation.' },
    q10: { a: 'a', s: false, art: 'art. 38', e: 'Dès qu\'un véhicule prioritaire s\'annonce par ses feux bleus et son avertisseur spécial, tout usager doit immédiatement dégager et lui céder le passage.' },
    q11: { a: 'b', s: false, art: 'art. 24, 4°', e: 'L\'arrêt et le stationnement sont interdits sur un passage pour piétons et à moins de 5 mètres avant celui-ci.' },
    q12: { a: 'a', s: true,  art: 'art. 22bis, 3°', e: 'Dans une zone résidentielle ou de rencontre, la vitesse est limitée à 20 km/h.' },
    q13: { a: 'b', s: false, art: 'art. 25.1, 1°', e: 'Le stationnement est interdit à moins de 1 mètre devant ou derrière un autre véhicule à l\'arrêt ou en stationnement.' },
    q14: { a: 'b', s: false, art: 'art. 51.2', e: 'Le triangle se place à au moins 30 mètres du véhicule sur une route ordinaire (100 mètres sur autoroute), visible à environ 50 mètres.' },
    q15: { a: 'b', s: true,  art: 'art. 17.2, 3°', e: 'Dépasser par la gauche un véhicule à plus de deux roues est interdit à l\'approche du sommet d\'une côte quand la visibilité est insuffisante.' },
    q16: { a: 'b', s: false, art: 'art. 61.1, 2°', e: 'Le feu orange fixe interdit de franchir la ligne d\'arrêt, sauf si vous en êtes si près que vous ne pouvez plus vous arrêter sans danger.' },
    q17: { a: 'a', s: false, art: 'art. 40.2 et art. 40.3.1', e: 'Près d\'enfants, on redouble de prudence, et on modère sa vitesse pour longer un bus à l\'arrêt dont des passagers descendent.' },
    q18: { a: 'a', s: true,  art: 'art. 22quater', e: 'Dans une zone délimitée par les signaux F4a (début) et F4b (fin), la vitesse est limitée à 30 km/h.' },
    q19: { a: 'b', s: false, art: 'art. 10.1, 1°', e: 'La limite affichée est un maximum : vous réglez votre vitesse selon la visibilité, la météo et la circulation, même bien en dessous.' },
    q20: { a: 'b', s: false, art: 'art. 40ter', e: 'Pour dépasser un cycliste en agglomération, vous laissez une distance latérale d\'au moins 1 mètre.' }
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
    var ordWrong = 0, serWrong = 0, unanswered = 0;

    IDS.forEach(function (id) {
      var k = KEY[id];
      var c = chosen(id);
      var ok = c === k.a;
      if (c === null) unanswered++;
      if (!ok) { if (k.s) serWrong++; else ordWrong++; }

      var box = $('fb-' + id);
      while (box.firstChild) box.removeChild(box.firstChild);
      box.className = 'result ' + (ok ? 'ok' : (k.s ? 'bad' : 'warn'));
      var tag = ok ? 'Correct' : (c === null ? 'Sans réponse' : 'Erreur');
      if (k.s) tag += ' · question « faute grave »';
      box.appendChild(el('div', 'tag', tag));
      if (!ok) {
        var lab = document.querySelector('label[for="' + id + k.a + '"]');
        box.appendChild(el('p', null, 'Bonne réponse : ' + (lab ? lab.textContent : k.a.toUpperCase())));
      }
      box.appendChild(el('p', null, k.e));
      box.appendChild(el('p', 'small', 'Base : ' + BASE + k.art + '.'));
      box.hidden = false;
    });

    var points = SCORING.total - ordWrong * SCORING.ordinary - serWrong * SCORING.serious;
    if (points < 0) points = 0;
    var seriousFail = serWrong >= SCORING.seriousFailCount;
    var pass = !seriousFail && points >= SCORING.pass;
    lastScore = points;

    var res = $('results');
    while (res.firstChild) res.removeChild(res.firstChild);
    res.appendChild(el('h2', null, 'Votre résultat'));
    var card = el('div', 'result ' + (pass ? 'ok' : 'bad'));
    card.appendChild(el('div', 'tag', pass ? 'Réussi (selon la règle appliquée)' : 'Pas encore réussi'));
    card.appendChild(el('p', 'c16-score', points + ' / ' + SCORING.total));
    var why;
    if (seriousFail) {
      why = serWrong + ' erreurs sur des questions « faute grave ». À l\'examen officiel, 2 erreurs de ce type suffisent pour échouer, quel que soit le score.';
    } else if (pass) {
      why = 'Il faut au moins ' + SCORING.pass + '/20 (l\'équivalent de 41/50) et moins de 2 erreurs sur des questions « faute grave ».';
    } else {
      why = 'Il faut au moins ' + SCORING.pass + '/20, l\'équivalent de 41/50 à l\'examen officiel.';
    }
    card.appendChild(el('p', null, why));
    card.appendChild(el('p', 'small',
      'Détail : ' + ordWrong + ' erreur(s) ordinaire(s) × 1 point, ' + serWrong + ' erreur(s) « faute grave » × 2 points' +
      (unanswered ? ' (dont ' + unanswered + ' question(s) sans réponse, comptées comme erreurs)' : '') +
      '. Un mini examen de 20 questions ne prédit pas votre résultat à l\'examen officiel.'));
    res.appendChild(card);
    res.appendChild(el('p', 'small', 'Les corrections et la base légale de chaque question s\'affichent maintenant sous chaque question.'));
    res.hidden = false;
    tagNotifyLink();
    res.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // Per-channel attribution: ?src=<channel> (letters, digits, dash; max 32) goes into the mailto subject.
  // The quiz answers are never sent; the score is only pre-filled in the e-mail body, which the visitor sees and can edit.
  // Cookie-free fallback when no ?src= is given: derive the channel from document.referrer's
  // host only (search-google, search-bing, search-duckduckgo, other-<host>, or direct). Nothing is stored or sent.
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

  function tagNotifyLink() {
    var m = /[?&]src=([A-Za-z0-9-]{1,32})(?:&|$)/.exec(window.location.search);
    var src = m ? m[1].toLowerCase() : srcFromReferrer();
    var body = 'Bonjour,\n\nPrévenez-moi du lancement de l\'entraînement complet.\n\n' +
      (lastScore !== null ? 'Mon score au mini examen : ' + lastScore + '/20\n' : '') +
      'Région de mon examen (facultatif) : Wallonie / Bruxelles\n' +
      'Date prévue de mon examen (facultatif) :\n';
    $('notify-link').setAttribute('href', 'mailto:ope.kokolabs@gmail.com?subject=' +
      encodeURIComponent('C16 [src=' + src + ']') + '&body=' + encodeURIComponent(body));
  }

  $('quiz').addEventListener('submit', grade);
  tagNotifyLink();
})();
