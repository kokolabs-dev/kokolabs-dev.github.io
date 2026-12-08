# Fonts for screens-v3

Same files and names as `../../screens-v2/fonts/README.md` (Atkinson Hyperlegible Next, Atkinson Hyperlegible Mono, Newsreader, all OFL-1.1, from google/fonts `main`). Design sessions can't write binaries, so the coordinator copies these six files into this folder before rendering:

- `AtkinsonHyperlegibleNext-wght.ttf`, `AtkinsonHyperlegibleMono-wght.ttf`, `Newsreader-opsz-wght.ttf`
- `OFL-AtkinsonHyperlegibleNext.txt`, `OFL-AtkinsonHyperlegibleMono.txt`, `OFL-Newsreader.txt`

Until then, the frames render in fallback fonts, so don't judge the typography from screenshots.

Changes in v3:
- No frame uses Mono now. The live timer and the « 12/50 » counter are set in Newsreader with tabular figures, because the Mono zero is slashed too (critique v2, item 3).
- The plan for plain-zero derivatives (« Atkinson Hyperlegible Next AM » and « … Mono AM ») is in `../FONTS-ZERO.md`. Once those files exist, they go in this folder under the names given there.
