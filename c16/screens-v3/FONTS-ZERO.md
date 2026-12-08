# FONTS-ZERO · plan for plain-zero derivatives of Atkinson Hyperlegible

Date: 2026-12-08. Status: **plan only.** This session can't write binaries and has no command line. No font file was changed or produced.

## Problem
Atkinson Hyperlegible Next and Atkinson Hyperlegible Mono both draw a **slashed zero** by default, with no OpenType alternate (no `zero` feature, no stylistic set with a plain zero; this comes from the v1 review's fontTools check, recorded in `../screens-v2/fonts/README.md`). In the app this gives:
- « 0 s » in red on the timer, which reads as ⌀ "forbidden" (fixed in v3 by showing « Temps écoulé »);
- slashed zeros in prose and CTAs (« 50 questions », « 40/50 », « 20 / 120 », « 640 », « Revoir mes 10 erreurs »).

## Interim rule in screens-v3 (until the derivatives ship)
- Every standalone figure is set in **Newsreader** (`.fig`): score, price, countdown, calendar, **table values, scale labels, counts inside CTAs, the exam counter and the live timer**.
- Mono isn't used any more.
- Numbers inside sentences stay in Atkinson Next and remain slashed. This is the remaining visible debt.

## Licence check
Both fonts are under the SIL Open Font License 1.1 **with no Reserved Font Name** (critique v2, C11; confirm in the `OFL-*.txt` copyright line before starting). OFL 1.1 allows modified versions to be distributed under the OFL. Without an RFN, the name could legally stay the same. We still **rename** the fonts, so nobody mistakes our build for the upstream release and so Flutter can't pick up a system copy of the original by accident.

## Deliverables (for the build task, not this session)
| File | Family name | Change |
|---|---|---|
| `AtkinsonHyperlegibleNextAM-wght.ttf` | « Atkinson Hyperlegible Next AM » | `zero` glyph replaced with a plain oval zero. All masters of the variable font stay compatible. |
| `AtkinsonHyperlegibleMonoAM-wght.ttf` | « Atkinson Hyperlegible Mono AM » | same, keeping the monospace advance width |
| `OFL-AtkinsonHyperlegibleNextAM.txt`, `OFL-AtkinsonHyperlegibleMonoAM.txt` | | the upstream OFL text, plus a line: "Modified by Angle Mort (2026): plain zero. Derived from Atkinson Hyperlegible Next/Mono, Copyright … Braille Institute of America" (copy the exact upstream copyright line) |
| `FONTLOG-AM.txt` | | what changed, the tool, the date, the source commit of google/fonts |

## Method (about 2 h, as the critique estimated)
1. Take the variable TTFs from google/fonts `main` (same files as `fonts/README.md`) and record the commit hash.
2. In FontForge (or `fontTools` + a glyph script), open each master. Copy the outline of the letter **O**, scaled to figure height and digit width (Next: match the advance of `one`–`nine`, proportional and `tnum` variants; Mono: fixed width). Alternatively, delete only the slash contour from `zero` if it is a separate contour (check this first, since it is the cleanest option).
3. Keep the point structure identical across masters so the variable font still interpolates. Check this with `fontTools.varLib.interpolatable`.
4. Apply the same change to the `zero.tf` / `zero.lf` variants and any `zero.slash` / `zero.zero` aliases if they exist.
5. Rename: update the `name` table IDs 1, 4, 6, 16, 17 and 25 to the new family and PostScript names. Change the `fvar` instance names too.
6. Check: `fontbakery check-googlefonts` (only the licence/naming/outline checks matter), plus a render of « 0 10 20 40/50 640 0 s » at 13/17/64 px next to the upstream build.
7. Add the files to `fonts/`. Point `fonts.css` and the Flutter `pubspec.yaml` at the AM families. Once the derivatives ship, remove `.fig` from CTA counts and the timer only where Newsreader was a stopgap: the timer can go back to Mono AM, and counts in prose can stay in Atkinson.

## Decision still open
- Whether, once the derivatives exist, the timer should go back to Mono AM or stay in Newsreader tabular. v3 uses Newsreader. Decide on the rendered comparison.
- Who does it: a Windows worker task with FontForge or fontTools installed. Proposed as a follow-up in RESULT.md.
