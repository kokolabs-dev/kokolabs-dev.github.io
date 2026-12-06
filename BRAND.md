# Kokolabs brand (v1, 2026-12-05)

Small, warm, honest. Kokolabs makes small apps and free tools, and the site should look like a careful workshop, not a startup template. Everything here is implemented in `/style.css` (tokens in its section 1, components in sections 3–10). Pages use those classes and add **no inline styles** (the pages' CSP is `style-src 'self'`), no web fonts, no images except `/favicon.svg`, and no third-party anything.

## 1. Voice
- Plain, specific, first-person plural ("we"), short sentences.
- Say what the thing does and what it doesn't do. Limits get written down, not hidden.
- No hype words ("revolutionary", "best", "#1"), no invented numbers, no testimonials we don't have, no urgency tricks.
- While Karim is not registered as a business (see PROTOCOL.md "Venture pages"): free tools and no-price "get notified" lists only, no prices, no "hire us", no claims of being a company.

## 2. Wordmark and tile
- Wordmark: the text **Kokolabs**, rendered in lowercase (`text-transform: lowercase`), system font, weight 800, letter-spacing -0.03em, ink colour. Markup stays `<a class="brand" href="/">Kokolabs</a>`; the CSS does the rest.
- Tile: a 28 px orange rounded square (radius 8 px) with two white dots side by side ("ko ko"), drawn with CSS gradients in `a.brand::before`. The same tile is `/favicon.svg`.
- Don't recolour, stretch, outline or add taglines to the wordmark. Don't put the tile on orange.

## 3. Colour: one accent + warm neutrals

| Token | Hex | Use |
|---|---|---|
| `--accent` (Koko orange) | `#c2410c` | links, primary button, brand tile, focus ring, h1 bar |
| `--accent-strong` | `#9a3412` | hover / pressed |
| `--ink` | `#1c1917` | text, headings, footer background |
| `--muted` | `#57534e` | secondary text, `info` results |
| `--bg` (coconut milk) | `#fbf7f0` | page background |
| `--surface` | `#ffffff` | cards, form panels, table |
| `--tint` | `#f3ece2` | table header, `code`, quiet fills |
| `--line` | `#e4d9ca` | decorative borders only |
| `--field` | `#78716c` | form control borders |
| `--on-ink` / `--on-ink-muted` / `--on-ink-link` | `#e7e5e4` / `#a8a29e` / `#fdba74` | footer text / secondary / links |
| `--bad` / `--warn` / `--ok` | `#b3261e` / `#8a5a00` / `#1e6b35` | checker result tags only |

Orange is the only brand colour. Status colours appear only inside checker results, always with a text tag ("Blocks updates", "Check"…), never colour alone.

### Contrast ratios (WCAG 2.x formula, computed by hand from the hex values; the design review should spot-check them)

| Foreground on background | Ratio | AA normal text (4.5) |
|---|---|---|
| ink `#1c1917` on bg `#fbf7f0` | 16.4 : 1 | pass |
| ink on surface `#ffffff` | 17.5 : 1 | pass |
| muted `#57534e` on bg | 7.1 : 1 | pass |
| muted on surface | 7.6 : 1 | pass |
| accent `#c2410c` on bg (links) | 4.9 : 1 | pass |
| accent on surface (links in cards, secondary button) | 5.2 : 1 | pass |
| white on accent (primary button) | 5.2 : 1 | pass |
| white on accent-strong (button hover) | 7.3 : 1 | pass |
| on-ink `#e7e5e4` on ink (footer) | 13.9 : 1 | pass |
| on-ink-muted `#a8a29e` on ink | 6.9 : 1 | pass |
| on-ink-link `#fdba74` on ink | 10.4 : 1 | pass |
| bad / warn / ok tags on surface | 6.5 / 5.9 / 6.5 : 1 | pass |
| field border `#78716c` on surface (non-text, needs 3:1) | 4.8 : 1 | pass |

Accent on `--tint` is 4.47 : 1, just below AA: **never put orange text on the tint colour.** `--line` is decorative (about 1.4 : 1) and must not be the only thing that marks a control.

## 4. Type (system fonts only)
- Text: `system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`. Code: `ui-monospace, SFMono-Regular, Menlo, Consolas, …`.
- Scale: small 15 px · body 17 px (line-height 1.6) · lead 19 px · h3 19 px/700 · h2 24 px/750 · h1 30 px (phone) to 42 px (desktop) via `clamp()`, weight 800, letter-spacing -0.025em, with a 40×4 px orange bar above it.
- One h1 per page. Headings in sentence case. Body text never smaller than 15 px.

## 5. Space and layout
- 4 px base: `--s1` 4 · `--s2` 8 · `--s3` 12 · `--s4` 16 · `--s5` 24 · `--s6` 32 · `--s7` 48 · `--s8` 64.
- One column, max 760 px, side padding 24 px (16 px under 640 px wide). Sections are separated by h2 with 48 px above.
- Radius 14 px for cards, panels and tables; 8 px for inputs and result cards; buttons are pills.

## 6. Buttons
- `.btn` (primary): orange fill, white bold text, pill, at least 48 px tall; full width on phones. **One primary button per screen view.** On the home page it is "Open the checker"; on a tool page it is the tool's main action ("Check my app").
- `.btn.secondary`: white with orange text and border, for the second action (for example "Get notified").
- Everything else is a normal underlined link. Focus ring: 3 px orange outline, 2 px offset.

## 7. Cards
- `.card`: white, 1 px `--line` border, radius 14, padding 24 (16 on phones), faint shadow. Title is an h3.
- `.card.feature`: 2 px orange border, for the one thing the page wants you to do. At most one per page.
- Checker results (`.result`): white, 5 px left border in the status colour, uppercase tag text in the same colour.

## 8. Footer
- Dark ink band, full width, light text, orange-300 links. Always contains, verbatim: "Kokolabs is an independent project by Karim Krayem, Belgium. Contact: ope.kokolabs@gmail.com." Tool pages add their trademark/no-tracking line as a second, muted paragraph.

## 9. Tables on phones
- Add `class="stack"` to a data table. Under 640 px each row becomes a card and each cell gets a small uppercase label (from `data-label`, or for the c11 table `class="rules"` from CSS; keep those labels in sync with the `<thead>`).
- The first cell of each row is the card title (bold, body size) and never gets a label. In a two-column name/value table (terms, legal notice) the value cell gets **no** `data-label` either: the title already names it, and a label would repeat it ("Prix pilote" / "PRIX PILOTE").

## 9a. Language switcher
- Pages that exist in two languages put `<nav class="lang" aria-label="…">` in the header and add `has-lang` to `header.site`. The other language is a link (`hreflang` + `lang`), the current one is `<span aria-current="page">`; each item is at least 44 px tall and the switcher is vertically centred on the wordmark.

## 10. Design-review checklist

The design-review session marks each item **PASS** or **FAIL** with a reason that points at a screenshot file in `ci-results/<branch>/screenshots/`. Any FAIL means the branch is not integrated into `operator/pages`.

1. **Phone readability (390 px screenshots):** body text looks at least ~15 px, lines aren't cramped, no pinch-zoom needed, buttons and links are easy to tap (≥ 44 px tall).
2. **Hierarchy:** the h1 is clearly the largest thing on the page, then h2 sections, then cards; you can tell what the page is about in 3 seconds.
3. **One obvious call to action:** exactly one primary (orange filled) button is the obvious next step in the first screen or two; secondary actions are visibly quieter.
4. **Contrast AA:** text meets 4.5 : 1 (3 : 1 for large text and control borders); no orange text on tint; nothing relies on colour alone.
5. **Nothing cut off or overlapping:** no horizontal scrolling (the site-check reports `horizontal-overflow`), no text clipped in buttons, selects, tables or cards, nothing overlapping at either viewport.
6. **Consistent look:** every page uses the wordmark + tile header, the same colours, type scale, radii and the dark footer; no leftover default-browser styling.
7. **Honest copy:** no prices, paid offers, "hire us", company claims or numbers we can't back; the no-cookies / no-analytics / no-third-party-scripts statements are still present and still true (no new script, font or external request appears in the site-check's request list); dates and rules unchanged unless the change was the point of the branch.
8. **Clean run:** the site-check summary shows 0 console errors, 0 page errors, 0 failed requests and all internal links and anchors OK, for the exact commit under review.
