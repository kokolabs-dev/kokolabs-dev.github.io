# Publish handoff: render batch 1 (4 videos)

Written 2026-12-06 by Windows session `prop:ops:render-batch1-ship:2026-12-06`. **Nothing here is posted or
scheduled.** Posting belongs to the publishing side (Mac / brand-account lanes).

**Review result (2026-12-06, `prop:ops:render-batch1-review-and-handoff`, render run 47654826108):** cs-en-002 and
cs-en-003 PASS. mm-fr-001 and mm-fr-002 FAIL: the hook caption overlaps the screenshot headline. Do not post the batch-1
MishMish files. Their storyboards are fixed for the r2 render on `operator/content-render-batch1-r2-2026-12-06` and
need their own poster review.

**Do not post until both of these are true:**
1. The render run exists for `operator/content-render-batch1-2026-12-06`. Files are at
   `media/<app>/<id>.mp4` on that branch, or at `https://kokolabs-dev.github.io/media/<app>/<id>.mp4` after integration.
2. The poster design review gives that video PASS. Its result is in the review task's RESULT.md.

Rules for every post:
- Upload the original MP4 (no watermark). Captions are burned in, so add no extra on-screen text.
- Never write "free"/"gratuit" for either app.
- Never use CleanStreak user data.
- Put the tracking link in the bio or link sticker. TikTok captions are not clickable.
- Replace `{PROVIDER_TOKEN}` with the App Store Connect provider token (App Analytics → Campaigns).
- If you cross-post to Reels or Shorts, change the suffix `-ig` / `-tt` to that channel (`-yt` etc.) so each post has its own token.
- If a post has under 300 views after 48 h, replace it with a new hook (PROTOCOL, Marketing).

| Video | App / lang | Account | Hook | ct / src token |
|---|---|---|---|---|
| mm-fr-001 | MishMish / fr | Instagram @mishmish.app.team | Cat companion | `mm-fr-001-ig` |
| mm-fr-002 | MishMish / fr | Instagram @mishmish.app.team | Prayer tracking ("combien de prières…") | `mm-fr-002-ig` |
| cs-en-002 | CleanStreak / en | TikTok @cleanstreak8 | Alcohol-free January | `cs-en-002-tt` |
| cs-en-003 | CleanStreak / en | TikTok @cleanstreak8 | "Counting days isn't the hard part" | `cs-en-003-tt` |

Open point for the publishing side: does @mishmish.app.team use French as its primary language? If not, hold
the two fr videos for a French account and tell Windows, so the next MishMish batch is written in that account's language.

---

## mm-fr-001 → Instagram Reels @mishmish.app.team

- **File:** `media/mishmish/mm-fr-001.mp4`
- **Caption:**
  > Une application de suivi des prières, douce et apaisante 🐱
  > Horaires de prière de ton lieu, écran de concentration calme, adhkar… avec un petit chat à tes côtés.
  > Sur l'App Store et Google Play.
- **Hashtags:** #priere #salat #muslim #adhkar #islam #rappelislam #musulman
- **Tracking:** ct/src `mm-fr-001-ig` → `https://apps.apple.com/fr/app/apple-store/id6788795610?pt={PROVIDER_TOKEN}&ct=mm-fr-001-ig&mt=8`

## mm-fr-002 → Instagram Reels @mishmish.app.team

- **File:** `media/mishmish/mm-fr-002.mp4`
- **Caption:**
  > Combien de prières as-tu faites cette semaine ?
  > Suis tes cinq prières quotidiennes, note-les et retrouve ton historique. Avec un peu de compagnie 🐱
  > Sur l'App Store et Google Play.
- **Hashtags:** #priere #salat #5prieres #muslim #islam #adhan #musulman
- **Tracking:** ct/src `mm-fr-002-ig` → `https://apps.apple.com/fr/app/apple-store/id6788795610?pt={PROVIDER_TOKEN}&ct=mm-fr-002-ig&mt=8`

## cs-en-002 → TikTok @cleanstreak8

- **File:** `media/cleanstreak/cs-en-002.mp4`
- **Caption:**
  > Doing an alcohol-free January? Set it up before Jan 1: follow your streak, celebrate milestones, and keep your reasons for change close. CleanStreak is a subscription app on the App Store. Link in bio.
- **Hashtags:** #dryjanuary #alcoholfree #sobercurious #sobriety #habits
- **Tracking:** ct/src `cs-en-002-tt` → `https://apps.apple.com/us/app/apple-store/id6759622418?pt={PROVIDER_TOKEN}&ct=cs-en-002-tt&mt=8`
- **Timing:** this is a seasonal hook. Post it in December, before 1 January.

## cs-en-003 → TikTok @cleanstreak8

- **File:** `media/cleanstreak/cs-en-003.mp4`
- **Caption:**
  > Counting days isn't the hard part. Check in with your mood, work through practical daily exercises, and talk urges through with an AI coach. CleanStreak is a subscription app on the App Store. Link in bio.
- **Hashtags:** #quitvaping #sobriety #recovery #habits #urges
- **Tracking:** ct/src `cs-en-003-tt` → `https://apps.apple.com/us/app/apple-store/id6759622418?pt={PROVIDER_TOKEN}&ct=cs-en-003-tt&mt=8`
