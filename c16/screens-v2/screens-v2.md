# C16 « Angle Mort » · screens-v2

Date: 2026-12-08. Input: `research/c16-critique-v1.md` (v1 scored Usability 6, Visual craft 6, Beauty/coherence 5, Conversion/ethics 6, Copy 7) and the owner's quality bar (`research/quality-bar-design-language.md`). screens-v1 is left as it was.

**Status: written, not yet rendered or looked at.** This session had no browser and the font files are not in the folder yet. Each layout was checked by adding up element heights against 844 pt (360×800 for frame 11), not by a screenshot. Per PRINCIPLES #10, v2 is not done until the coordinator renders it with the real fonts and an independent reviewer looks at it.

## What's in the folder

| File | Content |
|---|---|
| `01`…`21/index.html` | 21 screen frames at 390×844 (frame 11 at 360×800). Two are dark (10, 20), one is Android (19), the rest are iOS light |
| `22-scene-priorite-droite/` | diagram system board, light and dark |
| `23-icone/` | icon redraw: 1024 master, small-size master, both at 60 / 40 / 29 px on light and dark home screens, tab icon |
| `strings-fr-BE.json` | every user-facing string (key → text). Every text element in the frames carries `data-k` (or `data-k-aria` for accessibility labels), so the nl-BE file can use the same keys |
| `tokens.json` | v2 tokens: number system, line tiers, dark surface, header patterns, motion |
| `frames.css`, `fonts/` | shared CSS; fonts are added by the coordinator (`fonts/README.md`) |

## Top 10, item by item

### 1. Content and logic errors, store risk: **done**
- **Question vs diagram:** the question now says « Aucun panneau ni marquage de priorité ». The diagram also has **no road markings at all**: the centre lines are gone, so even a strict reader can't find a contradiction (06–11, 15, 16, 22).
- **Serious-fault logic:** the v1 line « même avec un bon score » is gone. The result and intro say « Chaque faute grave coûte 5 points. Avec deux, tu ne peux plus dépasser 40/50. » (12, 05). The pass result now says « Une deuxième faute grave, et c'était l'échec. » (13), which is also true: 2 serious faults is a fail by rule and by points.
- **Payment line per platform:** there are separate keys for each platform: `paywall.footer.ios` (« Paiement unique via l'App Store… ») and `paywall.footer.android` (« …via Google Play… »), and the same for `purchase.restore.detail.*` and `purchase.receipts.detail.*`. iOS frames (18, 20, 21) never name Google Play. The Android frame (19) never names the App Store.
- **June 2027:** the line is kept because the official source confirms the date. SPF Mobilité, https://mobilit.belgium.be/fr/route/conduire/code-de-la-voie-publique (page title « Code de la voie publique (01/06/2027) », marked changed 14/07/2026), says: *« Son entrée en vigueur, initialement fixée au 1er septembre 2026, a été reportée au 1er juin 2027 »*. The date has already slipped once, so the copy credits the source and makes no dated product promise: « Le nouveau Code de la voie publique est prévu pour le 1er juin 2027 (SPF Mobilité). Le Pass suivra ses mises à jour, sans supplément. » If the date moves again, only the date changes. Note: `design-research.md` was **not** in this session's inputs, so the date was checked on the official page directly, not through design-research.

### 2. Result screen as the main moment: **done** (12 fail 39/50, 13 pass 44/50, 14 borderline 40/50)
- Verdict with an icon and a word (never colour alone), the score in Newsreader 64, and the ledger « 50 − 10 − 1 » in Newsreader next to it.
- A **0–50 scale** with the labelled « 41 pour réussir » line in Pass green, the pass zone tinted, and the user's score filled. "2 points short" is now something you can see.
- **« Ta feuille d'examen »** (the signature moment, below).
- **« Tes angles morts »** by theme: tappable rows with chevrons, serious faults flagged with a « Faute grave » tag in Fault.
- The fee line « Un examen raté coûte 19 € » is **removed** from the result.
- After the free mock, a quiet 44 pt link reads « Examen blanc gratuit utilisé · Voir le Pass ». It is honest about why the next mock needs the Pass, without using fear.
- **Borderline variant (40/50, 0 serious faults):** « Échec, à 1 point » and « Il en fallait 41. Aucune faute grave : ce sont 10 petites erreurs. »
- **Pass variant (44/50, 1 serious fault):** shows the margin and the risk.

### 3. Number system: **done**
- `body` no longer sets `font-variant-numeric: tabular-nums`.
- `.fig` (Newsreader, lining figures, no slashed zero) is used for the score, ledger, price, countdown, calendar days, the month heading, intro values and the « 5 » marks in the exam sheet. `.fig.t` adds tabular figures where the value changes in place (score, countdown, calendar).
- Mono is used **only** for the live timer seconds and the « 12/50 » counter.
- The timer shows the number in mono and a smaller sans « s » (no more « 9  s »).
- **Price:** « 12,99 » in Newsreader 46 with the « € » in its own span and a fixed 0.12em gap. This avoids the « 12 , 99 € » gap and doesn't depend on U+202F, which none of the fonts contains. In running text and on the buy button, the price keeps U+202F.
- **Remaining issue:** Atkinson Hyperlegible Next has no plain zero, so a zero inside a sentence (« 50 questions », « 40/50 ») is still slashed. Dates in sentences are written in words (« 8 décembre 2026 »). The coordinator should check whether the remaining zeros bother anyone once rendered. The alternative would be Newsreader digits inside sans sentences, which I rejected because mixing faces mid-sentence looks worse.

### 4. Question screen: **done** (06 default, 07 answer selected, 08 time-out, 09 quit confirm, 10 dark with last seconds, 11 XL text at 360×800)
- **Thumb zone:** answers and the action slot are anchored to the bottom, and the question sits just above them. The illustration takes all the free space above (`flex: 1`). At 390×844 that's about 350×280, against 300×188 in v1.
- **No region chip** in the exam header. The header uses the single modal pattern (✕ left, centred « 12/50 » in mono, empty 44 pt trailing cell), so everything aligns to 20 pt.
- **Filled timer track** (Ink at 10 %, 6 pt, no outline).
- **New states:**
  - selected: inverted row, « Valider » becomes active;
  - time-out: answers dimmed, a status line « Temps écoulé. Sans réponse, la question compte comme une erreur. » in the button slot, then auto-advance after 1.2 s;
  - quit confirm: the safe action is primary (« Continuer l'examen »), the destructive one is a 44 pt Fault text button (« Quitter et perdre l'examen »), the free mock's loss is stated, and the timer is paused while the sheet is open;
  - XL: about 1.3× text, every answer on two lines, the illustration shrinks to about 165 pt, nothing clips.
- **Decision to verify:** a tap **selects** and « Valider » commits. If time runs out, the current selection counts. This prevents accidental taps (Nielsen: error prevention). Check it against the official exam flow; if the real exam commits on tap, remove « Valider » and keep the selected state.
- **Le clignotant** (last 3 s): the bar and the seconds blink at a turn-signal rhythm (667 ms, about 90/min) in Fault, with one light haptic per second (haptic is an app spec, it can't be shown in HTML). It respects reduced-motion.

### 5. Honest first run: **done** (01–05)
- **Region (02):** nothing preselected, tap a row to advance (no radio button and « Continuer »), no fee, no « 15 s en pratique ici ».
- **Date (03):** past days at 35 % opacity, ‹ disabled on the current month, the « Jeudi 17 décembre. Examen dans 9 jours. » feedback kept, and a « Je n'ai pas encore de date » way out.
- **Start (04):** warm-up listed **first**, nothing preselected, tap to advance. The mock row carries a « Gratuit (1 seul) » badge and a 50-box preview of the exam sheet. The note says « Ton examen blanc gratuit ne sert qu'une fois. Si tu découvres le format, échauffe-toi d'abord. » « 12 min 30 max · chronométré » replaces « environ 15 min ».
- **Intro (05):** « Revenir à une question : Impossible »; « Si tu quittes, cet examen blanc est perdu. C'est ton seul examen blanc gratuit. »; « Règles vérifiées le 8 décembre 2026. » + « Voir la source » (44 pt); disclaimer removed.
- No exam fee anywhere in the app.

### 6. Paywall: **done** (18 iOS light, 19 Android price unavailable, 20 iOS dark)
- **Gratuit / Pass comparison** with the real theme names: Priorités ✓ ✓, Signalisation ✓ ✓, Vitesse — ✓, Dépassement — ✓, Fautes graves 20 / 120, Examens blancs 1 / Illimités. The Pass column sits on the lifted surface. It replaces the generic ✓ list.
- One terms line: « Payé une fois. Pas d'abonnement. »
- Price « 12,99 € » in Newsreader 46.
- Button « Acheter le Pass · 12,99 € ».
- « Restaurer l'achat » and « Plus tard » are 44 pt text buttons (`.tlink`, min-height 44).
- **Price-unavailable state (19):** no buy button without a price. « Réessayer » is the **primary** button in the usual slot. Title « Le prix n'a pas pu se charger. » and body « Vérifie ta connexion. »
- No exam-fee line.

### 7. Home: **done** (17)
- Top: « Examen dans » + **9 jours** (Newsreader 64/28) + « jeudi 17 décembre · Bruxelles ».
- Then **Aujourd'hui**: « 10 questions de Priorités », « Environ 4 minutes · là où tu as perdu le plus de points », and the screen's **one primary button « Commencer »**, inside the content, not pinned above the tab bar.
- Then the last mock as a hairline row with a miniature exam sheet.
- Then « Thèmes · 2 gratuits »: labelled percentages (« 62 % de bonnes réponses »), chevrons on tappable rows, padlocks on Pass rows, and « Gratuit » said once in the section header.
- The **Pass row comes below the themes** as a plain hairline row with an amber left tick.
- Tabs: Accueil, **Angles morts**, Progrès, Réglages. The active tab uses a filled icon. The « Angles morts » tab icon is the mirror geometry.

### 8. Surfaces and headers: **done**
- **Two line tiers:** `--line` (Rule, 3.3:1) only on things you pick (answer rows, choice rows, secondary buttons); `--hair` (#DDD5C6 / #343A48 dark) for decorative separators. No more box-in-box: the A/B/C keys are plain bold letters.
- **Dark surface** `#252A36` for answer rows, the Pass column, the Today block and sheets (10, 20).
- **One modal header** `.hdr` (✕ left, centred title, optional trailing): exam, result, paywall, intro sheet.
- **One pushed header** `.hdr-push` (‹ + back label, optional trailing; the title is the first content element): onboarding 02–04, review 15–16, Réglages › Achat 21.

### 9. Diagrams and review: **done** (22 board; 15 → 16 flow)
- Off-road blocks filled (#E9E2D3 / #2B313E), so the road reads as space.
- Real top-down car shapes: tapered nose, windscreen and rear window in Vitre, four wheel stubs. The other car is filled (white in light mode, Vitre in dark).
- A one-time « toi » tag next to the amber car.
- Dark kerbs at 80 % Paper.
- **Review flow:**
  - 15 shows the question **again**, untimed, with all three answers and « Vérifier » disabled until you pick.
  - 16 then reveals all three answers: « Ta réponse à l'examen · fausse », « Bonne réponse · ton choix », and C left neutral.
  - It adds the mastery line « Juste. Encore une bonne réponse un autre jour, et elle quitte tes angles morts. » followed by the rule, the why, the article with its version date, and « Signaler une erreur ».
  - Both screens carry a **« Faute grave · −5 »** tag at the top.
  - The diagram is full width (cropped to the junction in 16).
  - 16 is the one screen allowed to scroll (the explanation), with the button pinned.

### 10. Icon, welcome, disclaimer: **done in drawing; size test is written, not yet run**
- **Icon (23):**
  - A left-hand driver's mirror. The housing is an asymmetric rounded trapezoid: the outer edge is taller and more curved.
  - A short, thick arm on the door side, angled down.
  - Paper glass on an Ink tile. The outer 30 % of the glass is the amber aspherical zone, with a dashed divider on the 1024 master. The glyph is about 78 % of the tile.
  - A **separate small-size master** for 29/40 px: thicker housing and arm, solid divider, zone about 32 %.
  - The board shows both masters at 60 / 40 / 29 px on light and dark home screens, plus the 1024 master scaled down for comparison.
  - **Not yet done:** viewing them at DPR 1, the squint test next to Camera/FaceTime/Zoom, iOS tinted, Android adaptive and monochrome, and PNG exports.
- **Welcome (01):** one real visual, the mirror drawn large without its tile. A car sits in the amber blind-spot zone, so the image explains the name. The zone blinks twice at indicator rhythm, then stays lit (off with reduced motion).
- **Disclaimer in exactly 2 places**, worded « Appli indépendante, sans lien avec les centres d'examen ni les Régions. »: the welcome footer (01) and the paywall footer (18/19/20). It is removed from the intro sheet.

## Signature moment: « La feuille d'examen »
On every result (12–14): a 10 × 5 grid, one box per question in exam order.
- Correct = Ink box; ordinary error = Fault outline; faute grave = solid Fault with a Newsreader « 5 »; unanswered = dashed (token ready, not shown in the demo data).
- The boxes fill in row by row: 150 ms ease-out each, about 590 ms in total, off with reduced motion.
- Every box is a button labelled for VoiceOver (« Question 12, faute grave, Priorités ») that opens that question in review (15).
- The same object appears small on Home (last mock), as an empty preview on the start screen (04), and in the « 1 seul » promise. It is meant to become the app's recognisable object, including for store screenshots.
- **Trade-off:** the boxes are 31×20 pt, below 44 pt. They are a shortcut; every error is also reachable through the 44 pt+ « Tes angles morts » rows and the « Revoir » button.

## Decisions and open points
- **Free tier:** reviewing your own mock mistakes stays free even when the theme is a Pass theme (13 shows a Vitesse error). Practising that theme stays locked. This needs confirming when the paywall logic is built.
- **Demo content:** the theme names, 640 / 120 / 20 counts and the article reference come from v1. They must match the real question bank before store screenshots.
- **Wallonia:** the frames show Brussels rules (15 s, source checked on 8 Dec). Wallonia's standard-exam timer is still unpublished (exam-format-check, 8 Dec).
- **« On répond sous 72 h »** is kept. It is a commitment the operator must be able to keep.
- **Not in this brief's top 10, so not designed** (from the critique's full list): purchase success / pending / failed / restored, empty « Angles morts » state and « Le rétro » header, offline, notification ask, Flanders note, and an Android set beyond the paywall.
