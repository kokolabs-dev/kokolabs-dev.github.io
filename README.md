# kokolabs-dev.github.io
Kokolabs product experiments: free tools and early-access pages

- `/index.html`: Kokolabs home
- `/c11/`: free Google Play deadline checker (questionnaire, runs in the browser, no network requests)
- `/c5/` (`/c5/fr/`, `/c5/ar/`): free printable Ramadan 2027 planner in English, French and Arabic (plain HTML + print stylesheet for A4 and Letter; `c5.js` only tags the notify/store links with `?src=` and shows a Print button)
- `/c19/`: CEB 2027 (60 % rule, FWB) explainer + 10-question original maths self-check for parents, in French (`quiz.js` scores in the browser and tags the mailto waitlist with `?src=`)

- `/style.css`: shared styles and brand tokens; rules in `BRAND.md` (incl. the design-review checklist)
- `.github/workflows/site-check.yml` + `.github/site-check/check.cjs`: on every `operator/**` push, desktop and mobile screenshots of every `index.html`, console errors, failed requests, internal link and anchor check; published to branch `operator/ci-results` under `ci-results/<branch with / as ->/`

Plain static HTML, no trackers. Owner rules: free tools and no-price "get notified" waitlists only.
