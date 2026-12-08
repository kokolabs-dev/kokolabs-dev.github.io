# Fonts for the C16 "Angle Mort" frames

The frames load three OFL-1.1 variable fonts from this folder (never from a CDN). The design session that wrote the frames could not write binary files, so **the font files are not in this commit yet**. Until they are added, the site-check will report 3 failed requests (HTTP 404) per page and the screenshots render in fallback fonts (system sans, Georgia, monospace). Typography must not be reviewed from those screenshots.

Copy these files from https://github.com/google/fonts (branch `main`) into this folder, renamed as shown:

| Source path in google/fonts | File name here |
|---|---|
| `ofl/atkinsonhyperlegiblenext/AtkinsonHyperlegibleNext[wght].ttf` | `AtkinsonHyperlegibleNext-wght.ttf` |
| `ofl/atkinsonhyperlegiblemono/AtkinsonHyperlegibleMono[wght].ttf` | `AtkinsonHyperlegibleMono-wght.ttf` |
| `ofl/newsreader/Newsreader[opsz,wght].ttf` | `Newsreader-opsz-wght.ttf` |
| `ofl/atkinsonhyperlegiblenext/OFL.txt` | `OFL-AtkinsonHyperlegibleNext.txt` |
| `ofl/atkinsonhyperlegiblemono/OFL.txt` | `OFL-AtkinsonHyperlegibleMono.txt` |
| `ofl/newsreader/OFL.txt` | `OFL-Newsreader.txt` |

Raw URLs (listed via the GitHub contents API on 2026-12-08):
- https://raw.githubusercontent.com/google/fonts/main/ofl/atkinsonhyperlegiblenext/AtkinsonHyperlegibleNext%5Bwght%5D.ttf
- https://raw.githubusercontent.com/google/fonts/main/ofl/atkinsonhyperlegiblemono/AtkinsonHyperlegibleMono%5Bwght%5D.ttf
- https://raw.githubusercontent.com/google/fonts/main/ofl/newsreader/Newsreader%5Bopsz%2Cwght%5D.ttf
- https://raw.githubusercontent.com/google/fonts/main/ofl/atkinsonhyperlegiblenext/OFL.txt
- https://raw.githubusercontent.com/google/fonts/main/ofl/atkinsonhyperlegiblemono/OFL.txt
- https://raw.githubusercontent.com/google/fonts/main/ofl/newsreader/OFL.txt

No CSS change is needed after the copy: `fonts.css` already points at these names.
