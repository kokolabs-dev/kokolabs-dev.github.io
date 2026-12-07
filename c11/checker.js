/* Kokolabs Google Play deadline checker (c11).
 * Runs entirely in the browser: no network requests, no storage.
 * Rules checked against Google's official pages on 2026-12-07 (sources in index.html).
 */
(function () {
  'use strict';

  var SRC = {
    target: 'https://developer.android.com/google/play/requirements/target-sdk',
    billing: 'https://developer.android.com/google/play/billing/deprecation-faq',
    pages: 'https://developer.android.com/guide/practices/page-sizes',
    age: 'https://developer.android.com/distribute/age-appropriate-experiences/regional-protections',
    verify: 'https://developer.android.com/developer-verification'
  };

  // Minimum target API for new apps and app updates, since 2026-08-31.
  var REQ_UPDATE = { phone: 36, wear: 35, auto: 35, tv: 34, xr: 34 };
  // Minimum target API for an existing app to stay available to new users on newer Android versions.
  // Google: existing apps must target 35+; apps at 34 or lower (33 or lower for Wear OS, TV, XR;
  // 31 or lower for Automotive) are limited to devices on the same or a lower Android version.
  var REQ_EXISTING = { phone: 35, wear: 34, tv: 34, xr: 34, auto: 32 };
  var LABEL = { phone: 'phone/tablet', wear: 'Wear OS', auto: 'Android Automotive OS', tv: 'Android TV', xr: 'Android XR' };

  var BILLING = {
    '5': { deadline: '2024-08-31', extension: '2024-11-01' },
    '6': { deadline: '2025-08-31', extension: '2025-11-01' },
    '7': { deadline: '2026-08-31', extension: '2026-11-01' },
    '8': { deadline: '2027-08-31', extension: '2027-11-01' },
    '9': { deadline: '2028-08-31', extension: '2028-11-01' }
  };
  var PAGE_SIZE_DEADLINE = '2027-02-01';
  // Android developer verification (checked 2026-12-07 on developer.android.com/developer-verification
  // and its FAQ): enforced since 2026-09-30 in BR, ID, SG, TH for participating stores (Google Play
  // included) on certified devices running Android 8+; global rollout "in 2027" (no exact date yet).
  var VERIFY_REGIONAL = '2026-09-30';

  function $(id) { return document.getElementById(id); }

  function todayUTC() {
    var n = new Date();
    return Date.UTC(n.getFullYear(), n.getMonth(), n.getDate());
  }
  function daysUntil(iso) {
    var p = iso.split('-');
    var d = Date.UTC(+p[0], +p[1] - 1, +p[2]);
    return Math.round((d - todayUTC()) / 86400000);
  }
  var MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  function fmt(iso) {
    var p = iso.split('-');
    return (+p[2]) + ' ' + MONTHS[+p[1] - 1] + ' ' + p[0];
  }
  function daysText(n) {
    if (n > 1) return n + ' days left';
    if (n === 1) return '1 day left';
    if (n === 0) return 'today';
    return 'passed ' + (-n) + (n === -1 ? ' day ago' : ' days ago');
  }

  // level: bad | warn | ok | info
  function item(level, tag, title, text, srcUrl) {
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

  function checkTarget(ff, t) {
    var out = [];
    var upd = REQ_UPDATE[ff];
    var ex = REQ_EXISTING[ff];
    if (!(t >= 1 && t <= 99)) {
      out.push(item('info', 'Missing', 'Target API level',
        'Enter your targetSdkVersion to check the target API requirement.', SRC.target));
      return out;
    }
    if (t < upd) {
      out.push(item('bad', 'Blocks updates', 'Target API level: ' + t + ' is below ' + upd,
        'Since 31 August 2026, new ' + LABEL[ff] + ' apps and app updates must target API ' + upd +
        ' or higher to be submitted to Google Play. The extension Google offered ran until 1 November 2026. ' +
        'Raise targetSdkVersion to ' + upd + '+ and test against the behaviour changes of each Android version you skip.',
        SRC.target));
    } else {
      out.push(item('ok', 'Meets rule', 'Target API level: ' + t,
        'Meets the current minimum (API ' + upd + ') for new ' + LABEL[ff] + ' apps and updates.', SRC.target));
    }
    if (ff === 'tv' && t === 33) {
      // Google's two official pages differ for Android TV at API 33 (checked 2026-12-07):
      // developer.android.com/google/play/requirements/target-sdk restricts "33 or lower";
      // Play Console Help (answer 11926878) says "33 or higher" is enough. Show the caveat, not a hard verdict.
      out.push(item('warn', 'Check', 'Existing listing visibility: Google\'s pages differ for Android TV',
        'Android TV: Google\'s two official pages differ here (developer.android.com says API 33 or lower is restricted; ' +
        'Play Console Help says API 33 or higher is enough). Check Play Console Help for your TV app.',
        'https://support.google.com/googleplay/android-developer/answer/11926878'));
    } else if (t < ex) {
      out.push(item('warn', 'Reduced reach', 'Existing listing visibility',
        'Even without an update, Google says apps targeting API ' + (ex - 1) + ' or lower are only available to new users on devices ' +
        'running the same or a lower Android version than your target.', SRC.target));
    }
    return out;
  }

  function checkBilling(v) {
    if (v === 'none') {
      return [item('info', 'Not applicable', 'Play Billing Library',
        'You said your app sells nothing through Google Play Billing, so the Billing Library deadlines do not apply.', SRC.billing)];
    }
    if (v === 'unknown') {
      return [item('warn', 'Check', 'Play Billing Library version unknown',
        'Look for the com.android.billingclient:billing dependency in your Gradle files, or for the ' +
        'com.google.android.play.billingclient.version entry in your merged AndroidManifest.xml. ' +
        'Versions 7 and older can no longer be used for new apps or updates; version 8 must be replaced by 31 August 2027.',
        SRC.billing)];
    }
    var b = BILLING[v];
    var dl = daysUntil(b.deadline);
    var ext = daysUntil(b.extension);
    if (ext < 0) {
      return [item('bad', 'Blocks updates', 'Play Billing Library ' + v + ': no longer accepted',
        'The deadline for version ' + v + ' was ' + fmt(b.deadline) + ' and the extension deadline ' + fmt(b.extension) +
        '. New apps and updates must use a supported version. Existing installs keep working. ' +
        'Google publishes a migration guide and a free upgrade "skill" for AI coding agents on the same page.',
        SRC.billing)];
    }
    if (dl < 0) {
      return [item('bad', 'Extension window', 'Play Billing Library ' + v + ': past the deadline',
        'The deadline was ' + fmt(b.deadline) + '. Only apps with a granted extension can still ship updates until ' +
        fmt(b.extension) + ' (' + daysText(ext) + ').', SRC.billing)];
    }
    if (dl <= 365) {
      return [item('warn', 'Deadline ahead', 'Play Billing Library ' + v + ': ' + daysText(dl),
        'New apps and updates must move off version ' + v + ' by ' + fmt(b.deadline) +
        ' (extension available until ' + fmt(b.extension) + ').', SRC.billing)];
    }
    return [item('ok', 'Supported', 'Play Billing Library ' + v,
      'Supported for new apps and updates until ' + fmt(b.deadline) + ' (' + daysText(dl) + ').', SRC.billing)];
  }

  function checkPageSize(ff, t, nat, agp, ndk) {
    var dl = daysUntil(PAGE_SIZE_DEADLINE);
    var when = (dl >= 0)
      ? 'From ' + fmt(PAGE_SIZE_DEADLINE) + ' (' + daysText(dl) + ')'
      : 'Since ' + fmt(PAGE_SIZE_DEADLINE);
    var blockLevel = dl >= 0 ? 'warn' : 'bad';
    var willTarget35 = (t >= 35) || (REQ_UPDATE[ff] >= 35);
    if (!willTarget35) {
      return [item('info', 'Not yet', '16 KB page size',
        'Google applies this rule to apps targeting API 35 or higher. Your app type (' + LABEL[ff] + ') can still ship updates at a lower target, ' +
        'so it applies once you target API 35+.', SRC.pages)];
    }
    if (nat === 'no') {
      return [item('ok', 'Meets rule', '16 KB page size',
        'Google says apps that only use Java or Kotlin code, including all libraries and SDKs, already support 16 KB devices. ' +
        'Google still recommends testing on a 16 KB emulator.', SRC.pages)];
    }
    if (nat === 'unknown') {
      return [item('warn', 'Check', '16 KB page size: find out if you ship native code',
        when + ', Google Play won\'t accept updates that don\'t support 16 KB page sizes. ' +
        'Open your APK in Android Studio (Build → Analyze APK). If there is a lib folder with .so files, the app uses native code ' +
        'and the Alignment column shows any problems.', SRC.pages)];
    }
    // native === 'yes'
    var steps = [];
    if (agp === 'old') steps.push('upgrade the Android Gradle Plugin to 8.5.1 or higher (or package native libraries compressed)');
    if (agp === 'unknown') steps.push('check your Android Gradle Plugin version (8.5.1+ aligns libraries to 16 KB)');
    if (ndk === 'old') steps.push('rebuild your own native code with NDK r28+, or add the linker flags -Wl,-z,max-page-size=16384 and -Wl,-z,common-page-size=16384');
    steps.push('make sure every prebuilt .so from SDKs and plugins is 16 KB-aligned (check each SDK\'s release notes)');
    steps.push('verify the release build with zipalign -c -P 16 -v 4 your.apk and APK Analyzer, which also shows RELRO alignment');
    if (agp === 'new' && ndk !== 'old') {
      return [item(blockLevel, 'Verify', '16 KB page size: probably aligned, verify the release build',
        when + ', Google Play won\'t accept updates that don\'t support 16 KB. Google says AGP 8.5.1+ with NDK r28+ and 16 KB-compatible ' +
        'prebuilt dependencies is compatible by default. Prebuilt libraries from SDKs and frameworks are the usual gap, so ' +
        steps.slice(-2).join(', then ') + '.', SRC.pages)];
    }
    return [item(blockLevel, 'Action needed', '16 KB page size: native code needs work',
      when + ', Google Play won\'t accept updates that don\'t support 16 KB page sizes. To prepare: ' + steps.join('; ') + '.', SRC.pages)];
  }

  function checkAge() {
    var out = [];
    if ($('region-ca').checked) {
      out.push(item('info', 'Know about', 'California: Play Age Signals API',
        'Google says that starting January 2027 the Play Age Signals API returns age range information for users in California on a mandatory basis. ' +
        'Read Google\'s page and its linked Play Console help article. Whether California law requires your app to request this signal is a legal question; ' +
        'this tool doesn\'t answer it.', SRC.age));
    }
    if ($('region-br').checked) {
      out.push(item('info', 'Know about', 'Brazil: Play Age Signals API',
        'Google says that starting January 2027 the Play Age Signals API returns age information for users in Brazil on a mandatory basis, ' +
        'to help developers meet requirements under the Digital ECA. Check Google\'s linked page for what it expects from developers.', SRC.age));
    }
    return out;
  }

  function checkVerification(outside) {
    var regional = daysUntil(VERIFY_REGIONAL) >= 0
      ? 'From ' + fmt(VERIFY_REGIONAL)
      : 'Since ' + fmt(VERIFY_REGIONAL);
    if (outside) {
      return [item('warn', 'Check', 'Android developer verification: register your apps outside Google Play too',
        regional + ', apps must be registered by a verified developer to be installed from participating stores ' +
        '(Google Play, Galaxy Store, Xiaomi GetApps and other phone makers\' stores) on certified devices with Android 8+ ' +
        'in Brazil, Indonesia, Singapore and Thailand. Google says it will expand this worldwide in 2027 (announced, date not final), ' +
        'and then it covers every app on certified devices whatever the download source. If you have a Play Console account, ' +
        'use it to register the package names and signing keys of apps you distribute outside Google Play; otherwise use the Android Developer Console.',
        SRC.verify)];
    }
    return [item('info', 'Check once', 'Android developer verification',
      regional + ', apps must be registered by a verified developer to be installed from Google Play and other participating stores ' +
      'on certified devices with Android 8+ in Brazil, Indonesia, Singapore and Thailand; worldwide in 2027 (announced, date not final). ' +
      'Google says it registered 99% of Play apps automatically and that most Play developers need no new identity step. ' +
      'Open your Play Console home page or its Android developer verification page to confirm each app shows as registered.',
      SRC.verify)];
  }

  function run(ev) {
    if (ev) ev.preventDefault();
    var ff = $('formfactor').value;
    var t = parseInt($('target').value, 10);
    var items = []
      .concat(checkTarget(ff, t))
      .concat(checkBilling($('billing').value))
      .concat(checkPageSize(ff, t, $('native').value, $('agp').value, $('ndk').value))
      .concat(checkVerification($('outside-play').checked))
      .concat(checkAge());

    var order = { bad: 0, warn: 1, info: 2, ok: 3 };
    items.sort(function (a, b) { return order[a.level] - order[b.level]; });

    var box = $('results');
    while (box.firstChild) box.removeChild(box.firstChild);
    var h = document.createElement('h2');
    h.textContent = 'Your results';
    box.appendChild(h);
    var counts = { bad: 0, warn: 0 };
    items.forEach(function (i) { if (counts[i.level] !== undefined) counts[i.level]++; });
    var sum = document.createElement('p');
    var n = new Date();
    sum.textContent = counts.bad + ' item(s) that block or limit updates, ' + counts.warn +
      ' item(s) to check or prepare. Day counts are as of ' + n.toDateString() + ' (your device date).';
    box.appendChild(sum);
    items.forEach(function (i) { box.appendChild(i.el); });
    box.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function toggleNative() {
    $('native-details').hidden = $('native').value !== 'yes';
  }

  // Per-channel attribution: ?src=<channel> (letters, digits, dash; max 32) is added to the notify link subject.
  // Nothing about the user's answers is included.
  function tagNotifyLink() {
    var m = /[?&]src=([A-Za-z0-9-]{1,32})(?:&|$)/.exec(window.location.search);
    var src = m ? m[1].toLowerCase() : 'direct';
    var link = $('notify-link');
    var href = link.getAttribute('href');
    if (href.indexOf('mailto:') === 0) {
      link.setAttribute('href', 'mailto:ope.kokolabs@gmail.com?subject=' +
        encodeURIComponent('c11 get notified [src=' + src + ']') +
        '&body=' + encodeURIComponent('Please tell me when you add new checks.'));
    } else {
      // Google Form link: the src value goes in the prefilled "src" field (see signup-form.md).
      link.setAttribute('href', href.replace('SRC_VALUE', encodeURIComponent(src)));
    }
  }

  $('checker').addEventListener('submit', run);
  $('native').addEventListener('change', toggleNative);
  toggleNative();
  tagNotifyLink();
})();
