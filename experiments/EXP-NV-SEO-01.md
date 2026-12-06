# EXP-NV-SEO-01: organic search for the Kokolabs pages

Task key: `prop:nv:pages-search-discoverability:2026-12-06` · review branch `operator/prop-nv-pages-search-discoverability-2026-12-06` · base `operator/pages` @ `cf391b2173085e62e25b70662101fa8407a4d7aa`
Status: **written, not yet run** (not live until design review PASS and integrate into `operator/pages`).

## Starting point (2026-12-06)
- 6 live URLs: `/`, `/c16/`, `/c5/`, `/c5/fr/`, `/c5/ar/`, `/c11/`. Live since 12:09 UTC on 6 Dec, with 0 confirmed exposures.
- Indexed pages: **0 (observed with this session's search tool, not with Google itself)**. The query `site:kokolabs-dev.github.io` (WebSearch, 2026-12-06) returned no result from the domain, only unrelated GitHub profiles with similar names.
- `https://kokolabs-dev.github.io/robots.txt` returned HTTP 404 (WebFetch, 2026-12-06). There was no sitemap.
- Heads before this change: titles and descriptions existed; no canonical, no Open Graph, /c5/ hreflang without x-default.
- Measurement before: with no `?src=`, every visit was attributed `direct`. A search visitor was invisible.

## Change
- Head tags only: canonical, Open Graph title/description/url, x-default hreflang on /c5/ (en/fr/ar), a home description that names the three tools. Visible layout and text are unchanged.
- `/robots.txt` (allow all + Sitemap) and `/sitemap.xml` (the 6 URLs, lastmod 2026-12-06, with hreflang).
- `c5.js`, `quiz.js` and `checker.js`: when there is no `?src=`, src comes from the `document.referrer` host: `search-google` | `search-bing` | `search-duckduckgo` | `other-<host>` | `direct`. It feeds the notify-mail subjects (`c5 get notified [src=…]`, `C16 [src=…]`, `c11 get notified [src=…]`) and /c5/'s `ct=c5-<src>` (App Store) and `utm_content=<src>` (Play). No cookies, no storage, no requests.

## Hypothesis
Crawlable signals (sitemap, canonical, hreflang) get the pages indexed within 2 weeks. /c5/ (Ramadan 2027 planner, en/fr/ar) is indexed before Ramadan searches rise in January, so the planner can reach MishMish's audience with no social account and no spend.

## Cost
€0. No accounts, no tools, no ads.

## Success measure
1. **Indexed:** any of the 6 URLs appears for `site:kokolabs-dev.github.io` (Google, and Bing as a cross-check) by **2026-12-20**.
2. **Search visits that act:** at least one `search-*` src in a notify mail to ope.kokolabs@gmail.com, or a MishMish App Store campaign `ct=c5-search-*` (App Analytics → Sources → Campaigns) / Play `utm_content=search-*`, by **2026-12-27**.

## Follow-up: 2026-12-27 (interim check 2026-12-20)
Use the same `site:` query (Google + Bing), the brand mailbox subjects, and ASC campaign rows for `c5-search-*`. Record the counts here.

## Decision each result triggers
| Result | Decision |
|---|---|
| Not indexed by 12-20 | Coordinator verifies the site in Google Search Console and Bing Webmaster Tools on the brand mailbox and submits the sitemap (browser step), then re-check on 12-27. This is not a reason to stop: no ranking test has run yet. |
| Indexed, 0 search-* signals by 12-27 | Expected for a new domain. Keep it, and add one targeted content change per page (e.g. an FAQ block on /c5/ answering "when does Ramadan 2027 start", after design review). Re-read 2027-01-15 while January searches rise. |
| ≥1 search-* signal | Search works as a channel. Give /c5/ priority before Ramadan (fr/ar keyword pages, internal links from /), and check whether `c5-search-*` turns into MishMish downloads in ASC. |
| `search-*` visible on c16/c11 but not c5 | Re-rank: put the next page effort into the page that search rewards. |

## Uncertainties
- The `site:` check used this session's search tool (US index), not Google directly. Its "0" says nothing about Google, but nothing showed the site indexed either.
- `document.referrer` is empty for many visits (apps, some privacy browsers, Google Discover in some cases). `search-*` is a lower bound and `direct` is overstated.
- Mail-based counting needs the visitor to send the email; ASC campaign data needs App Store downloads and has thresholds.
- A same-site navigation (e.g. home → /c5/ with no src) is recorded as `other-kokolabs-dev-github-io`. That means "came via the Kokolabs home page".

## Coordinator note
Verifying the site in **Google Search Console** (and Bing Webmaster Tools) on the brand mailbox ope.kokolabs@gmail.com, then submitting `https://kokolabs-dev.github.io/sitemap.xml`, would speed up indexing and give real impressions/clicks per query. Domain-property DNS verification is not possible on github.io. Use the URL-prefix property with the HTML-file or meta-tag method, which itself needs a page change through review. This is a coordinator browser step, not a session step.
