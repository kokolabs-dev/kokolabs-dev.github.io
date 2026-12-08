/* Kokolabs C21: Google Play production access kit.
 * Runs entirely in the browser: no network requests, no cookies, no storage.
 * Rules read on 2026-12-07 from https://support.google.com/googleplay/android-developer/answer/14151465
 * The answer builder only rearranges what the visitor types; it never adds facts.
 */
(function () {
  'use strict';

  var SRC_URL = 'https://support.google.com/googleplay/android-developer/answer/14151465';
  var MIN_TESTERS = 12;
  var DAYS = 14;
  var DAY_MS = 86400000;
  var MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  }
  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }
  function val(id) { return ($(id).value || '').trim(); }
  function lines(id) {
    return val(id).split(/\r?\n/).map(function (s) { return s.trim(); }).filter(function (s) { return s.length > 0; });
  }
  function intVal(id) {
    var v = val(id);
    if (!/^\d+$/.test(v)) return null;
    return parseInt(v, 10);
  }
  function sentence(s) { return /[.!?]$/.test(s) ? s : s + '.'; }
  function missing(what) { return '[add: ' + what + ']'; }

  function result(level, tag, title, paras) {
    var div = el('div', 'result ' + level);
    div.appendChild(el('div', 'tag', tag));
    if (title) div.appendChild(el('strong', null, title));
    paras.forEach(function (p) { div.appendChild(el('p', null, p)); });
    var s = el('p', 'small');
    s.appendChild(document.createTextNode('Source: '));
    var a = el('a', null, 'Google Play Console Help, read 7 December 2026');
    a.href = SRC_URL;
    s.appendChild(a);
    div.appendChild(s);
    return div;
  }

  /* ---------- 1. Does the rule apply? ---------- */
  function checkApplies() {
    var type = $('acct-type').value;
    var when = $('acct-when').value;
    var box = $('applies-result');
    clear(box);
    $('acct-date-box').hidden = (type === 'org');
    if (!type) return;

    if (type === 'org') {
      box.appendChild(result('info', 'Check in your Play Console', 'Organization account',
        ['Google\'s help page describes this rule for personal accounts only and doesn\'t mention organization accounts. ' +
         'Third-party guides say organization accounts are not covered, but we haven\'t confirmed that with Google. ' +
         'Look at your Play Console Dashboard: if it asks you to run a closed test before applying for production, the tracker and answer builder below still help.']));
      return;
    }
    if (type === 'unknown') {
      box.appendChild(result('info', 'Check in your Play Console', 'Account type not known',
        ['You chose personal or organization when you registered as a developer; your Play Console account details show which one. ' +
         'Google\'s rule covers personal accounts created after 13 November 2023.']));
      return;
    }
    // personal
    if (when === 'after') {
      box.appendChild(result('warn', 'Applies to you', 'Personal account created after 13 November 2023',
        ['Before you can publish to production, Google requires a closed test with at least 12 testers opted in continuously for at least 14 days. ' +
         'Then you apply for production access from the Dashboard in Play Console and answer the questions below.',
         'Use the tracker (step 2) to find your earliest apply date.']));
    } else if (when === 'before') {
      box.appendChild(result('ok', 'Probably not', 'Personal account created on or before 13 November 2023',
        ['Google\'s page applies the rule to personal accounts created after 13 November 2023, so by its wording it doesn\'t cover yours. ' +
         'If your Play Console Dashboard still asks for a closed test, follow Play Console.']));
    } else {
      box.appendChild(result('info', 'Check in your Play Console', 'Creation date not known',
        ['The rule covers personal accounts created after 13 November 2023. ' +
         'If you can\'t find the date, your Play Console Dashboard is the reference: Google says you apply for production access there once you meet the testing criteria.']));
    }
  }

  /* ---------- 2. 14-day tracker ---------- */
  function parseISO(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
    if (!m) return null;
    return Date.UTC(+m[1], +m[2] - 1, +m[3]);
  }
  function todayUTC() {
    var n = new Date();
    return Date.UTC(n.getFullYear(), n.getMonth(), n.getDate());
  }
  function fmt(ms) {
    var d = new Date(ms);
    var wd = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'][d.getUTCDay()];
    return wd + ' ' + d.getUTCDate() + ' ' + MONTHS[d.getUTCMonth()] + ' ' + d.getUTCFullYear();
  }

  function runTracker(ev) {
    if (ev) ev.preventDefault();
    var box = $('tracker-result');
    clear(box);
    var start = parseISO(val('start-date'));
    if (start === null) {
      box.appendChild(result('info', 'Missing', 'Enter a date', ['Enter the date from which you had 12 testers opted in without a break.']));
      box.scrollIntoView({ behavior: 'smooth', block: 'start' });
      return;
    }
    var today = todayUTC();
    var apply = start + DAYS * DAY_MS;          // day 15
    var lastTestDay = start + (DAYS - 1) * DAY_MS; // day 14
    var dayNo = Math.round((today - start) / DAY_MS) + 1;
    var left = Math.round((apply - today) / DAY_MS);
    var count = intVal('tester-count');

    var card;
    if (dayNo < 1) {
      card = result('info', 'Not started', 'That date is in the future',
        ['If your 12th tester opts in on ' + fmt(start) + ', the 14 days end on ' + fmt(lastTestDay) +
         ' and your earliest apply date is ' + fmt(apply) + '.']);
    } else if (left > 0) {
      card = result('warn', 'Day ' + dayNo + ' of ' + DAYS, 'Earliest apply date',
        [fmt(apply) + ' (' + left + (left === 1 ? ' day' : ' days') + ' from today).',
         'Day 1 is ' + fmt(start) + ' and day 14 is ' + fmt(lastTestDay) +
         '. Keep all 12 testers opted in until you apply: if one opts out, the 14 days start again for whoever replaces them.']);
    } else {
      card = result('ok', '14 days done', 'You can apply now, if all 12 stayed opted in',
        ['Your 14 days ran from ' + fmt(start) + ' to ' + fmt(lastTestDay) + '; the earliest apply date was ' + fmt(apply) + '.',
         'Google checks the 12 testers who have been opted in for the 14 days before you apply. Apply from the Dashboard in Play Console ("Apply for production").']);
    }
    var big = el('p', 'c21-big', fmt(apply));
    card.insertBefore(big, card.children[2] || null);
    box.appendChild(card);

    if (count !== null) {
      if (count < MIN_TESTERS) {
        box.appendChild(result('bad', 'Below 12', count + ' testers opted in now',
          ['Google needs at least 12 testers opted in continuously. With fewer than 12, the date above doesn\'t hold: your 14 days start on the day you have 12 again.']));
      } else if (count === MIN_TESTERS) {
        box.appendChild(result('warn', 'No margin', 'Exactly 12 testers',
          ['If any one of them opts out before you apply, you drop below 12 and the 14 days start again when you replace them. Testers above the minimum give you a margin.']));
      }
    }
    box.appendChild(el('p', 'small', 'Dates use your device\'s date. Google doesn\'t say which time zone it counts in, so if your 12th tester joined late in the day, applying one day later is safer.'));
    box.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  /* ---------- 3. Answer builder ---------- */
  function bullets(arr) { return arr.map(function (s) { return '- ' + s; }).join('\n'); }

  function buildAnswers() {
    var name = val('b-name') || 'Our app';
    var n = intVal('b-testers');
    var recruit = val('b-recruit');
    var coverage = $('b-coverage').value;
    var used = val('b-used');
    var unused = val('b-unused');
    var usage = val('b-usage');
    var expected = val('b-expected');
    var diff = val('b-diff');
    var fbHow = val('b-fb-how');
    var fbCount = intVal('b-fb-count');
    var fbPoints = lines('b-fb-points');
    var audience = val('b-audience');
    var does = val('b-does');
    var different = val('b-different');
    var changes = lines('b-changes');
    var noChangeWhy = val('b-nochange-why');
    var ready = lines('b-ready');

    var out = [];

    // About your closed test
    var a1 = [];
    a1.push(n !== null ? n + ' testers opted in to our closed test.' : missing('number of testers who opted in'));
    a1.push(recruit ? 'We recruited them through: ' + sentence(recruit) : missing('how you recruited your testers'));
    out.push({ section: 'About your closed test',
      q: 'Recruiting testers (Play Console asks you to select how easy it was; use this text if the form asks for details)',
      text: a1.join('\n'),
      warn: (n !== null && n < MIN_TESTERS) ? 'You entered fewer than 12 testers. Google requires at least 12.' : '' });

    var a2 = [];
    var covText = { all: 'Testers used all the main features of the app.', most: 'Testers used most of the app\'s features.', some: 'Testers used some of the app\'s features.' };
    a2.push(coverage ? covText[coverage] : missing('whether testers used all features'));
    a2.push(used ? 'Features they used: ' + sentence(used) : missing('which features testers used'));
    if (unused) a2.push('Used little or not at all: ' + sentence(unused));
    else if (coverage === 'most' || coverage === 'some') a2.push(missing('which features were used little or not at all, and why'));
    out.push({ section: '', q: 'Whether testers used all available app features', text: a2.join('\n') });

    var a3 = [];
    a3.push('How testers used the app: ' + (usage ? sentence(usage) : missing('how testers used the app')));
    a3.push('How we expect production users to use it: ' + (expected ? sentence(expected) : missing('expected real-user behaviour')));
    a3.push('Differences we observed: ' + (diff ? sentence(diff) : missing('the differences you saw, or why you saw none')));
    out.push({ section: '', q: 'Whether tester usage matched expected production user behavior, including details on any observed differences', text: a3.join('\n') });

    var a4 = [];
    a4.push('How we collected feedback: ' + (fbHow ? sentence(fbHow) : missing('how you collected feedback')));
    if (fbCount !== null) a4.push('We received ' + fbCount + (fbCount === 1 ? ' piece' : ' pieces') + ' of feedback.');
    a4.push(fbPoints.length ? 'Main points:\n' + bullets(fbPoints) : missing('the main feedback points'));
    out.push({ section: '', q: 'Summarize the feedback received from testers and describe how feedback was collected', text: a4.join('\n') });

    // About your app
    out.push({ section: 'About your app or game', q: 'Specify the target audience for your app or game. Be as specific as possible',
      text: audience ? sentence(audience) : missing('who the app is for, as specifically as you can') });

    var a6 = [];
    a6.push('What ' + name + ' does: ' + (does ? sentence(does) : missing('what the app lets people do')));
    if (different) a6.push('Why it is useful: ' + sentence(different));
    out.push({ section: '', q: 'Describe your app or game value proposition', text: a6.join('\n') });

    // About your production readiness
    var a7;
    if (changes.length) a7 = 'Changes we made based on the closed test:\n' + bullets(changes);
    else if (noChangeWhy) a7 = 'We made no changes based on the closed test. Reason: ' + sentence(noChangeWhy);
    else a7 = missing('the changes you made, or why you made none');
    out.push({ section: 'About your production readiness', q: 'Describe any changes made to your app or game based on what you learned from your closed test', text: a7 });

    out.push({ section: '', q: 'Describe how you determined that your app or game was ready for production',
      text: ready.length ? 'How we decided the app was ready for production:\n' + bullets(ready) : missing('the checks that told you the app was ready') });

    return out;
  }

  function copyText(text, status) {
    function done(ok) { status.textContent = ok ? 'Copied.' : 'Copy failed: select the text and copy it by hand.'; }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(fallback(text)); });
    } else {
      done(fallback(text));
    }
  }
  function fallback(text) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.className = 'c21-offscreen';
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    document.body.removeChild(ta);
    return ok;
  }

  function runBuilder(ev) {
    if (ev) ev.preventDefault();
    var box = $('builder-result');
    clear(box);
    box.appendChild(el('h2', null, 'Your answers'));
    var answers = buildAnswers();
    var gaps = answers.filter(function (a) { return a.text.indexOf('[add:') !== -1; }).length;
    box.appendChild(el('p', null, gaps
      ? gaps + ' of ' + answers.length + ' answers still contain [add: …] gaps. Fill them in above and build again, or edit after pasting.'
      : 'All ' + answers.length + ' answers are built from your own words. Read each one before you paste it.'));

    answers.forEach(function (a) {
      if (a.section) box.appendChild(el('h3', 'c21-section-title', a.section));
      var gap = a.text.indexOf('[add:') !== -1;
      var card = el('div', 'result c21-answer ' + (gap ? 'warn' : 'ok'));
      card.appendChild(el('div', 'tag', gap ? 'Has gaps' : 'Ready to copy'));
      card.appendChild(el('strong', null, '"' + a.q + '"'));
      card.appendChild(el('div', 'c21-text', a.text));
      if (a.warn) card.appendChild(el('p', null, a.warn));
      var meta = el('div', 'c21-meta');
      var btn = el('button', 'btn secondary', 'Copy');
      btn.type = 'button';
      var status = el('span', 'small', a.text.length + ' characters');
      status.setAttribute('aria-live', 'polite');
      btn.addEventListener('click', function () { copyText(a.text, status); });
      meta.appendChild(btn);
      meta.appendChild(status);
      card.appendChild(meta);
      box.appendChild(card);
    });
    box.appendChild(el('p', 'small', 'The install range and the "how easy was recruiting" option are choices in Play Console: pick them yourself. Nothing you typed has left your browser.'));
    box.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  /* ---------- Waitlist link: per-channel attribution ---------- */
  // ?src=<channel> (letters, digits, dash; max 32) goes into the mailto subject. No answers are included.
  function tagNotifyLink() {
    var m = /[?&]src=([A-Za-z0-9-]{1,32})(?:&|$)/.exec(window.location.search);
    var src = m ? m[1].toLowerCase() : 'direct';
    var body = 'Hi,\n\nPlease add me to the waitlist for a human review of my Google Play production access answers.\n\n' +
      'Where I am (optional): checking if the rule applies / closed test running / ready to apply / applied and was asked to test more\n';
    $('notify-link').setAttribute('href', 'mailto:ope.kokolabs@gmail.com?subject=' +
      encodeURIComponent('C21 human review waitlist [src=' + src + ']') + '&body=' + encodeURIComponent(body));
  }

  $('acct-type').addEventListener('change', checkApplies);
  $('acct-when').addEventListener('change', checkApplies);
  $('applies-form').addEventListener('submit', function (e) { e.preventDefault(); checkApplies(); });
  $('tracker-form').addEventListener('submit', runTracker);
  $('builder-form').addEventListener('submit', runBuilder);
  checkApplies();
  tagNotifyLink();
})();
