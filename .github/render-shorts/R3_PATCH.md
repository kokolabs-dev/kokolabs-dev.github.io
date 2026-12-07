# Renderer r3: changes to apply to render.py (spec for the wiring session)

Why this is a spec and not a diff: this review branch was cut from `operator/pages` (cf391b2), which has no `render.py` or `content/`. The authoring session had no command line and could not get the 31 KB file verbatim (the web reader caps quotes at 125 characters). A blind rewrite would put the working renderer at risk, including the Arabic/raqm path (run 47654826108: 4 clips in 2.5 min). So the self-contained parts ship as new files (`contact_sheet.py`, `content/REVIEW-RULE.md`), and this file says exactly what to change in `render.py`. Facts about the current renderer come from `content/README.md` on `operator/content-render-batch2-2026-12-06`: 0.3 s crossfades, captions on an 85% dark box, safe area 60/140/220/480, `fit` contain/cover, zoom 1.0–1.6, unknown keys rejected.

## 1. Contact sheet per clip (method fix: every review looks)
- After the poster is written in `render_storyboard`, call
  `contact_sheet.write_contact_sheet(mp4, durations, report_dir/"posters"/f"{app}-{id}.contact.png", xfade=XFADE, end_card=end_card_duration)`.
  `XFADE` is the renderer's real transition length: 0.3 now, 0 once `transition: "cut"` is in (§4).
- Put the sheet in the same folder as the poster copy so the existing ci-results publishing step carries it. Check that `render-shorts.yml` copies the whole `posters/` folder and not just `*.jpg`. If it only copies `*.jpg`, that one glob is the only CI change needed.
- Add `"contact_sheet": "<file>"` to the render record and link the sheet in `body.md` next to the poster.
- A missing contact sheet is a render error, not a warning.
- Also write the sheet for cached (skipped) storyboards when it's missing.

## 2. Source images (new shot keys; bump the renderer version so the cache invalidates)
- `crop`: `[x0, y0, x1, y1]`, normalised 0–1, applied to the source *before* any zoom or pan. **Required** when the host is `*.mzstatic.com`, and validation fails without it. The crop must cover only the phone screen, below the store headline and inside the device frame.
- The preferred source is `content/<app>/screens/*.png`: clean in-app captures from the apps' CI smoke tests, demo data only. Add a validation warning in `notes` and `body.md` when a clip uses store screenshots while `screens/` exists for that app.
- Drop the blurred full-screenshot backdrop. A blurred store screenshot still shows headline shapes and reads as an ad. Use a solid `brand.bg` instead.

## 3. Captions, TikTok-native
- Captions are 84–96 px Noto Sans Bold, white, with `borderw=6` black outline and a soft shadow (`shadowx=0:shadowy=4:shadowcolor=black@0.6`). Remove the 85% box.
- Allow **2 lines max**, measured in pixels against the safe-area width (880 px), not 22 characters. Try 96, then 88, then 80 px. Refuse the storyboard if the text still doesn't fit in 2 lines at 80 px. Never shrink below that, because small text is exactly what failed.
- New shot key `caption_band`: `"top"` or `"bottom"`, default `"top"`. This is a layout, not an overlay. The frame splits into a solid `brand.bg` band (y=220–620 for top, y=1000–1440 for bottom) and an image area that fills the rest. The cropped image is placed with `contain` inside the image area, so the caption can never sit over UI by construction.
- Remove `text_position: middle` and the over-image caption mode. Rule 3 of REVIEW-RULE.md otherwise depends on the geometry guess that already failed twice.

## 4. Native pacing, not a slideshow
- New top-level `transition`: `"cut"` (default for new storyboards) or `"xfade"`.
- Each shot opens with a 0.25 s punch-in from 1.00 to 1.06 and then holds. This replaces the continuous Ken Burns drift.
- Shot durations are 1.5–2.5 s. The end card is 2.0 s.
- Honest limit: still frames can't fully read as native TikTok. The real fix is a screen recording of the app in use (CI smoke video, demo data), which needs an `video` shot type. That's out of scope here and listed as a follow-up in RESULT.md.

## 5. Hook frame (0.0–1.5 s)
- Shot 1 shows only the hook caption plus one visual.
- New key `hook_visual`: `"blur"` (default) or `"sharp"`.
  - `"blur"`: for t < 1.2 s the image is drawn with `gblur=sigma=24`, then it sharpens over 0.3 s. Nothing in the image can be read at 0.3 s.
  - `"sharp"`: allowed only when the crop is a text-free visual (the cat, a badge without labels), and the contact sheet's hook cell must prove it.
- The hook caption is 96 px in the top band.
- Validation: shot 1 must have `text`.

## 6. Storyboards r3 (apply on the content branch; captions ≤ 2 lines, listing-backed, no "free")
Crops must be set by looking at the source image. Then the contact sheet decides PASS or FAIL. Starting crops: CleanStreak store shots are 1290x2796 with the headline in roughly the top 22%, so start at `[0.06, 0.26, 0.94, 0.96]` and tighten to the element named below.

**cs-en-002** (dry January), transition cut, total ≈ 11.5 s + 2 s end card:
1. 2.0 s, `2-Milestones`, crop to the milestone badge only, hook_visual blur, top: "Doing a dry\nJanuary?"
2. 2.2 s, `3-Daily`, crop to the check-in card, top: "Set it up\nbefore Jan 1."
3. 2.2 s, `2-Milestones`, crop to the streak + milestones list, bottom: "Follow your streak,\ncelebrate milestones"
4. 2.4 s, `05-ai-coach`, crop to one coach message bubble, top: "Talk with\nan AI coach"
5. 2.4 s, `06-savings-and-reasons`, crop to the reasons card only (no savings figures unless demo), top: "Keep your reasons\nfor change close"

**cs-en-003** (opinion hook):
1. 2.0 s, `1-Streak`, crop to the streak ring/number, hook_visual blur, top: "Counting days isn't\nthe hard part."
2. 2.2 s, `3-Daily`, mood check-in, top: "Check in with\nyour mood"
3. 2.2 s, `07-daily-workbook`, one exercise card, top: "Practical daily\nexercises"
4. 2.2 s, `04-books`, book covers row, bottom: "Books and\nguided content"
5. 2.6 s, `05-ai-coach`, coach bubble, top: "Suggestions based on\nyour recent urges"

**mm-fr-001** (companion hook; MM-S01 companion-first 11.0% vs 4.9%, not conclusive):
1. 2.0 s, `03-companion-room`, crop to the cat + room (no labels), hook_visual sharp *only if* the hook cell shows no text, top: "Une appli de prière\navec un petit chat"
2. 2.2 s, `03-companion-room`, tighter on the cat, bottom: "Salue ton chat dans\nsa chambre douillette"
3. 2.4 s, `01-prayer-times`, prayer list only (no headline), top: "Les horaires de\nprière de ton lieu"
4. 2.2 s, `02-focus`, top: "Un écran calme\npour la prière"
5. 2.2 s, `04-adhkar`, top: "Garde le fil\nde tes adhkar"

**mm-fr-002** (prayer-tracking hook):
1. 2.0 s, `06-insights`, crop to the week chart without its labels, hook_visual blur, top: "Combien de prières\ncette semaine ?"
2. 2.2 s, `01-prayer-times`, top: "Suis tes cinq\nprières quotidiennes"
3. 2.2 s, `01-prayer-times`, crop on one prayer row with its bell, top: "Une alerte à l'heure\nde chaque adhan"
4. 2.2 s, `06-insights`, calendar part, top: "Ton calendrier et\nton historique"
5. 2.2 s, `05-personal-practice`, top: "Ajoute une pratique\npersonnelle"
6. 2.0 s, `03-companion-room`, bottom: "Avec un peu\nde compagnie"

Keep `_tracking`, `end_card` and `brand` as they are on batch2. Captions are shortened from the existing listing-backed captions without adding claims. The longest lines are 20 characters ("Suggestions based on", "Une alerte à l'heure"). At 80 px Noto Sans Bold they come out at an estimated 850–900 px, so the renderer's fit check may refuse them. If it does, shorten the line instead of shrinking the text.
