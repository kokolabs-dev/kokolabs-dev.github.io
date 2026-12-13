# am-fr-q-001-priorite-droite: HELD (2026-12-13, session prop:apps:c16:fix-render-prelaunch-r1c)

**Do not post the current render.** The photo in `storyboard3.json` (Pexels 25037492) shows a red no-entry sign, double yellow kerb lines and centre markings (UK/Ireland), which contradicts « Pas de panneau » and « Sans panneau ni marquage ». Review r1b flagged this.

`storyboard3.json` is deliberately left unchanged in r1c. Editing it would trigger a re-render with the same wrong photo.

## Why it is held

The brief asked for a replacement Pexels/Pixabay photo, checked by eye, showing a right-hand-traffic residential crossroads with no signs, no road markings and no readable plates. I looked at 17 candidates by eye on 2026-12-13 and none qualified:

| Candidate | Rejected because |
|---|---|
| Pexels 14072248 (corner with tenement house) | red bike-lane paint, white markings, traffic lights |
| Pexels 18595325 (Bruges cobbled alley) | no crossroads, round sign at the far end |
| Pexels 31284840 (European village) | white lines painted on the paving, hanging shop sign |
| Pexels 6533822 (Riga corner) | traffic lights, signs, zebra markings, shop logo |
| Pexels 18596360 (empty street, apartments) | centre lines, yellow markings, bollard |
| Pexels 36368259 (Coesfeld) | pedestrian street, no crossroads |
| Pexels 12042375 (Szczecin) | bend, not a crossroads; sign pole |
| Pexels 12821568 (white van) | Istanbul, readable plate, no crossroads |
| Pexels 16550185 (house at a crossroads) | Mexico-style alley, not a road junction |
| Pixabay 2597520 (Doel, Belgium, crossroads) | identifiable cyclist's face, warning sign, graffiti |
| Pixabay 2649287 (Hengelo crossing) | no-entry and one-way signs, give-way markings |
| Pexels 29690214 (Dutch street) | readable plates, people |
| Pexels 35921986 (Amersfoort) | no crossroads, sign, markings |
| Pexels 34132978 (Dutch street) | painted lines, signs, plate |
| Pexels 38555528 (Amsterdam) | painted markings, plate |
| Pixabay 1241467 / 1937019 | UK / Cyprus (left-hand traffic) |
| Pixabay 458264 | USA, stop signs |

## Caption fixes ready to apply with the new photo

Line counts are at 92 px over the 880 px safe width, estimated from Noto Sans Bold advance widths and calibrated on the r1b render records. Not run.

| Shot | Old | New (storyboard text, `\n` = forced break) | Lines |
|---|---|---|---|
| 1 (hook) | Pas de panneau. Camionnette à ta droite. | `Sans panneau. À droite :\nune camionnette.` | 2 |
| 6, caption 2 | Sans panneau ni marquage : priorité de droite. | `Rien ?\nPriorité de droite.` | 2 |

The brief's suggested hook « Pas de panneau. Camionnette à droite. » would wrap to 3 lines: « Camionnette à droite. » is about 11.1 em wide against the 9.4 em limit. If the new photo shows no van, rewrite the hook to match what is actually in the picture.

## To unblock

A session with by-eye image access searches again, for example Pexels/Pixabay "rechts vor links", "Wohngebiet Kreuzung", "woonerf kruispunt", "village crossroads France", or snow-covered residential crossroads where no markings are visible. It then swaps the `crossroads` asset (page URL, licence URL, declarations only after looking), applies the captions above, deletes this file and commits on an `operator/content-*` branch.
