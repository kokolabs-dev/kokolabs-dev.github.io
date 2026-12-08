# C16 « Angle Mort » · screens-v3

Date: 2026-12-08. Input: `research/c16-critique-v2.md` (v2 scored Usability 7, Visual craft 7, Beauty/coherence 6.5, Conversion/ethics 8, Copy 7.5; total 36) and the owner's quality bar (`research/quality-bar-design-language.md`). screens-v1 and screens-v2 are untouched. v3 started as a copy of v2: every v2 frame was re-read and rewritten here.

**Status: written, not yet rendered or looked at.** This session had no browser, no command line, and the font files aren't in the folder yet (`fonts/README.md`). Layouts were checked by adding up element heights against 844 pt (800 for frame 11), not by a screenshot. Per PRINCIPLES #10, v3 isn't done until the coordinator renders it with the real fonts and an independent reviewer looks at it. The icon board (23) is ready for the DPR-1, squint, tinted and monochrome checks, but **this session hasn't seen it rendered**.

## What's in the folder

| Path | Content |
|---|---|
| `01`…`25`, `27`…`31` | 33 frames at 390×844 (11 at 360×800). New: 06 reading phase, 12d / 16d / 17d dark, 24 / 25 « Angles morts » tab, 27–31 purchase states. There is no 26: Progrès was removed |
| `22-…`, `23-…` | diagram board; icon v3 board (1024 and small masters, 29/40/60, squint blur, iOS tinted, Android monochrome, tab icon) |
| `scenes/*.svg` | the priority-to-the-right diagram as files (light, dark, light with « toi »). They replace 12 inline copies |
| `frames.css`, `paywall.css` | shared CSS (v2 plus v3 changes); the paywall table now lives in one file |
| `strings-fr-BE.json` | every string keyed (`data-k` / `data-k-aria` on every element) |
| `GLOSSARY-fr-BE.md` | one term per concept, with sources |
| `tokens.json` | v3 tokens: sheet colours, numbers, container rule, exam flow, icon |
| `FONTS-ZERO.md` | plan for renamed OFL derivatives with a plain zero (no binaries) |

Coordinator v2.1 fix: `.content { overflow: hidden }` is in `frames.css`. `.qbody` also clips, so scrolled content never draws under the tab bar or a pinned button.

## The 10 items

### 1. Exam flow (C1): **done for what is confirmed; two points designed as flags, not promised**

**What the official sources say (checked 8 Dec 2026):**

| Point | Brussels, [be.brussels permis B](https://be.brussels/fr/transport-mobilite/permis-de-conduire-et-immatriculation/obtenir-son-permis/formation-la-conduite-et-examens-pour-le-permis-de-conduire-b) | Wallonia, [wallonie.be](https://www.wallonie.be/fr/demarches/passer-le-permis-de-conduire-theorique-categorie-b) (updated 02/12/2026) + [autosecurite.be cat. B](https://www.autosecurite.be/permis-de-conduire/examens/categorie-b/) |
|---|---|---|
| 50 questions, multiple choice | yes | yes (both) |
| Time per question | « 15 secondes maximum » | **not on either official page**. [Touring (Wallonia page)](https://www.touring.be/fr/node/2602) says 15 s. [permis-online.be](https://permis-online.be/theorique/deroulement-examen/) says « 20 en Wallonie depuis le 18 novembre 2026 », with no official source found |
| Total length | « Durée d’environ 30 minutes » | not stated (Touring: « environ 30 minutes ») |
| Pass mark | 41/50 | 41/50 (autosecurite.be) |
| Error | −1 | −1 |
| Serious offence (3rd/4th degree) | −5 | −5, also for exceeding the speed limit (autosecurite.be) |
| Two serious errors | fail (« synonyme d’échec »), also for errors on the maximum speed | the exam ends in failure (autosecurite.be) |
| Question read aloud first | **not stated** | **not stated** |
| A tap commits / no Valider | **not stated** | **not stated** |
| Unanswered question | **not stated** | **not stated** |

Read-aloud, tap-to-commit and « unanswered = −1 even on a serious offence » come **only from a commercial prep site** ([permis-online.be](https://permis-online.be/theorique/deroulement-examen/): « chaque question est d’abord lue oralement par une voix enregistrée. Ensuite, un décompte de 15 secondes […] démarre », « la question suivante s’affiche immédiatement », an unanswered question costs 1 point « même si la question porte sur une infraction grave »). Indirect support: 50 × 15 s is 12.5 min against an official « environ 30 minutes », which fits a reading phase of about 20 s per question.

**Decisions:**
- **« 12 min 30 max » is gone.** It now reads « environ 30 minutes » (04 detail, 05 title), the official Brussels wording.
- **Reading phase (06, new):** the question is read aloud by TTS. The timer bar stays full and still, the label reads « Lecture… », and the answers are visible at 60 % and inactive. The 15 s start after the reading. There's a voice on/off toggle in the header's trailing slot (for the bus). This follows the only description available and the 30-minute evidence. It is **not officially confirmed**, so the engine keeps it behind `exam.readingPhase` (tokens.json `examFlow`), and the copy describes **our** mock (« La question est d’abord lue à voix haute »), not the real exam.
- **Tap commits (07):** no more « Valider ». A tap inverts the row for 150 ms (« Réponse enregistrée »), then the next question comes. Same status, behind `exam.tapCommits`. Review (15) keeps select + « Vérifier », because it is untimed.
- **« Comme le jour J » is removed** from the intro title. The copy no longer promises exam fidelity on the unconfirmed points. Welcome says « au format officiel : 50 questions chronométrées, 41/50 », which is confirmed.
- **Unanswered question on a faute grave:** no official rule. The app counts it as **−5** (the prudent reading: no answer is not the right answer, and a mock that is a bit harsher doesn't create false confidence). The intro says so openly: « Sans réponse sur une question de faute grave : −5 ici, par prudence. » On the sheet it is a dashed Fault cell with a « 5 » (token `unansweredGrave`). This contradicts permis-online.be (−1). Re-check when an official source or a candidate's account confirms it.
- **Two fautes graves = fail whatever the score** is now stated (05, 12), as the official Brussels and Wallonia pages say. The v2 line « tu ne peux plus dépasser 40/50 » was arithmetic, not the rule.
- **Wallonia timer:** the frames show Brussels (15 s). The per-question value is a region config value (`intro.row.time.value` = « {s} s »). Wallonia stays at 15 s until an official source confirms the claimed 20 s.
- **Not designed:** autosecurite.be reportedly says the exam is stopped early once 38/50 can't be reached. I got that line from a summarised fetch, not verbatim, and it conflicts with the 41/50 mark. I didn't design it; it needs a verbatim re-check.

### 2. Exam sheet colours, slimmer result (C2–C4): **done** (12, 12d, 13, 14)
- Correct = `block` #E9E2D3 (dark #2B313E). Error = 2 pt Fault inner outline + 12 % Fault fill. Faute grave = solid Fault + « 5 » (white in light mode; Ink in dark, because white on #F28B82 is under 3:1, which I chose to deviate on). Unanswered = 1.5 pt dashed (shown on 13).
- Score shown **once** (Newsreader 60), plus **one** 4 pt bar inside the score block with the 41 tick and two labels (« 41 pour réussir », « 50 »), all in Newsreader. The ledger « 50 − 10 − 1 » is gone; its content moved into the teaching line (« −10 pour 2 fautes graves, −1 pour 1 erreur… »). There are 8 pt under the verdict.
- 14: four theme rows, 4 + 3 + 2 + 1 = **10 = the error count** (Dépassement Q34 is back). 12: 3 rows = 3 errors. 13: 2 rows = 2 (1 grave + 1 unanswered).
- C17 (touch targets): the sheet is **no longer tappable**. It's one image with a summary label, and the « Touche une case » hint is gone. Errors open through the 44 pt+ theme rows and « Revoir ».

### 3. Zeros (C11): **done as an interim; derivatives planned, not built**
- Newsreader `.fig` for table values (« 20 », « 120 », « 1 »), scale labels, CTA counts (« Revoir mes **10** erreurs », « Suivante · **2/3** », « Revoir les **12** », prices on buttons), Home percentages, review counter, **and the live timer and « 12/50 » counter**, because Atkinson Mono's zero is slashed too. Mono is no longer used.
- 08 shows « Temps écoulé » in words instead of « 0 s ».
- `FONTS-ZERO.md`: plan for « Atkinson Hyperlegible Next AM » / « Mono AM » (renamed OFL derivatives with a plain zero, about 2 h, FontForge/fontTools, steps and checks).
- Still slashed until the derivatives ship: zeros inside running sentences (« 50 questions », « 20 questions sur les fautes graves »).

### 4. Icon v3 and tab icon (C6, C7): **drawn; visual tests prepared, not yet looked at**
- Housing #8E95A5 on the Ink tile, ≈ 5.5:1 (calculated). The small-master arm is 14 units × 0.88 = **12.3 %** of the tile. The mirror is tilted **−8°** (same angle on 01, 25 and the tab).
- Colours match 01: white glass with an Ink edge, Signal zone, solid Ink divider. 01's housing stays Ink because 01 sits on Paper.
- Board 23: both masters at 256, real size 60/40/29 on light and dark home screens (to be viewed at DPR 1), a 1 px blur « squint » row, iOS tinted (simulated) and Android monochrome (glass as a hole, zone inset so it doesn't merge with the rim).
- **Tab icon:** solid divider and a filled zone in both states. The active state adds a 22 % glass fill. Same tilt. No dashes, so no ticket look.
- Open: the zone/housing luminance contrast is only ≈ 1.4:1 (the hues differ). The Ink glass edge is the mitigation. Judge it on the render.

### 5. « Angles morts » tab; Progrès (C8): **done; Progrès removed**
- 24: title « Tes angles morts », a large count (« 12 questions à revoir », Newsreader 64) with « dont 2 fautes graves ». One card with the exit rule (« …juste deux fois, à des jours différents ») and the primary « Revoir les 12 ». « Par thème » navigation rows with counts in Newsreader (5 + 4 + 2 + 1 = 12, graves noted per theme), then « 7 questions sorties cette semaine ».
- 25: empty state. The welcome mirror with an empty blind-spot zone, « Rien dans le rétro pour l’instant. », what will arrive here and how it leaves, and « Faire 10 questions ».
- **Progrès removed** (3 tabs: Accueil, Angles morts, Réglages). Its useful parts already exist: the countdown, the last mock and its mini sheet, and theme percentages on Home, plus « sorties cette semaine » on 24. A fourth tab without its own job would be an empty screen to maintain.

### 6. Free mock and quitting (C9): **done**
- Policy: the free mock is **one fixed 50-question set, restartable from question 1 until it's finished**. It counts as used only when finished. Copy on 04, 05 and 09: « Tu as droit à un seul examen blanc gratuit. Si tu dois t’arrêter, tu le recommences depuis le début : il compte quand tu le termines. »
- 09: the question is **hidden** while the quit sheet is open (« Question cachée pendant la pause »), and the timer is paused. « Quitter » is no longer destructive, so it's a normal text button.
- Conflict noted: the critique's copy table proposed « Si tu quittes, tu perds ton seul examen blanc gratuit ». That's superseded by its own item 6 (restartable), so the copy follows item 6.
- Trade-off: a fixed restartable set can be partly memorised by quitting late. That's accepted for a single free mock, because it protects against the phone-call 1-star review.

### 7. Purchase states: **done** (27–31; 19 kept)
- 27 success (iOS): a calm confirmation, what you now have, « Commencer un examen blanc ». No confetti.
- 28 pending (**Android**, Google Play pending payments): no buy button (prevents a double purchase), « Paiement en attente », the Pass unlocks on its own when confirmed, « Voir dans Google Play ».
- 29 failed (iOS, store error): what happened and what didn't (« rien n’a été acheté »), with « Réessayer · 12,99 € » as primary. A **user cancel shows no message** (back to 18).
- 30 restored (iOS, Réglages › Achat): a 4 s status message announced to VoiceOver, the card « Actif sur ce compte Apple » with the purchase date. The « nothing found » case has keys `purchase.restore.none.*`.
- 31 offline (iOS): no price means no buy. « Réessayer », plus a reminder that free themes and angles morts work offline. It differs from 19 (connection present, price not loaded).
- Every platform string has .ios/.android variants. Android beyond these: 19 and 28 only (see « Not done »).

### 8. Copy table, glossary, strings: **done (LanguageTool not run)**
- All rows of the critique's fr-BE table are applied: 04 (body deleted, « Gratuit · une fois », « Aller à l’accueil »), 05/09 (see item 6), 06 « Moi, parce que je vais tout droit. », 13 « 3 points de marge. Une faute grave de plus et c’était raté. », 14 « Raté à 1 point près » / « Pas de faute grave, mais 10 petites erreurs. », 16 « …cette question sort de tes angles morts. », 18 « Avec le Pass : … » and « Nouveau code de la route prévu le 1er juin 2027 (SPF Mobilité) : questions mises à jour sans supplément. », 21 « Gratuit sans le Pass » / « questions sur les fautes graves » / « Payé une fois. ».
- One glossary (`GLOSSARY-fr-BE.md`, also summarised in `strings-fr-BE.json` `_meta.glossary`). « code de la route » is used everywhere in the UI (16 source line, 18, 27).
- `strings-fr-BE.json`: every visible and accessibility string in the 33 frames has a key. Removed keys are listed in `_meta.changes_from_v2`.
- **Not done in this session:** LanguageTool fr-BE, the cold second reader, and nl-BE (no command line, out of this brief's scope).

### 9. Dark variants, blink (C5, C16): **done**
- 12d, 16d and 17d are new. Dark cars have a 1.5 pt Paper 80 % outline around the body **and** wheels (`scenes/prio01-dark.svg`, used by 10 and 16d).
- « Le clignotant »: **only the bar** blinks (opacity 1 → 0.3 at 667 ms). The digits stay at 100 % and bold (#F28B82 on Ink ≈ 6.9:1).

### 10. Polish: **done**
- **16:** after « Vérifier », the diagram becomes a 120×96 pt thumbnail beside the question (tap to enlarge). The explanation starts at about 525 pt. The button sits in a solid container with a 16 pt fade above it, the only gradient allowed (tokens).
- **One container system:** borders only on choices (answers, region and start rows, secondary buttons), hairlines for navigation (results, Home, Réglages, Angles morts), and **at most one card per screen** (03 calendar, 17 Aujourd’hui, 21/30 status, 24 rule). v2's borderless cards on 03/17/21 were reduced to this.
- **02:** detail lines dropped; the block sits in the thumb zone with 84 pt rows and serif names; Flanders link added. **21:** the empty lower 40 % now holds useful help rows (purchase problem, refund via Apple).
- **01:** the car in the blind spot is Vitre with an Ink outline and red tail lights. The mirror is bigger (350 pt wide, about 300 pt tall), tilted 8°, and the hero sits lower so the empty paper is gone.
- **« 1er »:** `font-variant-position: super` with line-height 0 (18, 20).
- C14 (04): the empty exam sheet now spans the full row width. C15: « 20 / 120 » has a unit (« Questions sur les fautes graves ») and Newsreader values next to the ✓.

## Not done / open
- Render and look (PRINCIPLES #10): every frame, the icon tests at DPR 1, and the « sups » rendering in Atkinson (if the font has no `sups`, the browser synthesises it).
- Plain-zero font derivatives (plan only).
- Android frames beyond 19 and 28 (critique item 7 « Android beyond the paywall »): only the status bar and gesture bar differ in the current frames. A full Android pass (Material back, 48 dp, system sheet) is a follow-up.
- nl-BE strings, LanguageTool, second reader.
- Official confirmation of reading phase, tap-to-commit, unanswered scoring, and the Wallonia timer.
- Demo content (640 / 120 / 20, theme names, Art. 12.3.1) must match the real question bank before store screenshots.
