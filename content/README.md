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
Summary and posters per run: `operator/ci-results` → `ci-results/render-shorts/<branch with / as ->/`.

## Format (schema 1)

```json
{
  "schema": 1,
  "app": "mishmish",                 // must equal the folder under content/
  "id": "mm-hook-asr-001",           // unique, lowercase slug; becomes the file name
  "lang": "en",
  "notes": "free text: sources, angle, what the review should check",
  "brand": { "bg": "#1c1917", "accent": "#c2410c", "caption_bg": "#111111", "text": "#ffffff", "muted": "#e7e5e4" },
  "shots": [
    {
      "image": "screens/prayer-times.png",   // relative to the storyboard, "/content/..." from the repo root,
                                             // or https on is*-ssl.mzstatic.com, kokolabs-dev.github.io,
                                             // raw.githubusercontent.com/kokolabs-dev/... (nothing else)
      "duration": 3.0,                       // 1 to 10 s
      "text": "Missed Asr again?",           // optional, max 140 chars; wrapped at 22 chars, max 4 lines; "\n" forces a break
      "text_position": "bottom",             // top | middle | bottom (all inside the safe area)
      "fit": "contain",                      // contain (whole screenshot on a blurred backdrop) | cover (fills, crops)
      "zoom": { "from": 1.0, "to": 1.06 },   // 1.0 to 1.6, eased
      "pan":  { "from": [0.5, 0.5], "to": [0.5, 0.4] }  // focus point 0..1; only visible when zoom > 1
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
(captions and end-card text become transparent PNGs, composited with the same position, box and
fade). If the runner has neither raqm nor ffmpeg drawtext text shaping, the storyboard is refused
(unjoined letters) rather than rendered wrong. Arabic lines use Noto Sans Arabic Bold; lines
without Arabic letters (app name, URL) use Noto Sans Bold. A line that no installed font fully
covers, is wider than the safe area, or would overlap another end-card line is refused.

Layout: captions are white bold sans-serif (Noto Sans) on an 85% dark box, centred in the safe area
(60 px left, 140 px right for the like/share buttons, 220 px top, 480 px bottom for the caption bar).
Shots crossfade (0.3 s). The end card shows the app name, an orange bar and the store line.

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
- Rendering is not posting. Posting is done by the operator lanes after the poster design review.
