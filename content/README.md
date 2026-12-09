# content/: storyboards for short vertical videos

Every `content/<app>/<id>/storyboard.json` is rendered by `.github/workflows/render-shorts.yml`
(script: `.github/render-shorts/render.py`) on a push to an `operator/content-**` branch, or
by a manual run. Output, committed back to the same branch:

- `media/<app>/<id>.mp4`: 1080x1920, 30 fps, H.264 + AAC (silent unless credited music), under 8 MB
- `media/<app>/<id>.jpg`: poster frame (first shot, caption visible)
- `media/<app>/<id>.json`: render record (storyboard hash, image sources and hashes, size, music credit)

After the poster design review passes and the branch is integrated into `operator/pages`, the
video is at `https://kokolabs-dev.github.io/media/<app>/<id>.mp4`. Before that, both PCs can fetch
it from `https://raw.githubusercontent.com/kokolabs-dev/kokolabs-dev.github.io/<branch>/media/<app>/<id>.mp4`.
Summary, posters and contact sheets per run: `operator/ci-results` → `ci-results/render-shorts/<branch with / as ->/`
(`posters/<app>-<id>.jpg` and `posters/<app>-<id>.contact.png`).

**Review: every clip is judged on its contact sheet by [REVIEW-RULE.md](REVIEW-RULE.md).** That rule
replaces any older pass/fail wording; a clip passes only if every cell passes, and a missing sheet is a FAIL.

## Format (schema 1, renderer 2 / r3)

```json
{
  "schema": 1,
  "app": "mishmish",                 // must equal the folder under content/
  "id": "mm-hook-asr-001",           // unique, lowercase slug; becomes the file name
  "lang": "en",
  "notes": "free text: sources, angle, what the review should check",
  "brand": { "bg": "#1c1917", "accent": "#c2410c", "text": "#ffffff", "muted": "#e7e5e4" },
  "transition": "cut",                       // cut (default) | xfade (0.3 s crossfade)
  "shots": [
    {
      "image": "screens/prayer-times.png",   // preferred: content/<app>/screens/*.png (clean in-app captures, demo data);
                                             // also "/content/..." from the repo root, or https on is*-ssl.mzstatic.com,
                                             // kokolabs-dev.github.io, raw.githubusercontent.com/kokolabs-dev/...
      "crop": [0.06, 0.26, 0.94, 0.96],      // [x0, y0, x1, y1], 0..1, applied first; REQUIRED for mzstatic.com store
                                             // screenshots: phone screen only, below the store headline
      "duration": 2.0,                       // 1 to 10 s; aim for 1.5-2.5 s
      "text": "Missed Asr again?",           // required on shot 1 (the hook); max 2 lines measured in pixels
                                             // (880 px) at 96, 88 or 80 px; never smaller: too long = refused
      "caption_band": "top",                 // top (y 220-620) | bottom (y 1000-1440): a solid brand.bg band;
                                             // the image sits beside it, so the caption never covers UI
      "hook_visual": "blur"                  // shot 1 only: blur (default; image unreadable until 1.2 s) |
                                             // sharp (only for a text-free crop, proven by the contact sheet)
    }
  ],
  "end_card": { "app_name": "MishMish", "store_line": "Prayer tracker on the App Store and Google Play", "url_line": "", "duration": 2.5 },
  "music": null    // or { "path": "/content/_music/x.mp3", "credit": "...", "license": "...", "source_url": "..." }
}
```

(Comments above are for reading only; the real file is plain JSON.)

Rules the renderer enforces: 1 to 12 shots, total 5 to 60 s, known keys only (keys starting with `_`
are ignored), colours as `#rrggbb`, images PNG/JPEG/WebP under 20 MB, music only as a local file with
credit, licence and source. Arabic or other right-to-left text is shaped with Pillow + libraqm
(captions and end-card text become transparent PNGs, composited with the same band, outline and
position as Latin captions). If the runner has neither raqm nor ffmpeg drawtext text shaping, the storyboard is refused
(unjoined letters) rather than rendered wrong. Arabic lines use Noto Sans Arabic Bold; lines
without Arabic letters (app name, URL) use Noto Sans Bold. A line that no installed font fully
covers, is wider than the safe area, or would overlap another end-card line is refused. Font choice
is per line, not per character: an Arabic line with a character Noto Sans Arabic lacks (for example
`·` U+00B7 or `…` U+2026) is drawn entirely in DejaVu Sans Bold if that covers it (the render record's
`fonts` list shows it), so prefer punctuation the Arabic font has. In the ffmpeg drawtext fallback
every line uses the Arabic font, so a storyboard with Latin letters (an app name) is refused there.

Layout (renderer 2 / r3): every shot is a split frame: a solid `brand.bg` caption band plus an image
area holding the cropped image with `contain` on solid `brand.bg` (no blurred backdrop), all inside
the safe area (60 px left, 140 px right for the like/share buttons, 220 px top, 480 px bottom for the
caption bar). Captions are white Noto Sans Bold with a 6 px black outline and a soft shadow, no box.
Hard cuts; each shot opens with a 0.25 s punch-in (1.00 → 1.06) and then holds. Shot 1's image is
blurred until 1.2 s and sharp from 1.5 s, so only the hook caption is readable in the 0.3 s frame.
The end card shows the app name, an orange bar and the store line. Removed in renderer 2 and refused:
`text_position`, `zoom`, `pan`, `fit` (over-image captions and Ken Burns drift).

End-card guard (r5): the end card (app name + store line + url line) must contain the subscription
word for the storyboard's `lang` (`en` subscription, `fr` abonnement, `ar` اشتراك; a language without
a word in `END_CARD_SUBSCRIPTION_WORDS` in render.py is refused until one is added) and must not
contain free / gratuit / مجاني. Example: `"store_line": "Appli avec abonnement\nApp Store et Google Play"`.

## Still images (still mode, r6)

The same renderer also turns still sets into PNGs. A still set is a folder
`content/<app>/<set id>/` holding `still-set.json` plus one spec per frame, `frame-01.json`,
`frame-02.json`, … (1 to 10, in file-name order):

```json
// still-set.json
{ "schema": 1, "app": "cleanstreak", "id": "cs-ar-stills-001", "lang": "ar",
  "brand": { "bg": "#1c1917", "muted": "#a8a29e" },
  "footer": "يلزم اشتراك للمستخدمين الجدد",     // one line on every frame; must name the subscription, never free
  "sizes": ["appstore", "carousel"] }          // default: both
// frame-01.json
{ "schema": 1, "image": "https://is1-ssl.mzstatic.com/.../1290x2796bb.jpg",
  "crop": [0.0, 0.065, 1.0, 0.88],             // required for store screenshots, as for shots
  "text": "تابع المدة\nمنذ توقفك",              // max 2 lines, fitted in pixels, never smaller than the last size
  "_claim": "where the claim is verified" }
```

Output per frame and size: `media/<app>/stills/<set id>/<frame>-appstore.png` (1290x2796, App Store
6.7"/6.9" iPhone, RGB) and `<frame>-carousel.png` (1080x1350, TikTok/Instagram photo carousel), plus
`record.json`, committed back to the branch like videos. Every run also writes
`posters/<app>-<set id>.contact.png` (all frames, one row per size) and full-size JPEG previews
`posters/<app>-<set id>-<frame>-<size>.jpg`, which the existing publish step puts on `operator/ci-results`.
Layout: caption band at the top (same Pillow + raqm shaping, outline, shadow and right-to-left handling
as video captions), the cropped screen below it with rounded corners, the footer line at the bottom.
Still mode always needs Pillow with raqm (fails closed). Still truth guard: captions and footer must not
say free/مجاني, any daily-use wording (كل يوم, يومي/يومية/يوميًا, daily, every day) or health/medical
outcome words; it is checked before anything is rendered. Unchanged sets (same file hashes) are not
re-encoded. Review stills by looking at the contact sheet, as for clips.

## Photo carousels (carousel mode, r9)

A TikTok / Instagram photo carousel is a folder `content/<app>/carousel-<name>/` holding one
`carousel.json`. Rendered on a push to `operator/content-**` or `operator/*carousel*` branches (or a
manual run) by the same workflow and script:

```json
{
  "schema": 1, "app": "cleanstreak", "id": "cs-ar-c01", "lang": "ar",
  "notes": "sources, angle, what the review should check",
  "brand": { "bg": "#1c1917", "accent": "#c2410c", "text": "#ffffff", "muted": "#a8a29e" },
  "slides": [                                  // 1 to 9 slides; the end card is added as the last one
    { "image": "https://is1-ssl.mzstatic.com/.../1290x2796bb.jpg",
      "crop": [0.0, 0.065, 1.0, 0.88],         // as for shots; REQUIRED for mzstatic.com
      "text": "تابع المدة\nمنذ توقفك",          // required on slide 1 (the hook); max 2 lines, 96/88/80 px
      "caption_band": "top",                   // top (y 220-620) | bottom (y 1000-1440), solid brand.bg
      "hook_visual": "blur" },                 // slide 1 only: blur (default) | sharp (text-free crop only)
    { "image": "/content/cleanstreak/screens/x.png", "text": "...", "caption_band": "bottom" },
    { "text": "..." }                          // text slide: no image, caption centred in the safe area
  ],
  "end_card": { "app_name": "CleanStreak", "store_line": "يلزم اشتراك للمستخدمين الجدد", "url_line": "" }
}
```

Output, committed back to the branch: `media/<app>/<id>/slide-01.jpg` … `slide-NN.jpg` (1080x1920,
baseline JPEG, RGB, quality 90, under 20 MB; the end card is the last slide) and `record.json`. Every
run also writes `posters/<app>-<id>.contact.png` (every slide at half size, labelled `slide 1 (hook)`
… `slide N (end card)`) and full-size previews `posters/<app>-<id>-slide-NN.jpg`, published to
`operator/ci-results`. After integration into `operator/pages` the slides are at
`https://kokolabs-dev.github.io/media/<app>/<id>/slide-NN.jpg`.

Look and rules are renderer 2's, held still: crop first, then the image with `contain` on solid
`brand.bg` beside a solid caption band, all inside the video safe area (60 left, 140 right, 220 top,
480 bottom); captions white Noto Sans Bold / Noto Sans Arabic Bold with a 6 px black outline and soft
shadow, shaped with Pillow + raqm (fails closed without raqm). Slide 1's image is blurred unless
`hook_visual` is `sharp`, so only the hook caption is readable. The end card is the video end card
(app name, orange bar, store line) and passes the same end-card guard (subscription word for `lang`
from `END_CARD_SUBSCRIPTION_WORDS`, never free / gratuit / مجاني). Slide captions pass the still truth
guard (no free, daily-use or health wording). Known keys only (`_` keys ignored); `duration`,
`transition` and `music` are video keys and are refused. At most 10 slides in total.
`·` (U+00B7) and `…` (U+2026) in Arabic lines: Noto Sans Arabic lacks them, which would push the whole
line into DejaVu Sans Bold (see above). Carousel mode replaces them, in Arabic lines only, by the first
substitute the Arabic font has (`·` → `•`, `∙` or `،`; `…` → `...`), lists every replacement in
`record.json` (`glyph_substitutions`) and as a warning in the run summary, and keeps the whole-line
fallback only when no substitute is covered. Better still: write `،` or a line break in the first place.
`_hold` works as for storyboards: a held carousel is schema-checked only, never rendered, gets no
contact sheet and does not fail the run. Review every carousel on its contact sheet by
[REVIEW-RULE.md](REVIEW-RULE.md): the `slide 1 (hook)` cell is judged as the hook cell.

## Holding a storyboard out of the render set (`_hold`)

`"_hold": "<reason>"` at the top level takes a storyboard out of the render set without deleting it:
it is schema-checked only, not rendered, gets no contact sheet, appears as `held` with its reason in
the run summary and does not fail the run. A held clip is never published; its old `media/` files are
stale. Remove the key to render it again. Used for retired samples and for clips whose captures are
not provably demo data (privacy).

## Per-post tracking link (`_tracking`)

Every post gets its own tracking link (PROTOCOL, Marketing). Keep it in the storyboard under
`_tracking` (keys starting with `_` are ignored by the renderer, so editing it only changes the
storyboard hash):

```json
"_tracking": {
  "ct": "mm-fr-002-ig",          // App Store campaign token (<= 40 chars): <id>-<channel>
  "src": "mm-fr-002-ig",         // same token as ?src= for links to kokolabs-dev.github.io pages
  "link": "https://apps.apple.com/fr/app/apple-store/id6788795610?pt={PROVIDER_TOKEN}&ct=mm-fr-002-ig&mt=8",
  "account": "instagram:@mishmish.app.team"
}
```

`{PROVIDER_TOKEN}` is a placeholder: the publishing side fills in the App Store Connect provider
token (App Analytics → Campaigns). Cross-posts of the same file get their own token
(`-ig`, `-tt`, `-yt`).

## Content rules (mandate)

- Real app screens only: the app's own public store screenshots, or screens committed under
  `content/<app>/screens/` that contain no personal data. Never CleanStreak user recovery entries.
- Every caption must be true of the live app. No "free" where a subscription is required, no invented
  numbers or testimonials, no first-person stories that did not happen.
- No music unless royalty-free and credited in the storyboard.
- Rendering is not posting. Posting is done by the operator lanes after the contact-sheet review
  ([REVIEW-RULE.md](REVIEW-RULE.md)) passes.
