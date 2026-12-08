# Fonts for screens-v2

Same files and names as `../../screens-v1/fonts/README.md` (Atkinson Hyperlegible Next, Atkinson Hyperlegible Mono, Newsreader, all OFL-1.1, from google/fonts `main`). The design session cannot write binaries, so the coordinator copies these six files into this folder:

- `AtkinsonHyperlegibleNext-wght.ttf`, `AtkinsonHyperlegibleMono-wght.ttf`, `Newsreader-opsz-wght.ttf`
- `OFL-AtkinsonHyperlegibleNext.txt`, `OFL-AtkinsonHyperlegibleMono.txt`, `OFL-Newsreader.txt`

Until then the frames render in fallback fonts and typography must not be judged from screenshots.

Known font facts that shape the v2 number system (from the v1 review's fontTools check):
- Atkinson Hyperlegible Next has a slashed zero by default and no plain-zero alternate. v2 therefore moves every display number (score, price, countdown, calendar days, dates) to Newsreader, writes dates in words in sentences ("8 décembre 2026"), and keeps Mono only for the live timer and the "12/50" counter.
- None of the three fonts contains U+202F (narrow no-break space). Display prices put the currency in its own span with a fixed gap; check the U+202F width in Flutter on iOS and Android for running text.
