# Reviewing renderer 3 lint

Open the render artifact's `posters/<app>-<id>.lint.json` beside the matching
`.contact.png`. A **FAIL** is a candidate hard-fail. Confirm it on the sheet,
then inspect the full-size slide or play the indicated interval if the sheet
misses a transition. A **PASS** never replaces looking. Check underlying app
text, truth, readability, crops and demo data separately.

The default `--lint report` preserves the render exit code, including existing
failures. Explicit `--lint enforce` also fails the run on a lint FAIL or ERROR.
Both fresh and unchanged outputs get checked. Held or invalid boards have no
new review sheet or lint. Check `report3.json` for each board's `lint` and
`lint_file` or `lint_error`. An ERROR means the check was incomplete.
The workflow's separate results-branch copy filters poster extensions, so use
the full artifact for JSON.

## Reading the evidence

`checks` gives the worst status per applicable rule. Filter `observations`
by `status` for individual measurements. `shot` starts at zero, including for
slides. Add one for the sheet label. The end card follows the last shot.
`time_s` is absolute video time in seconds, or zero on a viewer-paced slide.
A slide's source seek time is unrelated to reading time.

| Check | Passing boundary and interpretation |
|---|---|
| margin | Stroked text boxes stay at least 6% inside each edge, rounded to 65 horizontal and 115 vertical pixels at 1080 × 1920. |
| right_ui, bottom_ui | Right edge ≤ 950 and bottom ≤ 1536. Boxes use left, top, right, bottom order. Shadows and background bands are excluded. |
| caption_lines | At most two visible lines after wrapping. A slide title and subline share one caption layer and count together. End-card fields are separate from captions. |
| caption_layers | Within a shot, distinct caption screens need a gap of at least 100 ms. A direct switch gives 0 ms and warrants inspection even without simultaneous pixels. Word reveals replace the same layer. Cuts reset the check. |
| upscale | At most 1.25×. Use the larger of output width / crop width and output height / crop height, times the last frame's push-in zoom. Source dimensions come from the media probe. The renderer truncates crops to even pixels. Internal supersampling adds no source detail. |
| static | At most 2.0 s between cuts or new text, including word reveals. Disappearance alone adds no text. Assume video and push-ins move. The end card is still after its fade. Slides have no authored duration. |
| family, palette | Every painted line must match the first font family and foreground/outline colors, including the end card. Background opacity and source imagery are outside this check. |

The checker uses only Python's standard library and renderer helpers. The
existing render process supplies its text engine. It replays placement with
the same anchor, stroke, shaping and fonts used for drawing. Cached media
may have used other installed fonts. No OCR or pixel motion analysis runs.

## Offline tests

From the repository root run `python -m unittest discover -s .github/render-shorts/tests -p "test_prelint.py" -v`.
The four storyboard copies are pinned. The three MishMish inputs come from
`2cd5781`, CleanStreak from `55fce59` before the date fix.
`measurements.json` stores matched source sizes and carousel word counts per
rendered line from the corresponding media records. The French record predates
the latest edit, so tests use the current explicit breaks. Synthetic boxes
exercise thresholds without Pillow. Only a render verifies real glyph bounds.
