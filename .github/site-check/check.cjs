// Kokolabs site-check (run by .github/workflows/site-check.yml).
// Loads every index.html of the static site from a local server at two viewports,
// saves full-page PNGs, records console errors, page errors, failed requests,
// horizontal overflow, and checks every internal link and #anchor.
// Usage: node check.cjs <repo-root> <base-url> <out-dir>
// Writes <out-dir>/report.json, <out-dir>/body.md and <out-dir>/screenshots/*.png.
// Exit code: 0 = no findings, 1 = findings, 2 = the check itself crashed.
'use strict';

const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const [, , ROOT, BASE, OUT] = process.argv;
if (!ROOT || !BASE || !OUT) {
  console.error('usage: node check.cjs <repo-root> <base-url> <out-dir>');
  process.exit(2);
}
const base = new URL(BASE);
const SHOTS = path.join(OUT, 'screenshots');
fs.mkdirSync(SHOTS, { recursive: true });

const VIEWPORTS = [
  { name: 'desktop', width: 1280, height: 800, isMobile: false, hasTouch: false },
  { name: 'mobile', width: 390, height: 844, isMobile: true, hasTouch: true },
];
const SKIP_DIRS = new Set(['.git', '.github', 'node_modules', 'ci-results']);
// Chromium may probe /favicon.ico by itself; a 404 there is not a page defect.
const IGNORE_PATHS = new Set(['/favicon.ico']);

// Extra page states worth a screenshot (the design review needs to see result cards too).
const STATES = {
  '/c11/': {
    name: 'results',
    run: async (page) => {
      await page.fill('#target', '33');
      await page.selectOption('#billing', '7');
      await page.selectOption('#native', 'yes');
      await page.click('#checker button[type=submit]');
      await page.waitForSelector('#results .result', { timeout: 5000 });
      await page.waitForTimeout(600); // let the smooth scroll settle
    },
  },
};

function findPages(dir, rel = '') {
  let out = [];
  for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
    if (ent.isDirectory()) {
      if (SKIP_DIRS.has(ent.name)) continue;
      out = out.concat(findPages(path.join(dir, ent.name), rel + ent.name + '/'));
    } else if (ent.isFile() && ent.name === 'index.html') {
      out.push('/' + rel);
    }
  }
  return out.sort();
}

function slug(p) {
  const s = p.replace(/^\/|\/$/g, '').replace(/[^A-Za-z0-9._-]+/g, '-');
  return s === '' ? 'home' : s;
}

function isInternal(u) {
  return u.protocol === base.protocol && u.host === base.host;
}

function mdEscape(s) {
  return String(s).replace(/\|/g, '\\|').replace(/\r?\n/g, ' ').slice(0, 300);
}

async function main() {
  const pages = findPages(ROOT);
  const report = { base: BASE, pages: [], links: [], external: [], findings: [] };
  const finding = (kind, where, detail) => report.findings.push({ kind, where, detail });

  const browser = await chromium.launch();
  const linkSet = new Map(); // absolute URL (with hash) -> Set of source pages

  for (const p of pages) {
    for (const vp of VIEWPORTS) {
      const ctx = await browser.newContext({
        viewport: { width: vp.width, height: vp.height },
        isMobile: vp.isMobile,
        hasTouch: vp.hasTouch,
        deviceScaleFactor: 1,
        javaScriptEnabled: true,
      });
      const page = await ctx.newPage();
      const rec = { page: p, viewport: vp.name, console: [], pageErrors: [], failed: [], overflowPx: 0, screenshots: [] };
      const where = `${p} @ ${vp.name}`;

      page.on('console', (m) => {
        if (m.type() === 'error') rec.console.push(m.text());
      });
      page.on('pageerror', (e) => rec.pageErrors.push(String(e && e.message ? e.message : e)));
      page.on('requestfailed', (r) => {
        const u = new URL(r.url());
        if (IGNORE_PATHS.has(u.pathname) && isInternal(u)) return;
        rec.failed.push(`${r.method()} ${r.url()}: ${(r.failure() || {}).errorText || 'failed'}`);
      });
      page.on('response', (r) => {
        const u = new URL(r.url());
        if (IGNORE_PATHS.has(u.pathname) && isInternal(u)) return;
        if (r.status() >= 400) rec.failed.push(`${r.request().method()} ${r.url()}: HTTP ${r.status()}`);
      });

      try {
        const resp = await page.goto(new URL(p, base).href, { waitUntil: 'load', timeout: 20000 });
        if (!resp || resp.status() !== 200) finding('page-status', where, resp ? `HTTP ${resp.status()}` : 'no response');
        await page.waitForLoadState('networkidle', { timeout: 5000 }).catch(() => {});

        rec.overflowPx = await page.evaluate(() =>
          Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth));

        const file = `${slug(p)}__${vp.name}.png`;
        await page.screenshot({ path: path.join(SHOTS, file), fullPage: true });
        rec.screenshots.push(file);

        if (vp.name === 'desktop') {
          const hrefs = await page.$$eval('a[href]', (as) => as.map((a) => a.href));
          for (const h of hrefs) {
            let u;
            try { u = new URL(h); } catch (e) { finding('bad-href', where, h); continue; }
            if (u.protocol === 'mailto:' || u.protocol === 'tel:') continue;
            if (!linkSet.has(u.href)) linkSet.set(u.href, new Set());
            linkSet.get(u.href).add(p);
          }
        }

        const st = STATES[p];
        if (st) {
          try {
            await st.run(page);
            const over2 = await page.evaluate(() =>
              Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth));
            if (over2 > rec.overflowPx) rec.overflowPx = over2;
            const f2 = `${slug(p)}__${vp.name}__${st.name}.png`;
            await page.screenshot({ path: path.join(SHOTS, f2), fullPage: true });
            rec.screenshots.push(f2);
          } catch (e) {
            finding('state-failed', where, `state "${st.name}": ${e.message}`);
          }
        }
      } catch (e) {
        finding('load-failed', where, e.message);
      }

      rec.console.forEach((c) => finding('console-error', where, c));
      rec.pageErrors.forEach((c) => finding('page-error', where, c));
      [...new Set(rec.failed)].forEach((c) => finding('failed-request', where, c));
      if (rec.overflowPx > 0) finding('horizontal-overflow', where, `content is ${rec.overflowPx}px wider than the viewport`);
      report.pages.push(rec);
      await ctx.close();
    }
  }

  // Internal links and anchors.
  const ctx = await browser.newContext();
  const checker = await ctx.newPage();
  const idCache = new Map(); // URL without hash -> Set of ids/names, or null if not HTML/200
  for (const [href, sources] of [...linkSet.entries()].sort()) {
    const u = new URL(href);
    const from = [...sources].join(', ');
    if (!isInternal(u)) {
      report.external.push({ href, from });
      continue;
    }
    const noHash = new URL(u.href); noHash.hash = '';
    const entry = { href: u.pathname + u.search + u.hash, from, status: null, ok: true, note: '' };
    try {
      if (!idCache.has(noHash.href)) {
        const r = await checker.goto(noHash.href, { waitUntil: 'load', timeout: 15000 });
        const status = r ? r.status() : 0;
        let ids = null;
        if (status === 200) {
          ids = new Set(await checker.evaluate(() =>
            [...document.querySelectorAll('[id]')].map((e) => e.id)
              .concat([...document.querySelectorAll('a[name]')].map((e) => e.getAttribute('name')))));
        }
        idCache.set(noHash.href, { status, ids });
      }
      const c = idCache.get(noHash.href);
      entry.status = c.status;
      if (c.status !== 200) { entry.ok = false; entry.note = `HTTP ${c.status}`; }
      else if (u.hash && u.hash.length > 1) {
        const id = decodeURIComponent(u.hash.slice(1));
        if (!c.ids || !c.ids.has(id)) { entry.ok = false; entry.note = `anchor #${id} not found`; }
      }
    } catch (e) {
      entry.ok = false; entry.note = e.message;
    }
    if (!entry.ok) finding(entry.note.startsWith('anchor') ? 'broken-anchor' : 'broken-link', `from ${from}`, `${entry.href}: ${entry.note}`);
    report.links.push(entry);
  }
  await ctx.close();
  await browser.close();

  // Markdown body (the workflow adds the header with Commit and Job status lines).
  const L = [];
  L.push('## Pages', '');
  L.push('| Page | Viewport | Console errors | Page errors | Failed requests | Horizontal overflow | Screenshots |');
  L.push('|---|---|---|---|---|---|---|');
  for (const r of report.pages) {
    L.push(`| \`${r.page}\` | ${r.viewport} | ${r.console.length} | ${r.pageErrors.length} | ${new Set(r.failed).size} | ${r.overflowPx ? r.overflowPx + 'px' : 'none'} | ${r.screenshots.map((s) => `[${s}](screenshots/${s})`).join(' ')} |`);
  }
  L.push('');
  L.push(`## Internal links and anchors: ${report.links.filter((l) => l.ok).length}/${report.links.length} OK`, '');
  for (const l of report.links) L.push(`- ${l.ok ? 'OK' : 'BROKEN'} \`${mdEscape(l.href)}\` (from ${l.from})${l.note ? ': ' + mdEscape(l.note) : ''}`);
  L.push('');
  L.push(`## External links (listed, not fetched): ${report.external.length}`, '');
  for (const e of report.external) L.push(`- ${mdEscape(e.href)} (from ${e.from})`);
  L.push('');
  L.push(`## Findings: ${report.findings.length}`, '');
  if (report.findings.length === 0) L.push('None.');
  for (const f of report.findings) L.push(`- **${f.kind}** ${mdEscape(f.where)}: ${mdEscape(f.detail)}`);
  L.push('');
  L.push('Screenshots are full-page PNGs at device scale factor 1. Desktop 1280x800, mobile 390x844 (isMobile, touch).');

  fs.writeFileSync(path.join(OUT, 'report.json'), JSON.stringify(report, null, 2));
  fs.writeFileSync(path.join(OUT, 'body.md'), L.join('\n') + '\n');
  console.log(`site-check: ${pages.length} page(s), ${report.links.length} internal link(s), ${report.findings.length} finding(s)`);
  process.exit(report.findings.length ? 1 : 0);
}

main().catch((e) => {
  console.error('site-check crashed:', e && e.stack ? e.stack : e);
  try { fs.writeFileSync(path.join(OUT, 'body.md'), '## Check crashed\n\n```\n' + String(e && e.stack ? e.stack : e).slice(0, 4000) + '\n```\n'); } catch (_) {}
  process.exit(2);
});
