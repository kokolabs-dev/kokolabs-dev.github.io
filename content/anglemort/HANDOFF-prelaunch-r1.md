# Angle Mort (C16): pre-launch content r1, coordinator handoff

Written 2026-12-13 by session prop:apps:c16:content-prelaunch-r1:2026-12-13. Nothing here is rendered, posted or looked at by eye yet.

## 1. What to render

Six renderer-3 **video** storyboards (schema 3, `kind: video`, lang fr-BE, `ai_media: false`). All stock is from Pexels, the sound is the vetted Pixabay "Vocal Mmms", and there are no app screens.

| Order | Piece | Strategy | Length | Photo | Slot |
|---|---|---|---|---|---|
| 1 | `am-fr-f-001-41-sur-50` | S-c16-format | 24.9 s | windshield, autumn road (Pexels 5898609) | warm-up day 8 (D+7) |
| 2 | `am-fr-q-001-priorite-droite` | S-c16-quiz | 22.2 s | city intersection (Pexels 25037492) | D+8 |
| 3 | `am-fr-m-001-priorite-pas-toujours` | S-c16-mistakes | 21.1 s | tractor on a dirt road (Pexels 16324140) | D+9 |
| 4 | `am-fr-q-002-pietons-faute-grave` | S-c16-quiz (serious fault) | 24.9 s | crosswalk (Pexels 39977206) | D+10 |
| 5 | `am-fr-f-002-15-ou-20-secondes` | S-c16-format | 21.6 s | traffic light at night (Pexels 9367700) | D+11 |
| 6 | `am-fr-m-002-moins-1-ou-moins-5` | S-c16-mistakes | 22.0 s | red light in fog (Pexels 10711773) | D+12 |

D = the day Karim creates the accounts. Post on TikTok at 17:30 UTC (18:30 Brussels) and on Instagram (trial reel) at 18:00 UTC. That is one post a day after the 7-day warm-up, as the brief sets.

Files: `content/anglemort/<id>/storyboard.json` (render input) and `post.md` (caption, hashtags, hooks, truth check, stock sources) in this work folder.

**Two things the render session must do** (both are in the proposed commit-render task):
1. Commit each file as `content/anglemort/<id>/storyboard3.json`. `render3.py` only looks for that name, and a `storyboard.json` would go to the old renderer 1/2 and fail. The brief's DONE WHEN asked for the name `storyboard.json`, so the work folder keeps it.
2. Before posting, review the contact sheet against these checks: no readable plate, street sign or brand name; no identifiable face (high risk on the tractor photo, 85 mm); captions in the top third and never more than 8 words; end card text exact.

**Why videos and not 3-slide photo carousels:** `render3.py` (branch `operator/content-render-fr-r12-2026-12-12`, read 2026-12-13) accepts only 2-slide (`before-after`) or 10-slide (`story`) carousels. It also refuses any carousel whose last slide is not a real app screen (`the last slide must show the app`), and the brief forbids app screens until real captures exist. So each quiz is a photo-quiz video: hook question, then A, B and C on separate shots, then the answer with its article. The 3-slide carousel text is kept in each quiz storyboard under `_carousel_plan` (ignored by the renderer). Proposed task `ops:render3-prelaunch-quiz-carousel` adds the missing variant.

## 2. Ask for Karim (send once, in French, in the evening message)

> Karim, pour lancer Angle Mort sur les réseaux, il me faut deux comptes que toi seul peux créer, avec ton téléphone : TikTok et Instagram, nom d'utilisateur @anglemort.be (si pris : @anglemort.belgique). Utilise l'adresse e-mail de la marque et ton numéro pour les codes ; mot de passe et date de naissance restent chez toi. Nom affiché : « Angle Mort ». Bio : « Le théorique du permis B, une question à la fois. Bientôt sur l'App Store. » Photo : l'icône de l'appli que je t'envoie. Ensuite, 10 minutes par jour pendant 7 jours (plan ci-dessous), sans rien publier. Le 8e jour, je connecte les comptes à Zernio (budget déjà approuvé le 10 déc. : 2 × 6 $/mois, seulement à partir du premier post) et je publie 1 vidéo par jour. Les 6 premières sont prêtes. Ça prend environ 15 minutes le premier jour, puis 10 minutes par jour.

(If @anglemort.be is taken, the fallback handle must replace `@anglemort.be` in the six `_tracking.account` fields before the post files are made.)

## 3. Warm-up plan (Karim, by hand on his phone, max 10 minutes a day, no posting)

Same phone and Belgian mobile data or home Wi-Fi every day. No VPN, no follow/unfollow bursts, no links, no promotion in comments.

| Day | TikTok (about 6 min) | Instagram (about 4 min) |
|---|---|---|
| 1 | Create the account, then set the name, bio and photo. Language: French. Watch the « Pour toi » feed for 3 minutes. | Create the account (Professional account, category « Éducation »), then set the name, bio and photo. |
| 2 | Search « permis théorique belgique ». Watch 8-10 videos to the end. Like 5. Follow 3 Belgian driving schools or instructors. | Search « permis de conduire belgique ». Like 3 Reels. Follow 2 Belgian driving schools. |
| 3 | « Pour toi » only. Watch driving and theory videos to the end. Swipe past everything else quickly. Save 2. | Reels tab: same. |
| 4 | Search « code de la route belge ». Watch 8 videos. Leave 1 helpful comment in French that answers someone's question, with no mention of the app. | Like 3 Reels. Save 1. |
| 5 | « Pour toi »: watch to the end, like 5. Follow 2 more Belgian accounts (driving, Brussels or Wallonia student life). | Search « examen théorique ». Like 3. Follow 1. |
| 6 | Search « priorité de droite ». Watch 6. Like 3. 1 helpful comment. | Reels: like 3. |
| 7 | 5 minutes of « Pour toi ». Check that most videos are now about driving or Belgium. Send the coordinator one word: « prêt ». | Check the account shows no restriction notice. |

On day 8, the coordinator connects both accounts to Zernio, which may need one approval tap on Karim's phone, and queues post 1.

## 4. Decision rule and measurement

- **Per piece:** if a TikTok post is **under 300 views at 7 days**, re-post the same body with the next hook (H2, then H3; all hooks are in each `post.md` and in `_hooks`). This counts as a new render with a changed shot-1 caption and a new `ct`. If the H3 version is also under 300, retire that body and write a new piece in the same strategy. Instagram trial reels: read at 24 h against the account median.
- **Per strategy:** once all 6 have 7 days of data (about D+19), compare S-c16-quiz, S-c16-format and S-c16-mistakes on median views, average watch time, comments and profile visits. Give the next batch half of its slots to the leader and keep the other two alive with one piece each.
- **What we can't measure yet:** store visits and installs. The app is not live, so pre-launch posts are judged only on views, watch time and follows.

## 5. Open points for the coordinator

- **brand.md is not in this work folder** (not in `repo/`, not in `data/`). I applied the voice rules from the brief instead: calm older sibling, tu-form, short plain sentences, no emoji, at most 8 words on screen. The voice check against brand.md is still to do.
- **Reddit could not be read.** reddit.com and old.reddit.com refuse the session's fetcher, and 5 web searches found no matching r/belgium or r/brussels thread. Learner wording comes from expat.com (verified) and jeuxvideo.com (search excerpt only; the page returns 403). A browser read of r/belgium / r/brussels by the coordinator would make the next batch stronger.
- **The sound bed is shared** with MishMish ("Vocal Mmms", Pixabay). It is acceptable for a first batch, but Angle Mort should get its own non-AI Pixabay track. The Pixabay lofi track I checked was labelled "AI generated" and rejected.
- ChatGPT second read requested in CHATGPT_REQUEST.md: hooks, French naturalness and legal correctness. Apply its fixes before posting, not before rendering.
