# lang-check: automatic language check (LanguageTool)

Owner decision (8 Dec 2026): LanguageTool is the automatic language check for every caption and
string. Every hit is either fixed or justified. This check doesn't replace the second reader
(see the quality bar). A human still reads each language cold.

## What runs, and when

Workflow `.github/workflows/lang-check.yml` runs on every push to `operator/**` (except
`operator/ci-results` and `operator/pages`). You can also start it by hand with workflow_dispatch.
Script: `.github/lang-check/lang_check.py` (Python standard library only, no secrets).

It checks these user-facing strings:

| File | Strings sent |
|---|---|
| `content/**/storyboard*.json` (schema 1 and 3) | `shots[].text`, `captions[].text`, `slides[].text` / `sub`, `end_card.store_line`, `post_caption` |
| `content/**/still-set*.json` | `footer`, plus `text` of every `frame-*.json` in the same folder |
| `content/c16/**/strings-*.json` | every string value (keys starting with `_` and top-level `lang`/`locale`/`schema`/`id`/`app`/`version`/`notes` skipped; URLs skipped) |

These are never sent: `notes`, `_tracking` and any `_` key, `assets`, `sound`, `claims`, image URLs, and
`end_card.app_name` (the brand name). Caption line breaks are sent as spaces, because they're layout,
not sentence breaks.

The language comes from the file's `lang` (or `locale` / `language`) field. Without one, it comes
from a language token in the file name or folder (`strings-nl.json`, `mm-fr-010/`). Frames use the
language of their still-set.

| Token | LanguageTool code |
|---|---|
| `fr` | `fr-BE` (Belgian French, owner rule) |
| `nl` | `nl-BE` (Belgian Dutch) |
| `ar` (also `ar-SA`) | `ar` |
| `en` | `en-US` |

A full code that LanguageTool supports (for example `fr-FR`) is used as written. A file with no
detectable language is listed as **skipped** in the report, with a warning annotation. Add a
`lang` field to fix it.

## When the build turns red

| Severity | Which matches | Build |
|---|---|---|
| **blocking** | rule category `TYPOS` or `GRAMMAR`, or issueType `misspelling` or `grammar` | **red** |
| **justified** | a blocking match covered by an entry in `content/lang-check-allow.json` | green (still listed) |
| **style** | everything else: style, punctuation, typography, casing, redundancy | green (still listed) |

The build is also red if the check couldn't complete: the API failed after 5 attempts, a JSON file
is unreadable, or the allowlist is invalid. Then the content was **not** checked. Re-run the job.
A red build here blocks integration like any other red build.

## Fixing or justifying a hit

1. Open the report: the job summary, or `ci-results/lang-check/<branch with / replaced by ->/report.md`
   on branch `operator/ci-results` (also `report.json`). The report lists every match with the
   file, the JSON path, the rule id, the message, the flagged text, the suggestions and the full string.
   GitHub also shows each blocking hit as an annotation on the file.
2. If it's a real mistake, fix the string.
3. If it's correct on purpose (brand name, prayer name, dialect word that LanguageTool doesn't
   know), add an entry to `content/lang-check-allow.json` with a `reason`:

   ```json
   {"match": "adhkar", "lang": "fr", "reason": "Remembrance formulas; the term used in the app."}
   ```

   Fields: `match` (exact flagged text), `rule` (rule id), `lang` (prefix, for example `fr`), and
   `file` (glob on the repo path). At least `match` or `rule` is required, and `reason` is always
   required. Prefer `match` + `lang` over a bare `rule`, so one entry doesn't hide every
   misspelling. The report lists entries that no run used, so remove them.

## LanguageTool free tier

Public API: `POST https://api.languagetool.org/v2/check`. Limits (https://dev.languagetool.org/public-http-api,
read 8 Dec 2026): 20 requests per minute per IP, 75 KB per minute, 20 KB per request, and
suggestions only for the first 30 misspellings of a request. The script sends one request per
file (it splits a file only above 15 KB of text). It waits at least 3.5 s between requests, keeps
under 60 KB of text per rolling minute, and backs off on HTTP 429 and 5xx. The service has no
availability guarantee. If it's down, the check goes red with "check error", and a re-run fixes it.
Text sent to the API is public marketing copy only. Never put private CleanStreak entries or user
data in these files.

## Self-test

Before checking `content/`, each run checks `.github/lang-check/fixtures/content/` against the
live API. It holds one French mistake (`toujour` in `fr-fixture/storyboard.json`, language from the
`lang` field) and one Dutch mistake (`korrekt` in `c16/strings-nl.json`, language from the file
name). The run fails if either isn't reported as blocking (`fixtures/expected.json`). The
fixtures live outside `content/`, so they never make the real check red and are never rendered.
`.github/lang-check/test_lang_check.py` holds offline unit tests (extraction, language detection,
UTF-16 offsets, severity, allowlist, rate limiter).

Local dry run (lists what would be sent, no API call):
`python3 -I .github/lang-check/lang_check.py --out /tmp/lc --dry-run`
