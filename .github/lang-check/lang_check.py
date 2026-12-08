#!/usr/bin/env python3
"""lang-check: send every user-facing string in content/ to the LanguageTool public API.

Scanned files (paths relative to the content folder, default ``content/``):
  - **/storyboard*.json   caption texts (shots[].text, captions[].text, slides[].text/sub),
                          end card store_line, post_caption
  - **/still-set*.json    footer, plus the text of every sibling frame-*.json of that set
  - c16/**/strings-*.json every string value (keys starting with "_" and meta keys skipped)

Language: the file's "lang" / "locale" / "language" field, else a language token in the file
name or its folders (strings-nl.json, mm-fr-010/...). fr -> fr-BE, nl -> nl-BE, ar -> ar,
en -> en-US (owner rule 8 Dec 2026: Belgian variants). Frames inherit their still-set's language.

Free-tier limits (https://dev.languagetool.org/public-http-api, read 8 Dec 2026): POST only,
20 requests/min/IP, 75 KB/min/IP, 20 KB/request. One request per file (split only if a file
exceeds MAX_REQUEST_BYTES), at least MIN_INTERVAL seconds between calls, a sliding 60 s byte
budget, and backoff on HTTP 429/5xx.

Severity:
  blocking  rule category TYPOS or GRAMMAR, or issueType misspelling / grammar  -> build red
  justified a blocking match covered by an entry (with a reason) in content/lang-check-allow.json
  style     everything else (style, punctuation, typography, casing, ...)  -> listed, never red

Exit codes: 0 pass, 1 unjustified blocking matches, 2 check error (API unreachable, bad JSON,
invalid allowlist). With --expect, 0 means every expected mistake was reported as blocking.

Standard library only; run with ``python3 -I``. No secrets.
"""
import argparse
import datetime as _dt
import fnmatch
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API_URL = "https://api.languagetool.org/v2/check"
USER_AGENT = "lang-check-ci/1 (GitHub Actions; public API free tier)"

LANG_MAP = {"fr": "fr-BE", "nl": "nl-BE", "ar": "ar", "en": "en-US"}
# Regional codes LanguageTool accepts as-is (https://api.languagetool.org/v2/languages, 8 Dec 2026).
KNOWN_REGIONAL = {"fr-BE", "fr-FR", "fr-CA", "fr-CH", "nl-BE", "nl-NL", "en-US", "en-GB"}

BLOCKING_CATEGORIES = {"TYPOS", "GRAMMAR"}
BLOCKING_ISSUE_TYPES = {"misspelling", "grammar"}

# Storyboard / still-set keys whose string value is shown to users.
TEXT_KEYS = {"text", "sub", "post_caption", "caption", "store_line", "footer"}
# Subtrees that never hold user-facing text (sources, licences, internal notes, tracking).
SKIP_KEYS = {"notes", "assets", "sound", "music", "brand", "claims", "hook_source", "image",
             "crop", "sizes", "schema", "id", "app", "lang", "kind", "variant", "format"}
# Keys in strings-*.json that are metadata, not UI strings.
STRINGS_META_KEYS = {"lang", "locale", "language", "schema", "id", "app", "version", "notes"}

SEP = "\n\n"                 # paragraph break between strings in one request
MAX_REQUEST_BYTES = 15000    # UTF-8 bytes of text per request (API limit 20 KB)
MIN_INTERVAL = 3.5           # seconds between requests (<= ~17/min, limit 20/min)
BYTES_PER_MINUTE = 60000     # text bytes per rolling minute (limit 75 KB)
MAX_ATTEMPTS = 5

URL_RE = re.compile(r"^(https?://|www\.)\S+$", re.I)


class CheckError(Exception):
    pass


# ---------------------------------------------------------------- language

def normalize_lang(value):
    """'fr' -> 'fr-BE', 'nl_BE' -> 'nl-BE', 'ar-SA' -> 'ar', 'fr-FR' -> 'fr-FR'; else None."""
    if not isinstance(value, str):
        return None
    v = value.strip().replace("_", "-")
    m = re.fullmatch(r"([A-Za-z]{2,3})(?:-([A-Za-z]{2}))?", v)
    if not m:
        return None
    base = m.group(1).lower()
    if m.group(2):
        code = f"{base}-{m.group(2).upper()}"
        if code in KNOWN_REGIONAL:
            return code
    return LANG_MAP.get(base)


def lang_from_path(rel_path):
    """First language token in the file stem, then in its folders (nearest first)."""
    parts = Path(rel_path).parts
    names = [Path(parts[-1]).stem] + list(reversed(parts[:-1]))
    for name in names:
        for tok in re.split(r"[^A-Za-z]+", name):
            if tok.lower() in LANG_MAP:
                return LANG_MAP[tok.lower()]
    return None


def lang_from_doc(doc):
    if isinstance(doc, dict):
        for key in ("lang", "locale", "language"):
            code = normalize_lang(doc.get(key))
            if code:
                return code
    return None


# ---------------------------------------------------------------- extraction

def _usable(text):
    return isinstance(text, str) and text.strip() and any(ch.isalpha() for ch in text) \
        and not URL_RE.match(text.strip())


def extract_story_texts(node, path="", out=None):
    """Values of TEXT_KEYS anywhere in the tree, skipping internal subtrees."""
    if out is None:
        out = []
    if isinstance(node, dict):
        for k, v in node.items():
            if not isinstance(k, str) or k.startswith("_") or k in SKIP_KEYS:
                continue
            p = f"{path}.{k}" if path else k
            if k in TEXT_KEYS and isinstance(v, str):
                if _usable(v):
                    out.append({"where": p, "text": v})
            elif isinstance(v, (dict, list)):
                extract_story_texts(v, p, out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            extract_story_texts(v, f"{path}[{i}]", out)
    return out


def extract_all_strings(node, path="", out=None):
    """Every string value of a strings-*.json file (UI string table)."""
    if out is None:
        out = []
    if isinstance(node, dict):
        for k, v in node.items():
            if not isinstance(k, str) or k.startswith("_") or (not path and k in STRINGS_META_KEYS):
                continue
            extract_all_strings(v, f"{path}.{k}" if path else k, out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            extract_all_strings(v, f"{path}[{i}]", out)
    elif isinstance(node, str) and _usable(node):
        out.append({"where": path, "text": node})
    return out


def _load_json(path):
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def discover(repo_root, content_dir):
    """Return file entries: {file, kind, language, items, error}."""
    root = Path(repo_root) / content_dir
    entries = []
    if not root.is_dir():
        return entries
    for p in sorted(root.rglob("*.json"), key=lambda x: x.as_posix()):
        rel = p.relative_to(root).as_posix()
        name = p.name
        parts = rel.split("/")
        if fnmatch.fnmatch(name, "storyboard*.json"):
            kind = "storyboard"
        elif fnmatch.fnmatch(name, "still-set*.json"):
            kind = "still-set"
        elif fnmatch.fnmatch(name, "strings-*.json") and len(parts) >= 2 and parts[0] == "c16":
            kind = "strings"
        else:
            continue
        repo_rel = (Path(content_dir) / rel).as_posix()
        entry = {"file": repo_rel, "kind": kind, "language": None, "items": [], "error": None,
                 "language_source": None}
        try:
            doc = _load_json(p)
        except (OSError, ValueError) as e:
            entry["error"] = f"cannot read JSON: {e}"
            entries.append(entry)
            continue
        lang = lang_from_doc(doc)
        entry["language_source"] = "field" if lang else None
        if not lang:
            lang = lang_from_path(rel)
            entry["language_source"] = "path" if lang else None
        entry["language"] = lang
        if kind == "strings":
            entry["items"] = extract_all_strings(doc)
        else:
            entry["items"] = extract_story_texts(doc)
        if kind == "still-set":
            for fp in sorted(p.parent.glob("frame-*.json"), key=lambda x: x.name):
                try:
                    fdoc = _load_json(fp)
                except (OSError, ValueError) as e:
                    entry["error"] = f"cannot read {fp.name}: {e}"
                    continue
                for it in extract_story_texts(fdoc):
                    it["where"] = f"{fp.name}:{it['where']}"
                    entry["items"].append(it)
        entries.append(entry)
    return entries


# ---------------------------------------------------------------- offsets / chunks

def u16len(s):
    return len(s.encode("utf-16-le")) // 2


def u16_to_index(s, off16):
    """LanguageTool offsets count UTF-16 code units; convert to a Python str index."""
    if off16 <= 0:
        return 0
    n = 0
    for i, ch in enumerate(s):
        if n >= off16:
            return i
        n += 2 if ord(ch) > 0xFFFF else 1
    return len(s)


def flatten(text):
    """Caption line breaks are layout, not sentence breaks. Same length, so offsets map 1:1."""
    return text.replace("\r", " ").replace("\n", " ").replace("\u2028", " ")


def build_chunks(items, max_bytes=MAX_REQUEST_BYTES):
    chunks, cur, size = [], [], 0
    for it in items:
        t = flatten(it["text"])
        b = len(t.encode("utf-8")) + len(SEP)
        if cur and size + b > max_bytes:
            chunks.append(cur)
            cur, size = [], 0
        cur.append((it, t))
        size += b
    if cur:
        chunks.append(cur)
    return chunks


def join_chunk(chunk):
    parts, spans, pos = [], [], 0
    for it, t in chunk:
        if parts:
            parts.append(SEP)
            pos += u16len(SEP)
        spans.append((pos, it, t))
        parts.append(t)
        pos += u16len(t)
    return "".join(parts), spans


def locate(spans, off16):
    found = spans[0]
    for span in spans:
        if span[0] <= off16:
            found = span
        else:
            break
    return found


# ---------------------------------------------------------------- API

class Limiter:
    def __init__(self, min_interval=MIN_INTERVAL, bytes_per_minute=BYTES_PER_MINUTE,
                 sleep=time.sleep, clock=time.monotonic):
        self.min_interval = min_interval
        self.bpm = bytes_per_minute
        self.sleep = sleep
        self.clock = clock
        self.last = None
        self.window = []

    def wait(self, nbytes):
        now = self.clock()
        if self.last is not None:
            delay = self.min_interval - (now - self.last)
            if delay > 0:
                self.sleep(delay)
                now = self.clock()
        while True:
            self.window = [(t, b) for t, b in self.window if now - t < 60]
            used = sum(b for _, b in self.window)
            if not self.window or used + nbytes <= self.bpm:
                break
            self.sleep(max(0.1, 60 - (now - self.window[0][0]) + 0.1))
            now = self.clock()
        self.window.append((now, nbytes))
        self.last = now


def make_api(api_url=API_URL, limiter=None, sleep=time.sleep):
    limiter = limiter or Limiter()

    def call(text, language):
        data = urllib.parse.urlencode({"text": text, "language": language}).encode("utf-8")
        nbytes = len(text.encode("utf-8"))
        last_err = "no attempt"
        for attempt in range(MAX_ATTEMPTS):
            limiter.wait(nbytes)
            req = urllib.request.Request(api_url, data=data, method="POST", headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
            })
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    body = resp.read().decode("utf-8")
                try:
                    return json.loads(body)
                except ValueError as e:
                    raise CheckError(f"API returned non-JSON ({e}): {body[:200]!r}")
            except urllib.error.HTTPError as e:
                detail = e.read()[:300].decode("utf-8", "replace")
                last_err = f"HTTP {e.code}: {detail}"
                if e.code not in (429, 500, 502, 503, 504):
                    raise CheckError(last_err)
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last_err = f"network: {e}"
            sleep(min(120, 10 * (2 ** attempt)))
        raise CheckError(f"gave up after {MAX_ATTEMPTS} attempts ({last_err})")

    return call


# ---------------------------------------------------------------- allowlist

def load_allow(path):
    """Returns (entries, error). A missing file is an empty allowlist."""
    if not path:
        return [], None
    p = Path(path)
    if not p.exists():
        return [], None
    try:
        doc = _load_json(p)
    except (OSError, ValueError) as e:
        return [], f"{path}: cannot read JSON: {e}"
    entries = doc.get("entries", []) if isinstance(doc, dict) else None
    if not isinstance(entries, list):
        return [], f"{path}: expected an object with an 'entries' list"
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            return [], f"{path}: entries[{i}] is not an object"
        if not (e.get("match") or e.get("rule")):
            return [], f"{path}: entries[{i}] needs 'match' or 'rule'"
        if not str(e.get("reason", "")).strip():
            return [], f"{path}: entries[{i}] has no 'reason' (every exception must be justified)"
    return entries, None


def allow_hit(entry, rec):
    if entry.get("rule") and entry["rule"] != rec["rule_id"]:
        return False
    if entry.get("match") and entry["match"] != rec["match"]:
        return False
    if entry.get("lang") and not rec["language"].lower().startswith(str(entry["lang"]).lower()):
        return False
    if entry.get("file") and not fnmatch.fnmatch(rec["file"], entry["file"]):
        return False
    return True


# ---------------------------------------------------------------- check

def classify(match):
    rule = match.get("rule") or {}
    cat = (rule.get("category") or {}).get("id", "")
    issue = rule.get("issueType", "")
    return "blocking" if (cat in BLOCKING_CATEGORIES or issue in BLOCKING_ISSUE_TYPES) else "style"


def check_file(entry, api):
    """Returns (records, requests, warnings). Raises CheckError on API failure."""
    records, warnings, requests = [], [], 0
    for chunk in build_chunks(entry["items"]):
        text, spans = join_chunk(chunk)
        resp = api(text, entry["language"])
        requests += 1
        if not isinstance(resp, dict):
            raise CheckError("API response is not an object")
        if (resp.get("warnings") or {}).get("incompleteResults"):
            warnings.append("LanguageTool reported incompleteResults for this request")
        for m in resp.get("matches") or []:
            off = int(m.get("offset", 0))
            ln = int(m.get("length", 0))
            start, it, t = locate(spans, off)
            local = off - start
            i0 = u16_to_index(t, local)
            i1 = u16_to_index(t, local + ln)
            rule = m.get("rule") or {}
            cat = rule.get("category") or {}
            records.append({
                "file": entry["file"],
                "where": it["where"],
                "language": entry["language"],
                "text": it["text"],
                "match": it["text"][i0:i1],
                "offset": i0,
                "length": i1 - i0,
                "rule_id": rule.get("id", ""),
                "rule_description": rule.get("description", ""),
                "category_id": cat.get("id", ""),
                "category_name": cat.get("name", ""),
                "issue_type": rule.get("issueType", ""),
                "message": m.get("message", ""),
                "short_message": m.get("shortMessage", ""),
                "replacements": [r.get("value", "") for r in (m.get("replacements") or [])[:5]],
                "severity": classify(m),
                "justification": None,
            })
    return records, requests, warnings


def run(repo_root, content_dir, allow_path, api):
    entries = discover(repo_root, content_dir)
    allow, allow_err = load_allow(allow_path)
    used_allow = set()
    files, matches, errors = [], [], []
    if allow_err:
        errors.append(allow_err)
    for e in entries:
        fr = {"file": e["file"], "kind": e["kind"], "language": e["language"],
              "language_source": e["language_source"], "strings": len(e["items"]),
              "requests": 0, "status": "ok", "matches": 0, "warnings": [], "error": None}
        if e["error"] and not e["items"]:
            fr["status"], fr["error"] = "error", e["error"]
            errors.append(f"{e['file']}: {e['error']}")
        elif not e["items"]:
            fr["status"] = "no-strings"
        elif not e["language"]:
            fr["status"] = "skipped"
            fr["error"] = "no language: add a \"lang\" field (fr, nl, ar) or a language token to the file name"
        else:
            if e["error"]:
                fr["warnings"].append(e["error"])
                errors.append(f"{e['file']}: {e['error']}")
            try:
                recs, nreq, warns = check_file(e, api)
                fr["requests"], fr["warnings"] = nreq, fr["warnings"] + warns
                for r in recs:
                    for idx, a in enumerate(allow):
                        if allow_hit(a, r):
                            used_allow.add(idx)
                            if r["severity"] == "blocking":
                                r["severity"] = "justified"
                            r["justification"] = a["reason"]
                            break
                matches.extend(recs)
                fr["matches"] = len(recs)
            except CheckError as ex:
                fr["status"], fr["error"] = "error", str(ex)
                errors.append(f"{e['file']}: {ex}")
        files.append(fr)
    totals = {
        "files_found": len(files),
        "files_checked": sum(1 for f in files if f["status"] == "ok"),
        "files_skipped": sum(1 for f in files if f["status"] == "skipped"),
        "files_error": sum(1 for f in files if f["status"] == "error"),
        "strings_checked": sum(f["strings"] for f in files if f["status"] == "ok"),
        "requests": sum(f["requests"] for f in files),
        "blocking": sum(1 for m in matches if m["severity"] == "blocking"),
        "justified": sum(1 for m in matches if m["severity"] == "justified"),
        "style": sum(1 for m in matches if m["severity"] == "style"),
    }
    if errors:
        result = "error"
    elif totals["blocking"]:
        result = "fail"
    else:
        result = "pass"
    unused = [a for i, a in enumerate(allow) if i not in used_allow]
    return {"result": result, "totals": totals, "files": files, "matches": matches,
            "errors": errors, "unused_allow_entries": unused}


def exit_code(report):
    return {"pass": 0, "fail": 1}.get(report["result"], 2)


def check_expectations(report, expect_path):
    """Every expected mistake must appear as a blocking match. Returns (ok, lines)."""
    doc = _load_json(expect_path)
    lines, ok = [], True
    if report["errors"]:
        ok = False
        lines.append("check errors: " + "; ".join(report["errors"]))
    for exp in doc.get("expect", []):
        word = exp["match"].lower()
        hits = [m for m in report["matches"]
                if m["severity"] == "blocking" and m["file"].endswith(exp["file"])
                and word in m["match"].lower()
                and (not exp.get("language") or m["language"] == exp["language"])]
        if hits:
            h = hits[0]
            lines.append(f"FOUND   {exp['file']}: '{exp['match']}' -> {h['rule_id']} "
                         f"({h['category_id']}/{h['issue_type']}) suggestions: {', '.join(h['replacements']) or '-'}")
        else:
            ok = False
            lines.append(f"MISSING {exp['file']}: '{exp['match']}' was not reported as a blocking match")
    return ok, lines


# ---------------------------------------------------------------- output

def _md(s):
    return str(s).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ⏎ ").replace("`", "'")


def render_md(report, branch, commit):
    t = report["totals"]
    label = {"pass": "PASS (green)", "fail": "FAIL (red): spelling/grammar matches to fix or justify",
             "error": "ERROR (red): the check could not complete"}[report["result"]]
    out = [f"# lang-check: `{branch}`", "",
           f"- Result: **{label}**",
           f"- Commit: `{commit}`",
           f"- Time (UTC): {_dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
           f"- Checker: LanguageTool public API ({API_URL}), https://languagetool.org",
           f"- Files: {t['files_found']} found, {t['files_checked']} checked, {t['files_skipped']} skipped "
           f"(no language), {t['files_error']} error; {t['strings_checked']} strings in {t['requests']} requests",
           f"- Matches: **{t['blocking']} blocking**, {t['justified']} justified, {t['style']} style (never red)",
           "- Rule: see content/README-lang-check.md", ""]
    if report["errors"]:
        out += ["## Errors (not checked)", ""] + [f"- {_md(e)}" for e in report["errors"]] + [""]
    skipped = [f for f in report["files"] if f["status"] == "skipped"]
    if skipped:
        out += ["## Skipped files (no language detected)", ""] + \
               [f"- `{f['file']}`: {f['error']}" for f in skipped] + [""]
    for sev, title in (("blocking", "Blocking: spelling and grammar (fix, or justify in content/lang-check-allow.json)"),
                       ("justified", "Justified (allowlisted, not red)"),
                       ("style", "Style, punctuation, typography (informative, never red)")):
        rows = [m for m in report["matches"] if m["severity"] == sev]
        out += [f"## {title}: {len(rows)}", ""]
        if not rows:
            out += ["None.", ""]
            continue
        out += ["| File | Where | Lang | Rule | Category | Flagged | Message | Suggestions | Text |",
                "|---|---|---|---|---|---|---|---|---|"]
        for m in rows:
            msg = m["message"] + (f" (justified: {m['justification']})" if sev == "justified" else "")
            out.append("| " + " | ".join(_md(x) for x in (
                m["file"], m["where"], m["language"], m["rule_id"],
                f"{m['category_id']}/{m['issue_type']}", m["match"], msg,
                ", ".join(m["replacements"]) or "-", m["text"])) + " |")
        out.append("")
    out += ["## Files", "", "| File | Kind | Lang | Strings | Requests | Status | Matches |",
            "|---|---|---|---|---|---|---|"]
    for f in report["files"]:
        lang = f"{f['language'] or '-'} ({f['language_source'] or 'none'})"
        out.append("| " + " | ".join(_md(x) for x in (f["file"], f["kind"], lang, f["strings"],
                                                       f["requests"], f["status"], f["matches"])) + " |")
    out.append("")
    if report["unused_allow_entries"]:
        out += ["## Allowlist entries not used by this run (informative)", ""] + \
               [f"- {_md(json.dumps(a, ensure_ascii=False))}" for a in report["unused_allow_entries"]] + [""]
    return "\n".join(out)


def _esc(s, prop=False):
    s = str(s).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    if prop:
        s = s.replace(":", "%3A").replace(",", "%2C")
    return s


def annotations(report):
    lines = []
    for m in report["matches"]:
        if m["severity"] != "blocking":
            continue
        lines.append(f"::error file={_esc(m['file'], True)},title={_esc('lang-check ' + m['rule_id'], True)}::"
                     + _esc(f"{m['where']}: '{m['match']}': {m['message']} "
                            f"Suggestions: {', '.join(m['replacements']) or '-'}"))
    for e in report["errors"]:
        lines.append("::error title=lang-check::" + _esc(e))
    for f in report["files"]:
        if f["status"] == "skipped":
            lines.append(f"::warning file={_esc(f['file'], True)}::" + _esc(f["error"]))
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".", help="repository root")
    ap.add_argument("--content", default="content", help="content folder, relative to --root")
    ap.add_argument("--allow", default=None,
                    help="allowlist JSON (default <content>/lang-check-allow.json; '' disables)")
    ap.add_argument("--out", required=True, help="folder for report.md and report.json")
    ap.add_argument("--branch", default=os.environ.get("GITHUB_REF_NAME", "local"))
    ap.add_argument("--commit", default=os.environ.get("GITHUB_SHA", "local"))
    ap.add_argument("--expect", default=None, help="expected.json: self-test mode")
    ap.add_argument("--api-url", default=API_URL)
    ap.add_argument("--dry-run", action="store_true", help="list extracted strings, no API calls")
    a = ap.parse_args(argv)

    allow = a.allow if a.allow is not None else str(Path(a.root) / a.content / "lang-check-allow.json")
    if a.allow == "":
        allow = None
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    if a.dry_run:
        for e in discover(a.root, a.content):
            print(f"{e['file']} [{e['kind']}] lang={e['language']} ({e['language_source']})")
            for it in e["items"]:
                print(f"   {it['where']}: {it['text']!r}")
        return 0

    report = run(a.root, a.content, allow, make_api(a.api_url))
    report.update({"tool": "lang-check", "api": a.api_url, "branch": a.branch, "commit": a.commit,
                   "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "language_map": LANG_MAP,
                   "blocking_rule": {"categories": sorted(BLOCKING_CATEGORIES),
                                     "issue_types": sorted(BLOCKING_ISSUE_TYPES)}})
    md = render_md(report, a.branch, a.commit)
    code = exit_code(report)
    if a.expect:
        ok, lines = check_expectations(report, a.expect)
        report["self_test"] = {"ok": ok, "lines": lines}
        md += "\n## Self-test expectations\n\n" + "\n".join(f"- {_md(l)}" for l in lines) + "\n"
        code = 0 if ok else 2
        print("\n".join(lines))
    else:
        for line in annotations(report):
            print(line)
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "report.md").write_text(md, encoding="utf-8")
    t = report["totals"]
    print(f"lang-check: {report['result']} ({t['blocking']} blocking, {t['justified']} justified, "
          f"{t['style']} style, {t['files_checked']}/{t['files_found']} files, {len(report['errors'])} errors)")
    return code


if __name__ == "__main__":
    sys.exit(main())
