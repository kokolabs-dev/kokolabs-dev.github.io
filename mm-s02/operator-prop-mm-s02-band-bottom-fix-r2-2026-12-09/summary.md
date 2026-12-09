# mm-s02-render: `operator/prop-mm-s02-band-bottom-fix-r2-2026-12-09`

- Branch: `operator/prop-mm-s02-band-bottom-fix-r2-2026-12-09`
- Commit: `7b2b938ac1a3ee5ffe1561d3c20d9a3a521005e3`
- Run: https://github.com/kokolabs-dev/kokolabs-dev.github.io/actions/runs/48196992166/attempts/1
- Time (UTC): 2026-12-09T00:33:50Z
- Job status at summary time: failure
- render.py exit code: 1 (0 ok, 1 check failed, 2 bad inputs)

## MM-S02 frames

sources.json origin: `live-listing`; nominal band 0.09-0.26 H, adaptive bottom capped at 0.32 H, BG_TOL 18.

| Frame | Size | Band y1 | Checks | Source (native) |
|---|---|---|---|---|
| MM-S02-en-iphone-prayer.png | 1320x2868 | 746 (0.260 H) | PASS | https://is1-ssl.mzstatic.com/image/thumb/PurpleSource221/v4/1c/1e/ba/1c1ebad2-7259-0110-c43a-b988430a0934/MM-baseline-en-iphone-01-prayer-times.png/9999x9999bb.png |
| MM-S02-en-iphone-focus.png | 1320x2868 | 746 (0.260 H) | PASS | https://is1-ssl.mzstatic.com/image/thumb/PurpleSource221/v4/b5/d9/8c/b5d98c97-ce00-2f33-fbb6-3985c87cb63c/MM-baseline-en-iphone-02-focus.png/9999x9999bb.png |
| MM-S02-en-iphone-room.png | 1320x2868 | 772 (0.269 H) | PASS | https://is1-ssl.mzstatic.com/image/thumb/PurpleSource221/v4/94/ef/53/94ef53e2-9591-bab4-cd84-3da4708139ea/MM-baseline-en-iphone-03-companion-room.png/9999x9999bb.png |
| MM-S02-fr-iphone-prayer.png | 1320x2868 | 746 (0.260 H) | PASS | https://is1-ssl.mzstatic.com/image/thumb/PurpleSource221/v4/2d/e0/bb/2de0bb75-2504-65da-59a8-37a80f8f72fc/MM-baseline-fr-iphone-01-prayer-times.png/9999x9999bb.png |
| MM-S02-fr-iphone-focus.png | 1320x2868 | 746 (0.260 H) | PASS | https://is1-ssl.mzstatic.com/image/thumb/PurpleSource211/v4/50/03/0e/50030e0e-b684-e17d-5de7-4800565d99de/MM-baseline-fr-iphone-02-focus.png/9999x9999bb.png |
| MM-S02-fr-iphone-room.png | 1320x2868 | 746 (0.260 H) | PASS | https://is1-ssl.mzstatic.com/image/thumb/PurpleSource211/v4/5d/8b/f4/5d8bf444-295d-03be-b09b-9e408a0e3757/MM-baseline-fr-iphone-03-companion-room.png/9999x9999bb.png |
| MM-S02-ar-iphone-prayer.png | 1320x2868 | 746 (0.260 H, not found) | FAIL: guard_rows_plain_background | https://is1-ssl.mzstatic.com/image/thumb/PurpleSource221/v4/36/87/82/3687829c-573e-473e-b407-1eaafa1f1d59/MM-baseline-ar-iphone-01-prayer-times.png/9999x9999bb.png |
| MM-S02-ar-iphone-focus.png | 1320x2868 | 746 (0.260 H) | PASS | https://is1-ssl.mzstatic.com/image/thumb/PurpleSource221/v4/79/fe/70/79fe70a7-4f31-0641-1065-d433c7286db4/MM-baseline-ar-iphone-02-focus.png/9999x9999bb.png |
| MM-S02-ar-iphone-room.png | 1320x2868 | 795 (0.277 H) | PASS | https://is1-ssl.mzstatic.com/image/thumb/PurpleSource211/v4/7d/99/bf/7d99bfa8-bcd9-f3e7-3704-9fe10598ffb7/MM-baseline-ar-iphone-03-companion-room.png/9999x9999bb.png |
| MM-S02-id-iphone-prayer.png | 1206x2622 | 714 (0.272 H) | PASS | https://is1-ssl.mzstatic.com/image/thumb/PurpleSource221/v4/b9/af/6f/b9af6f5c-dfe0-0843-0120-36cc23eeb2a2/mishmish-id-iphone-01-today-id.png/9999x9999bb.png |
| MM-S02-id-iphone-focus.png | 1206x2622 | 682 (0.260 H) | PASS | https://is1-ssl.mzstatic.com/image/thumb/PurpleSource211/v4/6e/ab/5c/6eab5c15-3d25-dbc2-0e0e-fe5a47336939/mishmish-id-iphone-02-focus-id.png/9999x9999bb.png |
| MM-S02-id-iphone-room.png | 1206x2622 | 682 (0.260 H) | PASS | https://is1-ssl.mzstatic.com/image/thumb/PurpleSource211/v4/b9/89/e4/b989e4c7-6057-3ce6-8498-1a44ff536258/mishmish-id-iphone-03-room-id.png/9999x9999bb.png |

A PASS here is mechanical only. 'No old headline pixel remains' and caption quality still need a visual review of the contact sheets (PRINCIPLES 10).
