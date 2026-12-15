# Renderer 3: full-bleed shorts and TikTok Photo Mode carousels (schema 3)

Why: our first clips were a small App Store screenshot on a dark frame with a text card. That is the
"bordered, mostly-text" reel Instagram says it shows less (research/viral-formats-2026-12-08.md).
Renderer 3 produces native-looking clips: full-bleed footage and full-bleed app screens, TikTok-style
captions, a licensed sound bed, and Photo Mode carousels built from the same assets.

- Script: `.github/render-shorts/render3.py`, run by `.github/workflows/render-shorts.yml` right after
  `render.py` on every push to `operator/content-**` (and on manual runs, with the same `force` / `only`).
- Input: `content/<app>/<id>/storyboard3.json`. `render.py` only reads `storyboard.json` (schema 1) and is
  unchanged; render3 only reads `storyboard3.json`. An id may not be used by both.
- Output (committed back to the branch like renderer 2):
  - video: `media/<app>/<id>.mp4` (1080x1920, 30 fps, H.264 High + AAC 128 kb/s 44.1 kHz, under 8 MB),
    `media/<app>/<id>.jpg` (poster), `media/<app>/<id>.json` (record)
  - carousel: `media/<app>/<id>/slide-01.jpg` … (1080x1920 JPG, 2 or 10 slides) and `media/<app>/<id>.json`
  - both: `ci-results/render-shorts/<branch>/posters/<app>-<id>.contact.png` (contact sheet) and a
    render3 table in the run summary (`summary.md`, `report3.json`).
- The record lists every asset with its download URL, **page URL, licence URL** and sha256, the sound
  bed credit, the measured loudness, the captions as laid out, and the post caption.

## Format

```json
{
  "schema": 3,
  "kind": "video",                       // "video" | "carousel"
  "app": "mishmish",                     // = folder under content/
  "id": "mm-fr-r3-f4-asr-001",           // unique slug, never also used by a storyboard.json
  "lang": "fr",                          // fr | ar | en (region suffix allowed: ar-SA)
  "format": "F4",                        // research table id, free text
  "arabic_font": "sans",                 // Arabic captions: "sans" (Noto Sans Arabic Bold, default) | "naskh"
  "band": "solid",                       // OPTIONAL: opaque caption band (see Captions); leave out for 88 %
  "notes": "sources, decisions, what the review must check",
  "assets": {
    "desert_mosque": {
      "type": "video",                   // "video" | "image"
      "source": "pixabay",               // pixabay | pexels | wikimedia-cc0 | app
      "url": "https://cdn.pixabay.com/video/…_large.mp4",       // the file the runner downloads
      "page_url": "https://pixabay.com/videos/…-126788/",       // the asset's page
      "licence_url": "https://pixabay.com/service/license-summary/",
      "declared": ["no-identifiable-faces", "no-logos", "not-ai-generated"],
      "title": "…", "author": "…"
    },
    "prayer_times": {
      "type": "image", "source": "app",  // our own app screen: public store screenshot (demo data) or
      "url": "https://is1-ssl.mzstatic.com/…/1290x2796bb.jpg",   // kokolabs-dev.github.io / raw.githubusercontent.com/kokolabs-dev
      "page_url": "https://apps.apple.com/fr/app/id6788795610"  // the store page
    }
  },
  "shots": [                             // video only, 2-12 shots, each 1-6 s
    {
      "asset": "desert_mosque",
      "start": 0.0,                      // video assets: trim start in the source (s)
      "duration": 2.6,
      "crop": [x0, y0, x1, y1],          // 0..1, applied first; REQUIRED for App Store screenshots:
                                         // the phone screen only, no store headline, no status bar
      "push_in": 0.05,                   // gentle zoom over the shot, 0-0.12 (default 0.04 video, 0.03 image)
      "caption_style": "outline",        // outline (default for stock) | band (default for app screens)
      "band": "solid",                   // OPTIONAL, this shot only (slides too); only "solid" is accepted
      "captions": [                      // 0-3 caption screens; shot 1 needs one from 0.0 s (the hook)
        {"text": "14h37 : Asr à Paris le 10 décembre", "at": 0.0, "until": 2.6, "pop": "words"}
      ]
    }
  ],
  "end_card": {"app_name": "MishMish", "store_line": "Appli avec abonnement\nApp Store et Google Play",
               "url_line": "", "duration": 2.2},
  "sound": {                             // video: required
    "source": "wikimedia-cc0",           // pixabay | pexels | wikimedia-cc0 (same hosts and licences as assets)
    "url": "https://upload.wikimedia.org/…ogg", "page_url": "https://commons.wikimedia.org/wiki/File:…",
    "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/",
    "title": "…", "author": "…", "start": 8.0
  },
  "post_caption": "the TikTok / Instagram caption, with the subscription line",
  "_tracking": { "ct": "…", "link": "…", "account": "…", "strategy": "F4 …" }
}
```

Carousel (`"kind": "carousel"`): no `shots`, `end_card` or `sound`; instead

```json
  "variant": "story",                    // "before-after" = exactly 2 slides | "story" = exactly 10
  "slides": [
    {"asset": "city_night", "at": 2.0,   // video assets: frame time (s)
     "crop": [0, 0.07, 1, 0.88],         // as for shots
     "text": "٧ أشياء تساعدك تترك الدخان",  // max 8 words, 96 -> 72 px, max 3 lines ("\n" forces a break)
     "sub": "optional smaller line",     // max 12 words, 56 -> 44 px, max 2 lines
     "caption_style": "outline"}
  ]
```

Story carousels follow the research template: slide 1 hook, slide 2 second hook, 3-9 body, 10 = the app.

(Comments are for reading only; the real file is plain JSON. Keys starting with `_` are ignored.)

## What the renderer enforces (it refuses the storyboard otherwise)

**Full-bleed only.** Every shot and slide fills 1080x1920: crop (if any), scale to cover, centre crop.
There is no "contain", no border, no background colour around an image. App screens are cropped to the
phone screen first. A wide crop loses its sides when it is made vertical, so choose crops near 9:16.
The one documented exception is the opt-in padded slide below.

**Padded app-screen slide: the one exception to full-bleed (optional, 15 Dec 2026).** Some store screens
have their key reading (a counter number, a date) so close to other text that no 9:16 crop can lift it
above the TikTok bottom UI (y 1440-1920) without showing the next line or upscaling a lot. The case was
the CleanStreak counter, `cs-en-r3-ba-001` slide 2, rejected by the r4b review. For these screens only,
a carousel slide may set `"fit": "pad"`:
- The crop is scaled to fit inside 1080 x 1440 (contain), centred, and **never upscaled** (scale ≤ 1.0).
  It sits on a solid colour, and y 1440-1920 is left as plain background, so no screen text can sit
  under the bottom UI.
- Background: `"pad_colour": "#RRGGBB"` (optional, only with `fit`). The default is the per-channel
  median of the crop's bottom 4 pixel rows (the screen's own background), so the pad joins the screen
  without a seam. End the crop in a text-free strip.
- Only for `"source": "app"` slides, only in carousels (not video shots). The only accepted value is
  `"pad"`. Anything else, or `pad_colour` without `fit`, refuses the storyboard.
- Captions and `"band"` work as on any slide (block centred on y 470).
- Without the key a slide renders exactly as before. `RENDERER3_VERSION` stays `3.0`, so only a
  storyboard that adds the key is re-rendered. The render record shows `"fit": "pad"` and
  `"pad": {crop_px, scale, box [x, y, w, h], colour, colour_from}`.
- The contact sheet still decides. Check the seam between screen and pad, and text cut at the band edges.

**Stock licences.** Only Pixabay (Pixabay Content License), Pexels (Pexels License) and Wikimedia
Commons files under CC0 1.0: free commercial use and modification, no attribution needed. The file
host, the page host and the licence URL must belong to the same library; the licence URL must be that
library's licence page exactly. Every stock asset must carry `declared` with
`no-identifiable-faces`, `no-logos`, `not-ai-generated`, written after looking at the asset page; pages
or files whose slug says `ai-generated` / `ai-created` are refused. No TikTok or Instagram library music,
no AI imagery, no faces that could read as a testimonial, no logos.

**Downloads fail loudly.** Every asset and the sound bed are downloaded before anything is encoded.
A URL that fails after 3 tries, redirects to another host, is too large, or isn't the media type it
claims fails that storyboard (status `failed` in the summary, the run fails). There is no fallback image.
A trim (`start` + `duration`) or frame time (`at`) past the end of the clip is refused.

**Captions (TikTok-native).** White bold text, black outline (size/11 px) and a soft blurred shadow, in
the top third of the safe area (block centred on y=470, between y=250 and y=800; x centred on the safe
area, 60 px left / 140 px right margins). Sizes 92 → 84 → 76 → 68 px, max 3 lines, measured in pixels;
never smaller. **At most 8 words per caption screen** (a word = a token with a letter or digit).
`"pop": "words"` reveals the caption word by word, 0.15 s per word, without moving the layout.
- `outline` (stock): over the footage, with a light top scrim so white text reads on bright skies.
- `band` (app screens): on a full-width 88 % black band, so the caption never sits over readable UI
  (REVIEW-RULE.md rule 3).
- **Solid band (optional, 13 Dec 2026).** At 88 % the band is still see-through: UI text right under it
  shows through and fails REVIEW-RULE.md rule 3 when the crop has no text-free strip at the caption
  height (the 13 Dec fr-r13 review: 13 of 22 ids). Add `"band": "solid"` to make the band opaque
  (alpha 255), so it hides what is under it:
  - top level (`"band": "solid"` next to `"kind"`): every shot or slide drawn with `caption_style: band`;
  - or on a single shot / slide (`{"asset": …, "band": "solid", …}`), which also works when the top
    level has no `band`.
  - The only accepted value is `"solid"`. Anything else (including `null`) refuses the storyboard. To
    keep the default, leave the key out.
  - It changes nothing for `outline` shots/slides or the end card (they have no band).
  - Without the key a storyboard renders exactly as before. Adding it changes the file's sha256, so only
    that storyboard is re-rendered on the next push. `RENDERER3_VERSION` stays `3.0`, so no other id is
    re-rendered (see **Cache**). The render record marks such shots/slides with `"band": "solid"`.
  - A solid band hides only the strip it covers (caption block + 36 px above and below). UI text above
    or below it stays visible, and so does anything cut at the band edge. The contact sheet still decides.

**Text shaping.** All text is drawn with Pillow. Arabic uses Pillow + libraqm (HarfBuzz/FriBiDi),
checked at start-up by a joining test; without it, Arabic storyboards are refused, never drawn with
unjoined letters. Every character is checked against the chosen font (no tofu): Arabic lines use Noto
Sans Arabic Bold (or Noto Naskh Arabic Bold), Latin lines Noto Sans Bold, which covers French accents,
« », ’ and œ. A line mixing Arabic and Latin letters is refused: put the Latin word (app name) on its own
line with `\n`, and use Arabic-Indic digits (٠-٩) and Arabic punctuation (، ؟) in Arabic lines.

**Sound bed.** The sound is trimmed from `start`, faded in 0.5 s and out 1.2 s, then loudness-normalised
in two passes (EBU R128 `loudnorm`, I = -14 LUFS, TP = -1.5 dBTP, LRA 11). The finished MP4 is
measured again; outside -14 ± 2 LU the render fails. The measured value is in the record and the summary.

**End card.** Full-bleed too: the last shot's final frame, blurred and darkened, with the app name and
the store line. It must name the subscription in the storyboard's language (subscription / abonnement /
اشتراك).

**Truth guard.** No "free", "gratuit" or "مجان…" in any caption, slide, end card or post caption. The
post caption must name the subscription; so must the last slide of a story carousel, and the last
slide of every carousel must be a real app screen. Every declared asset must be used (the credit list
stays exact).

**Hold.** `"_hold": "<reason>"` keeps a storyboard out of the render set, as in schema 1.

**Cache.** Unchanged storyboards (same sha256 and renderer version, outputs present) are skipped; their
contact sheet is still written. `force` re-renders.

## Sound design (optional, 15 Dec 2026)

Why: every video had one music bed and nothing else (measured 15 Dec: cs-ar-r3-014-m1 -14.3 LUFS and
mm-ar-pov-002 -15.7 LUFS, both music only): no hook sound, no hits on cuts or captions, no beat sync.
Code: `.github/render-shorts/sound_design.py` (its docstring is the full reference), effects:
`.github/render-shorts/sfx_library.json`, tests: `.github/render-shorts/test_sound_design.py`.

**Opt-in.** A storyboard without the keys below renders exactly as before; `sound_design.py` is not even
imported for it and `RENDERER3_VERSION` stays `3.0`, so no existing media is re-rendered.

```json
  "auto_sfx": true,                 // hook hit (peaks at 0.05 s), whoosh on every cut, pop per caption screen
                                    // (per word only with "pop": "words"), tick per counter step, impact on
                                    // the payoff shot, the app's signature sound on the end card
  "snap_cuts_to_beats": true,       // each cut -> nearest beat of the bed within +/-0.25 s; payoff -> downbeat
  "sfx": [{"at": 3.1, "id": "camera-shutter", "gain_db": 4}],   // by hand: "at" = where the effect's
                                    // loudest point lands; gain_db = dB above the bed, 3..6 (default per effect)
  "loop": true,                     // default in sound-design mode: last 0.5 s crossfades into the music just
                                    // before sound.start, so a replay runs on without a jump
  "sound": {"start": "auto", ...},  // optional: first strong downbeat of the bed (never a slow intro)
  "shots": [{"payoff": true, ...},  // the reveal shot (default: the last shot)
            {"counter": {"at": 0.4, "steps": 6, "every": 0.15}, ...}]   // a number counting up in the footage
```

Rules the renderer applies:
- At most about one effect per 0.6 s. When two would collide, the higher one wins: hand-placed > hook >
  payoff > end card > cut > counter tick > caption pop. Word pops and counter ticks of one caption/counter
  are a train (0.1 s apart). Everything dropped is listed with its reason.
- Every effect's loudest 50 ms sits 3-6 dB above the bed at that moment (measured at render).
- The bed ducks 6 dB under every effect (30 ms attack, 250 ms release). There is no voice track yet; a
  future one feeds the same ducker.
- Signatures: MishMish = soft chime (end card) + phone-lock click (payoff); CleanStreak = milestone ding
  (end card) + counter tick; Angle Mort (`app` "anglemort") = quiz correct (end card) + turn-signal tick;
  `error-buzz` for a wrong quiz answer by hand. Three of these (lock click, turn-signal tick, quiz correct)
  have no file URL yet and use a recorded fallback (ui-click, counter-tick, milestone-ding).
- The renderer refuses the render when: the first 0.4 s measure under -30 LUFS; true peak is above
  -1.0 dBTP; integrated loudness is outside -14 +/- 2 LU; an `sfx` id is not in the library; two hand-placed
  effects are closer than 0.6 s; `gain_db` is outside 3-6; the bed start lands on a quiet intro (first
  second more than 10 dB under the track median); numpy/librosa are missing (fail closed).
- `report3.json` and the render record get `sound_design`: bed tempo (BPM), beat grid and downbeats in video
  time, energy per second, the strongest energy rise ("drop", source and video time: put the payoff
  there), every cut snap with its offset, every effect placed (time, id, file used, dB above bed, gain) or
  dropped, the ducking depth reached, the loop crossfade and the final loudness checks.
- Effects come only from `sfx_library.json` (Mixkit Sound Effects Free License; Pixabay Content License
  also accepted), downloaded at render like the bed and recorded with URL, page, licence and sha256. Once a
  `sha256` is pinned in the library, a changed file is refused.

Choosing effects: the authoring session could not listen to audio. Effects were chosen by title, category,
file size (duration) and by where they appear in Mixkit's lists, then checked by an A/B listening review
(cs-ar-r3-014 vs cs-ar-r3-014-sfx). Treat the library as a first pass until that review is in.

## Review (before anything is posted)

The coordinator judges each contact sheet (`<app>-<id>.contact.png`): the video sheet holds the frame at
0.3 s, the middle of every shot and the end card; the carousel sheet holds every slide. REVIEW-RULE.md
applies, read for full-bleed renders as follows:
- App-screen cells show app UI by design (that is the point of full-bleed screens). They fail if a store
  headline, a device frame, a status bar clock or personal-looking data shows, or if the caption is not on
  its band or covers the thing it talks about.
- Stock cells fail on any identifiable face, logo, readable sign or AI look.
- Captions: max 8 words, white with an outline, inside the top third, true to the live listing, no "free".
- Listen once: the sound bed must be calm, without clicks, and not louder than speech-level content.

The samples (`mm-fr-r3-f4-asr-001`, `mm-fr-r3-f2-30jours-001`, `cs-ar-r3-f4-ramadan-001`,
`cs-ar-r3-f3-7tips-001`) were written without seeing their sources; crops and stock frame times must be
confirmed on the first contact sheets.
