# am-fr-f-001-41-sur-50

**Strategy tag:** S-c16-format. **Format:** text over one road photo (F4), 7 shots. **AI media:** false.
**Accounts:** TikTok @anglemort.be and Instagram Reel (trial reel) @anglemort.be.
**Slot suggestion:** the **first** post after the warm-up (warm-up day 8 = D+7), 17:30 UTC on TikTok, 18:00 UTC on Instagram. It goes first because it is the reference post the others point back to.

## Caption (copy as is)

Le théorique du permis B, en chiffres.

50 questions. Il faut 41/50 pour réussir, à Bruxelles, en Wallonie et en Flandre.
Une erreur : −1. Une erreur sur une infraction grave : −5.
Une infraction grave, c'est une infraction du 3e ou du 4e degré. Par exemple passer au rouge (art. 61.1, 1°) ou entrer dans un sens interdit (art. 68, signal C1). Les questions sur la vitesse maximale comptent aussi.
Deux fautes graves : tu as 40/50 au mieux. C'est raté.

Sources : be.brussels, communiqué du ministre wallon de la Mobilité (07.12.2026), vlaanderen.be.

Angle Mort arrive bientôt sur l'App Store. 12,99 €, une seule fois. Pas d'abonnement.

#permistheorique #examentheorique #permisB #belgique #bruxelles #wallonie

## On-screen text

| Shot | Text |
|---|---|
| 1 (hook) | 50 questions. Le minimum ? |
| 2 | 41 sur 50 pour réussir. |
| 3 | Une erreur : −1 point. |
| 4 | Une faute grave : −5 points. |
| 5 | 2 fautes graves : 40/50 max. / Donc c'est raté. |
| 6 | Grave = infraction du 3e ou 4e degré. / Ex. : feu rouge, sens interdit. / Et les questions de vitesse maximale. |
| 7 | Sources dans la légende. |
| End card | Angle Mort · Bientôt sur l'App Store. 12,99 €, une seule fois. Pas d'abonnement. |

## Hook variants

1. **H1 (in the storyboard):** « 50 questions. Le minimum ? » (r1c, 13 Dec: the earlier « 50 questions. Il t'en faut combien ? » wrapped to 3 lines on screen)
2. **H2:** « Deux erreurs, et c'est raté. Lesquelles ? »
3. **H3:** « Une faute grave, et plus que 4 erreurs. » (50 − 5 = 45, and 4 more ordinary errors leave 41.)

## Truth check

| Claim | Source (read 2026-12-13 unless noted) |
|---|---|
| 50 questions, 41/50 | be.brussels: « 50 questions choix multiples sur ordinateur », « Vous devez au minimum obtenir le score de 41/50 ». Walloon release 07.12.2026: « L'examen compte toujours 50 questions », « le seuil de réussite reste fixé à 41 points sur 50 ». Flanders: vlaanderen.be « minstens 41/50 » (quoted in `repo/packages/exam_engine/lib/src/exam_config.dart:11-14`). |
| −1 per error | be.brussels: « 1 point est retiré en cas d'erreur. » |
| −5 per serious error, serious = 3rd/4th degree | be.brussels: « En cas d'erreur relative à une infraction grave, 5 points sont retirés. » and « Une infraction grave est une infraction au code de la route du 3e ou 4e degré. » |
| Speed questions count too | be.brussels: « Se tromper à 2 questions sur des infractions graves ou sur le dépassement de la vitesse maximale autorisée est donc synonyme d'échec. » |
| 2 serious faults = fail | Brussels: same sentence. Wallonia: release « Deux erreurs à des questions portant sur des infractions graves … entraînent toujours un échec ». Flanders has no explicit rule (`exam_config.dart:119-121`), but 50 − 10 = 40 < 41, so « 40 au mieux, c'est raté » is true in all three Regions. |
| Red light = 3rd degree | Code de la route art. 61.1, 1°; AR 30/09/2005 art. 3, 36° « Transgresser le feu rouge » (bank `c16-fr-027`). be.brussels lists « transgresser un feu rouge » as an example. |
| No-entry sign = 3rd degree | art. 68 (signal C1); AR 2005 art. 3, 39° (bank `c16-fr-029`). be.brussels lists « s'engager dans un sens interdit ». |

URLs:
- be.brussels: https://be.brussels/fr/transport-mobilite/permis-de-conduire-et-immatriculation/obtenir-son-permis/formation-la-conduite-et-examens-pour-le-permis-de-conduire-b
- Walloon release: https://desquesnes.wallonie.be/home/communiques-de-presse/presses/permis-b-en-wallonie-plus-de-temps-pour-repondre-et-un-corrige-a-la-fin-de-l-examen-theorique.html
- vlaanderen.be: https://www.vlaanderen.be/theorie-examen-voor-rijbewijs-b
- Code de la route: https://www.codedelaroute.be/fr/reglementation/1975120109~hra8v386pu
- AR 2005 (degrees): https://www.codedelaroute.be/fr/reglementation/2005093033~5yjza0ajqn

Not said: no « 80 questions » or any other rumour, no pass rate, no word on whether a question shows its value during the exam (not confirmed).

## Stock sources

| Asset | Page | Licence | Author | Check |
|---|---|---|---|---|
| Photo: empty rural road seen through the windshield, autumn | https://www.pexels.com/photo/from-car-view-of-empty-rural-road-in-autumn-forest-5898609/ | https://www.pexels.com/license/ | Lisa Fotios (@fotios-photos) | Page read 2026-12-13: no AI label. **Check by eye:** no car logo or dashboard text in frame. |
| Sound: "Vocal Mmms" | https://pixabay.com/music/vocal-vocal-mmms-213611/ | https://pixabay.com/service/license-summary/ | andrewfai | As in the other pieces. |