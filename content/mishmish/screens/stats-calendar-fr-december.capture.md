# Capture spec: `stats-calendar-fr-december.png` (MishMish, FR, statistics/calendar screen)

Status 2026-12-15: **PNG not committed yet.** This file says exactly which capture must run, what data it
shows, and how the 9:16 crop is measured. It was written by prop:mm:content-fr-calendar-source-december:2026-12-15.

## Why
Today the only calendar source for FR/AR clips is the App Store image
`MM-baseline-fr-iphone-06-insights` (mzstatic, sha256 9abc2977…6f16): the phone is tilted, the demo data is from
September 2026 ("9-15 septembre"), and dense summary text sits right above the grid. In render3's full-bleed 9:16 with a
top caption band, no crop of it shows only the grid (see `content/mishmish/mm-fr-stills-001/frame-03.json`: even the
still crop had to stop at y=1391 px, above the tilted calendar card).

## Files expected here when the capture has run
| file | what |
|---|---|
| `stats-calendar-fr-december.png` | full screen, untilted, unframed, no status-bar clutter, 1206x2622 (402x874 pt at 3x, as the 8 Dec marketing captures) |
| `stats-calendar-fr-december.rects.json` | rectangles in PNG pixels, read from the widget tree with `tester.getRect()` x devicePixelRatio (format below) |
| `stats-calendar-fr-december.provenance.json` | source repo + commit, test file + test name, Flutter version, fixture name, fixed clock, locale, PNG sha256 |

## Capture job (MishMish app repo `mishmish`, Flutter widget/golden-style capture as `ext:mm:marketing-captures-3x`)
1. Reuse the existing 3x marketing-capture harness (the one that produced the fr/en/ar 1206x2622 captures on the PC on
   8 Dec, r3 passed; real app fonts loaded, not Ahem). Add one capture: the statistics screen that contains the month
   calendar (the screen behind store frame 06-insights), locale `fr`, light theme as in the store set.
2. Fixed clock: **Tuesday 15 Dec 2026, 14:10 Europe/Brussels** (after Dhuhr, before Asr). Calendar shows
   **December 2026**: weeks start Monday (French), so 1 Dec is in column 2 and the month has **5 rows** (1-6, 7-13,
   14-20, 21-27, 28-31).
3. Demo data (fixture/test account only, never a real device or account), plausible, not perfect:
   - 1-14 Dec: 5/5 on 9 days; 4/5 on 4 days (the missed one is Fajr on 3, 8 and 11 Dec, Isha on 6 Dec); 3/5 once
     (2 Dec: Fajr + Asr missed).
   - 15 Dec (today): Fajr and Dhuhr logged, Asr/Maghrib/Isha still to come (not shown as missed).
   - 16-31 Dec: empty (future).
   - Any streak/summary figure the screen derives must come from this same fixture (no hand-typed numbers).
     Logged prayers 1-14 Dec = 9x5 + 4x4 + 1x3 = 64, + 2 today = 66.
   - Prayer place in any visible header: Bruxelles (Belgium default calc already in the app). No names, no avatars.
4. Scroll position: scroll so the calendar card is fully on screen, with its weekday header row and all 5 week rows
   visible, and as much empty space (card padding / page background) above the month title as the layout allows.
   Do not hide or restyle real UI to make the crop easier; this is a real screen.
5. Write `rects.json` in the same test:
   ```json
   {"png": "stats-calendar-fr-december.png", "size": [1206, 2622], "dpr": 3,
    "grid": [x0, y0, x1, y1],            // weekday header row + all week rows, no month title
    "grid_rows_only": [x0, y0, x1, y1],  // week rows without the weekday header
    "card": [x0, y0, x1, y1],            // the calendar card's outer rect
    "text": [[x0, y0, x1, y1, "label"], ...]  // every Text/RichText rect on screen outside the grid
   }
   ```
6. Output: the PNG + both JSON files into the task's work folder; a worker byte-copy step (`commit_files`, or
   `work_files` prefetch into a ventures session) commits them to this folder. Sessions cannot write binaries.

## Crop rule ("calendar grid only", render3 full-bleed 9:16, top caption band)
Assumptions (to confirm against render3 / operator content_tools before use): output 1080x1920, the crop is scaled to
cover the frame (crop aspect exactly 9:16), top caption band at output y 220-620 (the renderer-2 constant
`BANDS["top"]` in `.github/render-shorts/render.py`), platform UI: top 220 px, bottom 480 px, right 140 px.

For a crop `[cx0, cy0, cx1, cy1]` in PNG pixels: `s = 1080 / (cx1 - cx0)`, `cy1 = cy0 + (cx1 - cx0) * 16 / 9`.
In source pixels the band covers `cy0 + 220/s` to `cy0 + 620/s`; the bottom UI starts at `cy1 - 480/s`.
A crop passes only if, using `rects.json` with a 12 px margin around every text rect:
1. `cy0`, `cy0 + 220/s`, `cy0 + 620/s` and `cy1` each fall in a row that crosses no text rect (text-free gap);
2. `cx0` and `cx1` cross no text rect and lie outside `grid`;
3. `grid` lies fully between `cy0 + 620/s + 12` and `cy1 - 480/s - 12`, and its right edge is left of `cx1 - 140/s`;
4. no text rect other than the grid's own labels is visible outside the band
   (i.e. none intersects `[cy0, cy0 + 220/s)` or `(cy0 + 620/s, cy1]`).

At full width (1206 px wide, s = 0.8955): the band covers cy0+246 .. cy0+692, the clean image zone is cy0+726 ..
cy0+1608 (882 px = 294 pt), and cy0 can move within 0..478. A 5-row December grid with its weekday row is roughly
230-270 pt on a 402 pt-wide phone, so it fits with margin; a narrower crop (zoom in) shrinks that zone in proportion.
Write the chosen crop and the four checks with their measured numbers next to the PNG (`*.crop.json`), then verify on
a rendered contact sheet (REVIEW-RULE.md) before any storyboard uses it.
