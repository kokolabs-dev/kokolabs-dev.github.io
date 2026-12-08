# kokolabs-dev.github.io
Kokolabs product experiments: free tools and early-access pages

- `/index.html`: Kokolabs home
- `/c11/`: free Google Play deadline checker (questionnaire, runs in the browser, no network requests)
- `/c20/`: free, unofficial Dutch practice test (12 questions) for the Flemish civic integration "maatschappelijke oriëntatie" (MO) test; each question cites its official source, answer key included; runs in the browser, no network requests; sources read 2026-12-08
- `/c21/`: free Google Play production access kit (12-tester/14-day closed-test eligibility check, 14-day tracker, production access answer builder; runs in the browser, nothing leaves it)
- `/c23/`: free US app store age-law checker (Texas, Utah, Louisiana, California, Alabama; Apple and Google tools; runs in the browser, no network requests; sources checked 2026-12-08; cross-links /c11/ and /c21/)
- `/c5/` (`/c5/fr/`, `/c5/ar/`): free printable Ramadan 2027 planner in English, French and Arabic (plain HTML + print stylesheet for A4 and Letter; `c5.js` only tags the notify/store links with `?src=` and shows a Print button)

- `/style.css`: shared styles and brand tokens; rules in `BRAND.md` (incl. the design-review checklist)
- `.github/workflows/site-check.yml` + `.github/site-check/check.cjs`: on every `operator/**` push, desktop and mobile screenshots of every `index.html`, console errors, failed requests, internal link and anchor check; published to branch `operator/ci-results` under `ci-results/<branch with / as ->/`
- `.github/workflows/render-shorts.yml` + `.github/render-shorts/render.py`: on every `operator/content-**` push (or manual run), renders each `content/<app>/<id>/storyboard.json` into `media/<app>/<id>.mp4` (1080x1920, 30 fps, < 8 MB) + `.jpg` poster, committed back to the branch; summary and posters under `ci-results/render-shorts/<branch>/`. Format: `content/README.md`

Plain static HTML, no trackers. Owner rules: free tools and no-price "get notified" waitlists only.
