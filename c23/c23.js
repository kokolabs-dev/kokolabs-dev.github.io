/* Kokolabs US app store age-law checker (c23).
 * Runs entirely in the browser: no network requests, no storage, no cookies.
 * Rules checked against official sources on 2026-12-08 (sources listed in index.html, table "The rules this checker uses").
 * Not legal advice.
 */
(function () {
  'use strict';

  var SRC = {
    tx: 'https://developer.apple.com/news/?id=sg176nne',
    txCourt: 'https://www.supremecourt.gov/docket/docketfiles/html/public/25A1390.html',
    ut: 'https://le.utah.gov/xcode/Title13/Chapter76/C13-76-S202_2026031820260318.html',
    la: 'https://www.legis.la.gov/Legis/Law.aspx?d=1428945',
    ca: 'https://leginfo.legislature.ca.gov/faces/billNavClient.xhtml?bill_id=202520260AB1043',
    play: 'https://developer.android.com/distribute/age-appropriate-experiences/regional-protections',
    apple: 'https://developer.apple.com/support/age-assurance',
    playApi: 'https://developer.android.com/google/play/age-signals/overview'
  };

  // Dates (ISO). Texas: Apple applies SB 2420 to new Texas accounts from 2026-06-04 (Fifth Circuit stay of the injunction).
  var D = {
    tx: '2026-06-04',
    ca: '2027-01-01',
    caCatchup: '2027-07-01', // Cal. Civ. Code 1798.502(a)/(b) as amended by AB 1856: before this date for devices set up / apps downloaded before ca
    ut: '2027-05-06',
    la: '2027-07-01'
  };

  function $(id) { return document.getElementById(id); }

  function todayUTC() {
    var n = new Date();
    return Date.UTC(n.getFullYear(), n.getMonth(), n.getDate());
  }
  function daysUntil(iso) {
    var p = iso.split('-');
    return Math.round((Date.UTC(+p[0], +p[1] - 1, +p[2]) - todayUTC()) / 86400000);
  }
  var MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  function fmt(iso) {
    var p = iso.split('-');
    return (+p[2]) + ' ' + MONTHS[+p[1] - 1] + ' ' + p[0];
  }
  function when(iso) {
    var n = daysUntil(iso);
    if (n > 1) return 'from ' + fmt(iso) + ' (' + n + ' days left)';
    if (n === 1) return 'from ' + fmt(iso) + ' (tomorrow)';
    if (n === 0) return 'from today, ' + fmt(iso);
    return 'since ' + fmt(iso);
  }

  // level: bad | warn | ok | info. bullets: optional array of strings.
  function item(level, tag, title, text, srcUrl, bullets) {
    var div = document.createElement('div');
    div.className = 'result ' + level;
    var t = document.createElement('div');
    t.className = 'tag';
    t.textContent = tag;
    var h = document.createElement('strong');
    h.textContent = title;
    var p = document.createElement('p');
    p.textContent = text;
    div.appendChild(t);
    div.appendChild(h);
    div.appendChild(p);
    if (bullets && bullets.length) {
      var ul = document.createElement('ul');
      bullets.forEach(function (b) {
        var li = document.createElement('li');
        li.textContent = b;
        ul.appendChild(li);
      });
      div.appendChild(ul);
    }
    if (srcUrl) {
      var s = document.createElement('p');
      s.className = 'small';
      s.appendChild(document.createTextNode('Official source: '));
      var a = document.createElement('a');
      a.href = srcUrl;
      a.textContent = srcUrl.replace('https://', '');
      s.appendChild(a);
      div.appendChild(s);
    }
    return { level: level, el: div };
  }

  function stateLevel(iso) {
    var n = daysUntil(iso);
    if (n <= 0) return { level: 'warn', tag: 'Applies now' };
    if (n <= 183) return { level: 'warn', tag: 'Starts in ' + n + (n === 1 ? ' day' : ' days') };
    return { level: 'info', tag: 'Coming in ' + iso.slice(0, 4) };
  }

  function texas(ios, play, iap) {
    var st = stateLevel(D.tx);
    var parts = ['Texas SB 2420 has been enforceable since ' + fmt(D.tx) +
      ', while the state\'s appeal is pending (the US Supreme Court refused to lift the Fifth Circuit\'s stay on 6 July 2026; no appeal decision as of 8 December 2026).'];
    if (ios) {
      parts.push('Apple: new Apple Accounts in Texas need age checks and parent consent for minors\' downloads' +
        (iap ? ', In-App Purchases' : '') + ' and significant app changes; parents can revoke consent. You request age categories with the Declared Age Range API and decide when a change is significant.');
    }
    if (play) {
      parts.push('Google: Google Play verifies the ages of eligible Texas users, and the Play Age Signals API returns age range and significant-change approval signals.');
    }
    return item(st.level, st.tag, 'Texas: App Store Accountability Act (SB 2420)', parts.join(' '), SRC.tx);
  }

  function california(ios, play) {
    var st = stateLevel(D.ca);
    var parts = ['California\'s Digital Age Assurance Act (AB 1043, amended in 2026 by AB 1856) starts ' + when(D.ca) +
      '. Operating systems and app stores send an age-range signal to apps; a developer that receives a signal is treated as knowing that user\'s age range.' +
      ' Catch-up deadline: if your app was last updated on or after 1 January 2026 and a user downloaded it before ' + fmt(D.ca) +
      ', and you have not yet requested a signal for that user, request one from the app store or operating system before ' + fmt(D.caCatchup) + '.'];
    if (play) parts.push('Google says the Play Age Signals API returns age range information for California users on a mandatory basis starting January 2027.');
    if (ios) parts.push('Apple\'s age assurance page does not name California; its Declared Age Range API returns legal age categories where a law requires it.');
    parts.push('Read the current text on leginfo: the 2026 amendment changed the developer section.');
    return item(st.level, st.tag, 'California: Digital Age Assurance Act', parts.join(' '), SRC.ca);
  }

  function utah(ios, iap) {
    var st = stateLevel(D.ut);
    var text = 'Utah\'s App Store Accountability Act puts duties on app stores and developers ' + when(D.ut) +
      ' (a 2026 amendment moved this from 6 May 2026). From then you verify a Utah user\'s age category, and parent consent for minors, through the store; request it at download, purchase or first launch and when you make a significant change; tell the store about significant changes; and start safety defaults at the lowest age category.' +
      (iap ? ' The store must get parent consent before a minor buys an app or makes an in-app purchase.' : '');
    if (ios) text += ' Apple\'s last Utah notice (24 February 2026) still names 6 May 2026 for sharing age categories, so Apple may send them before the legal date.';
    return item(st.level, st.tag, 'Utah: App Store Accountability Act', text, SRC.ut);
  }

  function louisiana(ios) {
    var st = stateLevel(D.la);
    var text = 'Louisiana\'s app store and developer rules (R.S. 51:1772 and 51:1773) take effect ' + when(D.la) +
      ' (Act 185 of 2026 replaced the 2025 law that would have started on 1 July 2026). From then you verify a Louisiana user\'s age category, and parent consent for minors, through the store; tell stores about significant changes; and use the store\'s or operating system\'s age signal for age rules.';
    if (ios) text += ' Apple\'s last Louisiana notice (24 February 2026) still names 1 July 2026.';
    return item(st.level, st.tag, 'Louisiana: app store age law', text, SRC.la);
  }

  function alabama() {
    return item('info', 'Date not set', 'Alabama (Google Play)',
      'Google says Google Play will begin verifying the ages of eligible Alabama users, and its Age Signals API will return signals, after the Alabama Attorney General adopts rules on age verification (Google expects mid-2027). We have not read the Alabama law itself.',
      SRC.play);
  }

  function build(ios, play, audience) {
    var bullets = [];
    if (ios) {
      bullets.push('iOS: build with Xcode 26.2 or later (iOS 26.2 SDK) and request age ranges with the Declared Age Range API; handle the single "confirmed" value Apple returns from iOS 26.5.');
      bullets.push('iOS: ask for parent consent on significant changes with the Significant Change API (PermissionKit), and keep your App Store Connect age rating current.');
      bullets.push('iOS: listen for the RESCIND_CONSENT App Store Server Notification; Apple blocks the app from launching once a parent revokes consent.');
      bullets.push('iOS: test the flows in the App Store sandbox (age range scenarios, location, consent revocation).');
    }
    if (play) {
      bullets.push('Android: request signals with the Play Age Signals API (beta) while the app is open; use them only for age-appropriate experiences and legal compliance, never ads or analytics.');
      bullets.push('Android: declare significant changes on the Age Signals page in Play Console (no new release needed) and check revocation reports there.');
    }
    var text = 'The stores give you the tools; deciding what your app does with a minor\'s signal is up to you.';
    if (audience === 'adult') text += ' Apple says apps rated 18+ still need to use the Declared Age Range API where legally required.';
    if (audience === 'kids') text += ' Apps made for children also have other rules (for example COPPA) that this tool does not cover.';
    return item('info', 'To build', 'What to build before the dates', text, ios ? SRC.apple : SRC.playApi, bullets);
  }

  function run(ev) {
    if (ev) ev.preventDefault();
    var ios = $('store-ios').checked;
    var play = $('store-play').checked;
    var us = $('us').value;
    var audience = $('audience').value;
    var iap = $('iap').value === 'yes';
    var items = [];

    if (!ios && !play) {
      items.push(item('info', 'Missing', 'Choose a store',
        'Tick the App Store, Google Play or both. These laws reach apps through the stores that distribute them.', null));
    } else if (us === 'no') {
      items.push(item('ok', 'Not in the US', 'The US state laws on this page don\'t reach your app through the stores',
        'These laws apply to users in Texas, Utah, Louisiana, California and Alabama. If your app is not on the US storefront, they don\'t reach it through the App Store or Google Play. Other countries have their own rules: Apple names Brazil, Australia and Singapore in its age assurance notices, and our Google Play checker covers Brazil.',
        ios ? SRC.apple : SRC.play));
    } else {
      if (us === 'unknown') {
        items.push(item('warn', 'Check', 'Find out if your app is on the US storefront',
          'Most apps are, because both stores offer all countries by default. Check App Store Connect (Pricing and Availability) or Play Console (Countries / regions). The results below assume it is.', null));
      }
      items.push(texas(ios, play, iap));
      items.push(california(ios, play));
      items.push(utah(ios, iap));
      items.push(louisiana(ios));
      if (play) items.push(alabama());
      items.push(build(ios, play, audience));
    }

    var order = { bad: 0, warn: 1, info: 2, ok: 3 };
    items.sort(function (a, b) { return order[a.level] - order[b.level]; });

    var box = $('results');
    while (box.firstChild) box.removeChild(box.firstChild);
    var h = document.createElement('h2');
    h.textContent = 'Your results';
    box.appendChild(h);
    var sum = document.createElement('p');
    sum.textContent = 'Day counts are as of ' + new Date().toDateString() + ' (your device date). Sources checked on 8 December 2026. Not legal advice.';
    box.appendChild(sum);
    items.forEach(function (i) { box.appendChild(i.el); });
    if (play) {
      var more = document.createElement('p');
      more.className = 'small';
      more.appendChild(document.createTextNode('Other Google Play deadlines (target API level, Billing Library, 16 KB pages): '));
      var a = document.createElement('a');
      a.href = '/c11/';
      a.textContent = 'Google Play deadline checker';
      more.appendChild(a);
      more.appendChild(document.createTextNode('.'));
      box.appendChild(more);
    }
    box.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // Per-channel attribution: ?src=<channel> (letters, digits, dash; max 32) goes into the waitlist email subject.
  // Nothing about the user's answers is included.
  function tagNotifyLink() {
    var m = /[?&]src=([A-Za-z0-9-]{1,32})(?:&|$)/.exec(window.location.search);
    var src = m ? m[1].toLowerCase() : 'direct';
    $('notify-link').setAttribute('href', 'mailto:ope.kokolabs@gmail.com?subject=' +
      encodeURIComponent('C23 readiness review waitlist [src=' + src + ']') +
      '&body=' + encodeURIComponent('Please tell me if the readiness review becomes available.'));
  }

  $('checker').addEventListener('submit', run);
  tagNotifyLink();
})();
