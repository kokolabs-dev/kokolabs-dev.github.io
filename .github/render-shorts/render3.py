#!/usr/bin/env python3
"""render-shorts renderer 3: native-looking full-bleed shorts and TikTok Photo Mode carousels.

Reads every content/<app>/<id>/storyboard3.json ("schema": 3; format: content/README-renderer3.md).
The old renderer (render.py, storyboard.json, schema 1) is untouched and runs first in the same job.

kind "video" -> media/<app>/<id>.mp4   1080x1920, 30 fps, H.264 High + AAC 44.1 kHz, under 8 MB
                media/<app>/<id>.jpg   poster (end of the hook shot, caption visible)
                media/<app>/<id>.json  render record: every asset with page + licence URL and sha256,
                                       sound bed credit, measured loudness, captions, post caption
kind "carousel" -> media/<app>/<id>/slide-01.jpg ... (2 or 10 JPGs, 1080x1920) + media/<app>/<id>.json
Both:            <report>/posters/<app>-<id>.contact.png  contact sheet (video: contact_sheet.py,
                                       hook at 0.3 s + middle of every shot + end card; carousel: all slides)

Rules enforced (fail closed):
- Full-bleed only: every shot/slide fills 1080x1920 (scale to cover + centre crop). No borders, no
  small phone on a background. App screens are cropped to the phone screen first (`crop`, required
  for App Store screenshots). One documented exception (15 Dec 2026): an app-screen carousel slide
  may opt in to "fit": "pad" (contain inside y 0..1440, never upscaled, on a solid colour; y 1440-1920
  stays plain), for screens whose key reading would otherwise sit under the TikTok bottom UI. Without
  the key the output is unchanged.
- Stock only from Pixabay, Pexels or Wikimedia Commons CC0, each asset with its page URL and the
  library's licence URL, plus the declarations no-identifiable-faces / no-logos / not-ai-generated.
  A stock URL that cannot be downloaded FAILS that storyboard (no silent fallback).
- Captions: white bold, black outline + soft shadow, top third of the safe area, at most 8 words per
  screen, optional word-by-word pops. Arabic is shaped with Pillow + libraqm (fails closed without
  it); every glyph is checked against the font (no tofu), so French accents and Arabic letters
  either render correctly or the storyboard is refused. Caption style "band" draws an 88 % black band;
  optional "band": "solid" (top level, or per shot / slide) makes it opaque (13 Dec 2026). Without the
  key the output is unchanged.
- Sound bed (video): downloaded from its royalty-free source, licence URL recorded, two-pass loudnorm
  to -14 LUFS integrated / -1.5 dBTP; the final file is measured and refused outside -14 +/- 2 LU.
- Sound design (optional, 15 Dec 2026; see sound_design.py, section "Sound design"): top-level "sfx",
  "auto_sfx", "snap_cuts_to_beats", "loop", shot keys "payoff" / "counter", sound.start "auto". Effects from
  sfx_library.json, bed ducked under them, cuts snapped to the bed's beats, loop crossfade, extra refusals
  (first 0.4 s under -30 LUFS, true peak over -1.0 dBTP). Without these keys the output is unchanged and
  sound_design.py is never imported.
- Truth: no free / gratuit / مجان anywhere; the end card, the post caption and the last slide of a
  story carousel name the subscription.

Needs ffmpeg + ffprobe on PATH, Pillow (with raqm for right-to-left text) and fonts-noto-core.
Status when written (8 Dec 2026): written, not yet run (the authoring session had no shell).

Usage:
  python3 -I render3.py --repo <repo root> --work <temp dir> --report <dir>
                        [--branch <name>] [--force] [--only <storyboard id>]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

RENDERER3_VERSION = "3.0"

W, H, FPS = 1080, 1920, 30
SS = 2                                   # supersampling before a push-in (smooth zoom)
MAX_BYTES = 8 * 1024 * 1024              # per video (binaries are committed to git)
BUDGET_BYTES = int(7.2 * 1024 * 1024)
MAX_VIDEO_DL = 400 * 1024 * 1024
MAX_IMAGE_DL = 25 * 1024 * 1024
MAX_AUDIO_DL = 40 * 1024 * 1024

# Safe area (TikTok / Reels UI): right-hand buttons, top tabs, bottom caption bar.
SAFE_L, SAFE_R, SAFE_T, SAFE_B = 60, 140, 220, 480
SAFE_W = W - SAFE_L - SAFE_R             # 880
CX = (SAFE_L + W - SAFE_R) // 2          # 500
# Captions live in the top third: block centred on CAP_CY, never above CAP_TOP / below CAP_BOTTOM.
CAP_TOP, CAP_CY, CAP_BOTTOM = 250, 470, 800
CAPTION_SIZES = (92, 84, 76, 68)         # tried in order, never smaller
CAPTION_MAX_LINES = 3
TITLE_SIZES = (96, 88, 80, 72)           # carousel slide text
SUB_SIZES = (56, 50, 44)                 # carousel slide sub line
MAX_WORDS = 8                            # per caption screen (owner brief, 8 Dec)
MAX_SUB_WORDS = 12
POP_STEP = 0.15                          # seconds per word for "pop": "words"
BAND_ALPHA = 224                         # "band" caption style: full-width black band, 88 % (default)
BAND_SOLID_ALPHA = 255                   # optional "band": "solid" (storyboard, shot or slide): opaque band
PAD_H = H - SAFE_B                       # optional slide "fit": "pad": the screen fits inside y 0..1440
PAD_EDGE_ROWS = 4                        # pad colour default: per-channel median of the crop's bottom rows
HEX_COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")
LAUNCH_UA = "kokolabs-render3/1 (+https://github.com/kokolabs-dev)"

TARGET_LUFS, TARGET_TP, TARGET_LRA, LUFS_TOL = -14.0, -1.5, 11.0, 2.0

SITE_BASE = "https://kokolabs-dev.github.io"
REPO_SLUG = "kokolabs-dev/kokolabs-dev.github.io"

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}$")
SAFE_PATH = re.compile(r"^[A-Za-z0-9_./-]+$")
RTL = re.compile("[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]")

# Stock libraries whose licence allows free commercial use and modification without attribution.
STOCK = {
    "pixabay": {"page_hosts": {"pixabay.com"}, "file_hosts": {"cdn.pixabay.com"},
                "licence": "https://pixabay.com/service/license-summary/"},
    "pexels": {"page_hosts": {"www.pexels.com", "pexels.com"},
               "file_hosts": {"videos.pexels.com", "images.pexels.com"},
               "licence": "https://www.pexels.com/license/"},
    "wikimedia-cc0": {"page_hosts": {"commons.wikimedia.org"}, "file_hosts": {"upload.wikimedia.org"},
                      "licence": "https://creativecommons.org/publicdomain/zero/1.0/"},
}
APP_PAGE_HOSTS = {"apps.apple.com", "play.google.com"}
REQUIRED_DECLARATIONS = {"no-identifiable-faces", "no-logos", "not-ai-generated"}
AI_SLUG = re.compile(r"(^|[-/_])ai[-_](generated|created|art|image|video|generative)", re.IGNORECASE)

SUBSCRIPTION_WORDS = {"en": ("subscription",), "fr": ("abonnement",), "ar": ("اشتراك",)}
FORBIDDEN = (re.compile(r"\bfree\b", re.IGNORECASE), re.compile("gratuit", re.IGNORECASE), re.compile("مجان"))

TOP_VIDEO = {"schema", "kind", "app", "id", "lang", "format", "notes", "arabic_font", "assets", "shots",
             "end_card", "sound", "post_caption", "band",
             "sfx", "auto_sfx", "snap_cuts_to_beats", "loop"}           # sound design (optional, 15 Dec 2026)
TOP_CAROUSEL = {"schema", "kind", "app", "id", "lang", "format", "notes", "arabic_font", "assets", "variant",
                "slides", "post_caption", "band"}
ASSET_KEYS = {"type", "source", "url", "page_url", "licence_url", "declared", "title", "author", "notes"}
SHOT_KEYS = {"asset", "duration", "start", "crop", "push_in", "captions", "caption_style", "notes", "band",
             "payoff", "counter"}                                        # sound design (optional)
CAPTION_KEYS = {"text", "at", "until", "pop"}
SLIDE_KEYS = {"asset", "at", "crop", "text", "sub", "caption_style", "notes", "band", "fit", "pad_colour"}
END_KEYS = {"app_name", "store_line", "url_line", "duration"}
SOUND_KEYS = {"source", "url", "page_url", "licence_url", "title", "author", "start", "notes"}

FONT_DIR = "/usr/share/fonts/truetype/noto"
LATIN_FONTS = [f"{FONT_DIR}/NotoSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
ARABIC_FONTS = {"sans": [f"{FONT_DIR}/NotoSansArabic-Bold.ttf", f"{FONT_DIR}/NotoNaskhArabic-Bold.ttf"],
                "naskh": [f"{FONT_DIR}/NotoNaskhArabic-Bold.ttf", f"{FONT_DIR}/NotoSansArabic-Bold.ttf"]}
FC_FAMILIES = {"latin": "Noto Sans:bold", "sans": "Noto Sans Arabic:bold", "naskh": "Noto Naskh Arabic:bold"}


class StoryboardError(Exception):
    """The storyboard is invalid; nothing was rendered for it."""


def sound_design_module():
    """sound_design.py next to this file; imported only for storyboards that use sound design."""
    here = str(pathlib.Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import sound_design  # noqa: E402
    return sound_design


# --------------------------------------------------------------------------- helpers

def log(msg: str) -> None:
    print(msg, flush=True)


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed ({p.returncode}): {p.stderr[-2000:]}")
    return p


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_keys(d: dict, allowed: set, where: str) -> None:
    unknown = [k for k in d if k not in allowed and not k.startswith("_")]
    if unknown:
        raise StoryboardError(f"{where}: unknown key(s) {unknown} (typo?)")


def number(v, name: str, lo: float, hi: float) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise StoryboardError(f"{name} must be a number")
    if not lo <= v <= hi:
        raise StoryboardError(f"{name} must be between {lo} and {hi} (got {v})")
    return float(v)


def text_field(v, name: str, max_len: int, required: bool) -> str:
    if v is None or v == "":
        if required:
            raise StoryboardError(f"{name} is required")
        return ""
    if not isinstance(v, str):
        raise StoryboardError(f"{name} must be a string")
    if len(v) > max_len:
        raise StoryboardError(f"{name} is longer than {max_len} characters")
    return v


def words(text: str) -> list[str]:
    """Words a viewer reads: whitespace tokens holding at least one letter or digit (":" is not a word)."""
    return [t for t in text.split() if any(unicodedata.category(c)[0] in "LN" for c in t)]


def fold(text: str) -> str:
    t = unicodedata.normalize("NFD", text)
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn" and ch != "ـ")
    return unicodedata.normalize("NFC", t).casefold()


def check_forbidden(text: str, where: str) -> None:
    f = fold(text)
    for pat in FORBIDDEN:
        m = pat.search(f)
        if m:
            raise StoryboardError(f'{where} must not say "{m.group(0)}": both apps need a subscription '
                                  "(never free / gratuit / مجاني)")


def check_subscription(text: str, lang: str, where: str) -> None:
    primary = lang.split("-")[0].lower()
    ws = SUBSCRIPTION_WORDS.get(primary)
    if ws is None:
        raise StoryboardError(f"no subscription word known for lang {primary!r}; add it to SUBSCRIPTION_WORDS")
    if not any(fold(w) in fold(text) for w in ws):
        raise StoryboardError(f"{where} must name the subscription in {primary!r} (one of {list(ws)})")


def host(url: str) -> str:
    return (urllib.parse.urlparse(url).hostname or "").lower()


def https(url, name: str) -> str:
    url = text_field(url, name, 2000, True)
    p = urllib.parse.urlparse(url)
    if p.scheme != "https" or not p.hostname:
        raise StoryboardError(f"{name} must be an https URL")
    return url


def is_app_file_host(url: str) -> bool:
    h, p = host(url), urllib.parse.urlparse(url).path
    return (bool(re.fullmatch(r"is[0-9]+-ssl\.mzstatic\.com", h)) or h == "kokolabs-dev.github.io"
            or (h == "raw.githubusercontent.com" and p.startswith("/kokolabs-dev/")))


def crop_box(v, where: str, required: bool) -> tuple[float, float, float, float]:
    if v is None:
        if required:
            raise StoryboardError(f"{where}.crop is required for App Store screenshots: [x0, y0, x1, y1], 0..1, "
                                  "the phone screen only (no store headline, no status bar)")
        return (0.0, 0.0, 1.0, 1.0)
    if not (isinstance(v, list) and len(v) == 4):
        raise StoryboardError(f"{where}.crop must be [x0, y0, x1, y1] with values 0..1")
    x0, y0, x1, y1 = (number(c, f"{where}.crop[{k}]", 0, 1) for k, c in enumerate(v))
    if x1 - x0 < 0.1 or y1 - y0 < 0.1:
        raise StoryboardError(f"{where}.crop must have x1 > x0 and y1 > y0 (at least 0.1 apart)")
    return (x0, y0, x1, y1)


def band_alpha_of(d: dict, where: str, default: int) -> int:
    """Alpha of the "band" caption background. The key is optional; when it is absent the default
    (BAND_ALPHA, or the storyboard-level choice for a shot/slide) applies unchanged. Only "solid" is
    accepted: an opaque band that hides the UI under the caption (REVIEW-RULE.md rule 3)."""
    if "band" not in d:
        return default
    if d["band"] != "solid":
        raise StoryboardError(f'{where} must be "solid" (opaque caption band) or left out '
                              f"(default: {round(BAND_ALPHA / 255 * 100)} % band); got {d['band']!r}")
    return BAND_SOLID_ALPHA


def fit_of(s: dict, asset: dict, where: str) -> tuple[str, str | None]:
    """Slide layout. Default "cover" (full-bleed, unchanged). Optional "fit": "pad" (15 Dec 2026), app
    screens only: the crop is scaled to fit inside 1080 x PAD_H (contain, never upscaled) on a solid colour,
    and y PAD_H..1920 stays plain, so no screen text can sit under the TikTok bottom UI. "pad_colour"
    ("#RRGGBB", optional, only with "pad"): the background; default = the crop's bottom-edge colour."""
    if "fit" not in s:
        if "pad_colour" in s:
            raise StoryboardError(f'{where}.pad_colour only applies with "fit": "pad"')
        return "cover", None
    if s["fit"] != "pad":
        raise StoryboardError(f'{where}.fit must be "pad" or left out (default: full-bleed cover); '
                              f"got {s['fit']!r}")
    if asset["source"] != "app":
        raise StoryboardError(f'{where}.fit "pad" is only for app screens; stock stays full-bleed')
    colour = s.get("pad_colour")
    if colour is not None and not (isinstance(colour, str) and HEX_COLOUR.match(colour)):
        raise StoryboardError(f'{where}.pad_colour must be "#RRGGBB"; got {colour!r}')
    return "pad", (colour.lower() if colour else None)


def pad_geometry(cw: int, ch: int) -> tuple[float, int, int, int, int]:
    """(scale, w, h, x, y) for "fit": "pad": contain a cw x ch crop inside 1080 x PAD_H, scale <= 1.0
    (never upscaled), centred horizontally and inside y 0..PAD_H."""
    if cw <= 0 or ch <= 0:
        raise StoryboardError(f"empty crop ({cw}x{ch})")
    s = min(W / cw, PAD_H / ch, 1.0)
    w, h = min(W, max(1, round(cw * s))), min(PAD_H, max(1, round(ch * s)))
    return s, w, h, (W - w) // 2, (PAD_H - h) // 2


def edge_colour(img) -> str:
    """Colour "#rrggbb": per-channel median of the bottom PAD_EDGE_ROWS rows of an RGB Pillow image (the
    screen background right under the last line of text, so the pad joins it without a visible seam)."""
    from PIL import ImageStat
    w, h = img.size
    strip = img.convert("RGB").crop((0, max(0, h - PAD_EDGE_ROWS), w, h))
    r, g, b = (int(v) for v in ImageStat.Stat(strip).median[:3])
    return f"#{r:02x}{g:02x}{b:02x}"


# --------------------------------------------------------------------------- validation

def validate_asset(name: str, a, where: str) -> dict:
    if not isinstance(a, dict):
        raise StoryboardError(f"{where} must be an object")
    check_keys(a, ASSET_KEYS, where)
    typ = a.get("type")
    if typ not in ("video", "image"):
        raise StoryboardError(f'{where}.type must be "video" or "image"')
    src = a.get("source")
    url = https(a.get("url"), f"{where}.url")
    page = https(a.get("page_url"), f"{where}.page_url")
    out = {"name": name, "type": typ, "source": src, "url": url, "page_url": page,
           "title": text_field(a.get("title"), f"{where}.title", 200, False),
           "author": text_field(a.get("author"), f"{where}.author", 200, False)}
    if src == "app":
        if typ != "image":
            raise StoryboardError(f"{where}: app assets are screen images (screen recordings: not supported yet)")
        if not is_app_file_host(url):
            raise StoryboardError(f"{where}.url: app screens must come from *.mzstatic.com (public store "
                                  "screenshots, demo data), kokolabs-dev.github.io or raw.githubusercontent.com/kokolabs-dev")
        if host(page) not in APP_PAGE_HOSTS:
            raise StoryboardError(f"{where}.page_url must be the app's store page (apps.apple.com / play.google.com)")
        out["licence_url"] = None
        out["licence"] = "own app: public store screenshot (demo data)"
        return out
    lib = STOCK.get(src)
    if lib is None:
        raise StoryboardError(f"{where}.source must be one of {sorted(STOCK) + ['app']}")
    if host(url) not in lib["file_hosts"]:
        raise StoryboardError(f"{where}.url must be on {sorted(lib['file_hosts'])} for source {src}")
    if host(page) not in lib["page_hosts"]:
        raise StoryboardError(f"{where}.page_url must be on {sorted(lib['page_hosts'])} for source {src}")
    lic = https(a.get("licence_url"), f"{where}.licence_url")
    if lic.rstrip("/") != lib["licence"].rstrip("/"):
        raise StoryboardError(f"{where}.licence_url must be {lib['licence']} for source {src}")
    if AI_SLUG.search(urllib.parse.urlparse(page).path) or AI_SLUG.search(urllib.parse.urlparse(url).path):
        raise StoryboardError(f"{where}: the page or file is labelled AI-generated; AI imagery is not allowed")
    decl = a.get("declared")
    if not (isinstance(decl, list) and REQUIRED_DECLARATIONS <= set(decl)):
        raise StoryboardError(f"{where}.declared must list {sorted(REQUIRED_DECLARATIONS)} (checked by looking "
                              "at the asset page before use)")
    out["licence_url"] = lic
    out["licence"] = {"pixabay": "Pixabay Content License", "pexels": "Pexels License",
                      "wikimedia-cc0": "CC0 1.0"}[src]
    return out


def validate_captions(v, dur: float, where: str, required_at_zero: bool) -> list[dict]:
    if v is None:
        v = []
    if not isinstance(v, list) or len(v) > 3:
        raise StoryboardError(f"{where}.captions must be a list of 0 to 3 caption screens")
    caps, prev_end = [], 0.0
    for k, c in enumerate(v):
        w = f"{where}.captions[{k}]"
        if not isinstance(c, dict):
            raise StoryboardError(f"{w} must be an object")
        check_keys(c, CAPTION_KEYS, w)
        text = text_field(c.get("text"), f"{w}.text", 90, True)
        n = len(words(text))
        if n > MAX_WORDS:
            raise StoryboardError(f"{w}.text has {n} words; at most {MAX_WORDS} per screen")
        at = number(c.get("at", prev_end), f"{w}.at", 0, max(0.0, dur - 0.3))
        until = number(c.get("until", dur), f"{w}.until", at + 0.3, dur)
        if at < prev_end - 1e-6:
            raise StoryboardError(f"{w}.at overlaps the previous caption screen")
        pop = c.get("pop", "none")
        if pop not in ("none", "words"):
            raise StoryboardError(f'{w}.pop must be "none" or "words"')
        tokens = len(text.split())  # pops reveal every token, punctuation included
        if pop == "words" and at + tokens * POP_STEP > until:
            raise StoryboardError(f"{w}: {tokens} word pops need {tokens * POP_STEP:.2f}s, the screen lasts "
                                  f"{until - at:.2f}s")
        caps.append({"text": text, "at": at, "until": until, "pop": pop})
        prev_end = until
    if required_at_zero and (not caps or caps[0]["at"] > 0.05):
        raise StoryboardError(f"{where}: the hook shot must have a caption from 0.0 s")
    return caps


def validate(sb, sb_path: pathlib.Path, repo: pathlib.Path) -> dict:
    if not isinstance(sb, dict):
        raise StoryboardError("storyboard must be a JSON object")
    if sb.get("schema") != 3:
        raise StoryboardError('"schema": 3 is required (storyboard3.json)')
    kind = sb.get("kind")
    if kind not in ("video", "carousel"):
        raise StoryboardError('kind must be "video" or "carousel"')
    check_keys(sb, TOP_VIDEO if kind == "video" else TOP_CAROUSEL, "storyboard")
    app, sid = sb.get("app"), sb.get("id")
    if not (isinstance(app, str) and SLUG.match(app)) or not (isinstance(sid, str) and SLUG.match(sid)):
        raise StoryboardError("app and id must be lowercase slugs (a-z, 0-9, -)")
    rel = sb_path.resolve().relative_to((repo / "content").resolve())
    if rel.parts[0] != app:
        raise StoryboardError(f'app "{app}" does not match its folder content/{rel.parts[0]}/')
    lang = sb.get("lang")
    if not (isinstance(lang, str) and lang.split("-")[0].lower() in SUBSCRIPTION_WORDS):
        raise StoryboardError(f"lang must be one of {sorted(SUBSCRIPTION_WORDS)} (optionally with a region)")
    text_field(sb.get("format"), "format", 40, False)
    arabic_font = sb.get("arabic_font", "sans")
    if arabic_font not in ARABIC_FONTS:
        raise StoryboardError('arabic_font must be "sans" (Noto Sans Arabic) or "naskh" (Noto Naskh Arabic)')
    band_top = band_alpha_of(sb, "band", BAND_ALPHA)  # optional; absent = BAND_ALPHA, exactly as before

    assets_in = sb.get("assets")
    if not (isinstance(assets_in, dict) and 1 <= len(assets_in) <= 16):
        raise StoryboardError("assets must be an object of 1 to 16 named assets")
    assets = {}
    for name, a in assets_in.items():
        if name.startswith("_"):
            continue
        if not NAME.match(name):
            raise StoryboardError(f"asset name {name!r} must be a short lowercase name")
        assets[name] = validate_asset(name, a, f"assets.{name}")

    def asset_of(v, where):
        if v not in assets:
            raise StoryboardError(f"{where}.asset must name one of {sorted(assets)}")
        return assets[v]

    def style_of(v, a, where):
        st = v if v is not None else ("band" if a["source"] == "app" else "outline")
        if st not in ("outline", "band"):
            raise StoryboardError(f'{where}.caption_style must be "outline" or "band"')
        return st

    post = text_field(sb.get("post_caption"), "post_caption", 2200, True)
    check_forbidden(post, "post_caption")
    check_subscription(post, lang, "post_caption")
    all_text = [post]
    spec = {"kind": kind, "app": app, "id": sid, "lang": lang, "arabic_font": arabic_font,
            "assets": assets, "post_caption": post, "format": sb.get("format") or ""}

    if kind == "video":
        shots_in = sb.get("shots")
        if not (isinstance(shots_in, list) and 2 <= len(shots_in) <= 12):
            raise StoryboardError("shots must be a list of 2 to 12 shots")
        shots = []
        for i, s in enumerate(shots_in):
            where = f"shots[{i}]"
            if not isinstance(s, dict):
                raise StoryboardError(f"{where} must be an object")
            check_keys(s, SHOT_KEYS, where)
            a = asset_of(s.get("asset"), where)
            dur = number(s.get("duration", 2.0), f"{where}.duration", 1.0, 6.0)
            start = number(s.get("start", 0.0), f"{where}.start", 0, 600)
            if a["type"] == "image" and start:
                raise StoryboardError(f"{where}.start only applies to video assets")
            crop = crop_box(s.get("crop"), where, required="mzstatic.com" in host(a["url"]))
            push = number(s.get("push_in", 0.04 if a["type"] == "video" else 0.03), f"{where}.push_in", 0, 0.12)
            caps = validate_captions(s.get("captions"), dur, where, required_at_zero=(i == 0))
            for c in caps:
                check_forbidden(c["text"], f"{where} caption")
                all_text.append(c["text"])
            shots.append({"asset": a["name"], "duration": dur, "start": start, "crop": crop, "push_in": push,
                          "captions": caps, "style": style_of(s.get("caption_style"), a, where),
                          "band_alpha": band_alpha_of(s, f"{where}.band", band_top)})
        e = sb.get("end_card")
        if not isinstance(e, dict):
            raise StoryboardError("end_card is required (app_name, store_line)")
        check_keys(e, END_KEYS, "end_card")
        end = {"app_name": text_field(e.get("app_name"), "end_card.app_name", 30, True),
               "store_line": text_field(e.get("store_line"), "end_card.store_line", 80, True),
               "url_line": text_field(e.get("url_line"), "end_card.url_line", 60, False),
               "duration": number(e.get("duration", 2.0), "end_card.duration", 1.5, 4.0)}
        end_text = " ".join([end["app_name"], end["store_line"], end["url_line"]])
        check_forbidden(end_text, "end_card")
        check_subscription(end_text, lang, "end_card")
        all_text.append(end_text)
        snd = sb.get("sound")
        if not isinstance(snd, dict):
            raise StoryboardError("sound is required: a royalty-free sound bed with its page and licence URL "
                                  "(no TikTok / Instagram library music)")
        check_keys(snd, SOUND_KEYS, "sound")
        lib = STOCK.get(snd.get("source"))
        if lib is None:
            raise StoryboardError(f"sound.source must be one of {sorted(STOCK)}")
        surl = https(snd.get("url"), "sound.url")
        spage = https(snd.get("page_url"), "sound.page_url")
        slic = https(snd.get("licence_url"), "sound.licence_url")
        if host(surl) not in lib["file_hosts"] or host(spage) not in lib["page_hosts"]:
            raise StoryboardError(f"sound.url / sound.page_url must be on the {snd.get('source')} hosts")
        if slic.rstrip("/") != lib["licence"].rstrip("/"):
            raise StoryboardError(f"sound.licence_url must be {lib['licence']}")
        if AI_SLUG.search(urllib.parse.urlparse(spage).path):
            raise StoryboardError("sound: the page is labelled AI-generated")
        sound = {"source": snd["source"], "url": surl, "page_url": spage, "licence_url": slic,
                 "title": text_field(snd.get("title"), "sound.title", 200, True),
                 "author": text_field(snd.get("author"), "sound.author", 200, False),
                 "start": "auto" if snd.get("start") == "auto" else number(snd.get("start", 0.0), "sound.start",
                                                                             0, 3600)}
        frames = [max(2, round(s["duration"] * FPS)) for s in shots]
        total = (sum(frames) + max(2, round(end["duration"] * FPS))) / FPS
        if not 6.0 <= total <= 60.0:
            raise StoryboardError(f"total duration {total:.1f}s must be between 6 and 60 seconds")
        # Sound design (optional): only storyboards that use one of its keys load sound_design.py.
        sd = None
        uses_sd = (any(k in sb for k in ("sfx", "auto_sfx", "snap_cuts_to_beats", "loop"))
                   or any(isinstance(s, dict) and ("payoff" in s or "counter" in s) for s in shots_in))
        if uses_sd or sound["start"] == "auto":
            sdm = sound_design_module()
            try:
                sd = sdm.parse(sb, shots)
            except sdm.SoundDesignError as exc:
                raise StoryboardError(str(exc))
            if sd is None and sound["start"] == "auto":
                raise StoryboardError('sound.start "auto" needs sound design ("auto_sfx", "snap_cuts_to_beats" '
                                      'or "sfx")')
            if sd is not None:
                for ev in sd["manual"]:
                    if ev["t"] >= total:
                        raise StoryboardError(f"sfx {ev['id']} at {ev['t']}s is after the end of the video "
                                              f"({total:.2f}s)")
        spec.update(shots=shots, end=end, sound=sound, total=total, sound_design=sd)
    else:
        variant = sb.get("variant")
        want = {"before-after": 2, "story": 10}.get(variant)
        if want is None:
            raise StoryboardError('variant must be "before-after" (2 slides) or "story" (10 slides)')
        slides_in = sb.get("slides")
        if not (isinstance(slides_in, list) and len(slides_in) == want):
            raise StoryboardError(f"a {variant} carousel has exactly {want} slides")
        slides = []
        for i, s in enumerate(slides_in):
            where = f"slides[{i}]"
            if not isinstance(s, dict):
                raise StoryboardError(f"{where} must be an object")
            check_keys(s, SLIDE_KEYS, where)
            a = asset_of(s.get("asset"), where)
            at = number(s.get("at", 0.0), f"{where}.at", 0, 600)
            if a["type"] == "image" and at:
                raise StoryboardError(f"{where}.at only applies to video assets (frame time)")
            text = text_field(s.get("text"), f"{where}.text", 90, True)
            sub = text_field(s.get("sub"), f"{where}.sub", 120, False)
            if len(words(text)) > MAX_WORDS:
                raise StoryboardError(f"{where}.text has {len(words(text))} words; at most {MAX_WORDS}")
            if len(words(sub)) > MAX_SUB_WORDS:
                raise StoryboardError(f"{where}.sub has {len(words(sub))} words; at most {MAX_SUB_WORDS}")
            check_forbidden(text + " " + sub, where)
            all_text += [text, sub]
            fit, pad_colour = fit_of(s, a, where)
            slides.append({"asset": a["name"], "at": at, "fit": fit, "pad_colour": pad_colour,
                           "crop": crop_box(s.get("crop"), where, required="mzstatic.com" in host(a["url"])),
                           "text": text, "sub": sub, "style": style_of(s.get("caption_style"), a, where),
                           "band_alpha": band_alpha_of(s, f"{where}.band", band_top)})
        if assets[slides[-1]["asset"]]["source"] != "app":
            raise StoryboardError("the last slide must show the app (a real app screen)")
        if variant == "story":
            check_subscription(slides[-1]["text"] + " " + slides[-1]["sub"], lang, "the last slide")
        spec.update(variant=variant, slides=slides)

    used = ({s["asset"] for s in spec.get("shots", [])} | {s["asset"] for s in spec.get("slides", [])})
    unused = sorted(set(assets) - used)
    if unused:
        raise StoryboardError(f"assets {unused} are declared but never used (keep the credit list exact)")
    spec["rtl"] = any(RTL.search(t) for t in all_text if t)
    return spec


def hold_reason(sb) -> str | None:
    if not isinstance(sb, dict) or "_hold" not in sb:
        return None
    h = sb["_hold"]
    if not (isinstance(h, str) and h.strip()):
        raise StoryboardError('"_hold" must be a non-empty reason string')
    return h.strip()


# --------------------------------------------------------------------------- downloads

def download(url: str, families: set, dest: pathlib.Path, max_bytes: int) -> None:
    """Fetch url to dest. Fails loudly: a stock URL that cannot be fetched fails the storyboard."""
    tmp = dest.with_suffix(dest.suffix + ".part")
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": LAUNCH_UA, "Accept": "*/*"})
            total = 0
            with urllib.request.urlopen(req, timeout=120) as r:
                if host(r.geturl()) not in families:
                    raise StoryboardError(f"{url} redirected to {host(r.geturl())}, which is not allowed")
                with open(tmp, "wb") as f:
                    while True:
                        chunk = r.read(1 << 20)
                        if not chunk:
                            break
                        total += len(chunk)
                        if total > max_bytes:
                            raise StoryboardError(f"{url} is larger than {max_bytes // 1048576} MB")
                        f.write(chunk)
            if total == 0:
                raise RuntimeError("empty response")
            os.replace(tmp, dest)
            return
        except StoryboardError:
            raise
        except Exception as exc:  # network blip, 403, 404: retried, then a loud failure
            last = exc
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"DOWNLOAD FAILED, storyboard not rendered (no fallback): {url}: {last}")


def probe(path: pathlib.Path) -> dict:
    out = run(["ffprobe", "-v", "error", "-show_entries",
               "stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate:format=duration",
               "-of", "json", str(path)]).stdout
    return json.loads(out)


def fetch_asset(a: dict, cache: pathlib.Path) -> dict:
    """Download one asset (or sound) once per run and check that it is what it claims to be."""
    key = hashlib.sha256(a["url"].encode()).hexdigest()[:20]
    kind = a.get("type", "audio")
    dest = cache / f"{kind}-{key}"
    if not dest.exists():
        lib = STOCK.get(a.get("source"))
        fam = lib["file_hosts"] if lib else {host(a["url"])}
        limit = {"video": MAX_VIDEO_DL, "image": MAX_IMAGE_DL}.get(kind, MAX_AUDIO_DL)
        download(a["url"], fam, dest, limit)
    info = probe(dest)
    streams = info.get("streams", [])
    if kind == "video":
        v = [s for s in streams if s.get("codec_type") == "video"]
        if not v:
            raise StoryboardError(f"{a['url']} is not a video")
        dur = float(info.get("format", {}).get("duration", 0) or 0)
        meta = {"width": v[0].get("width"), "height": v[0].get("height"), "duration_s": round(dur, 3)}
    elif kind == "image":
        head = dest.read_bytes()[:12]
        if not (head.startswith(b"\x89PNG") or head.startswith(b"\xff\xd8\xff") or head[8:12] == b"WEBP"):
            raise StoryboardError(f"{a['url']} is not a PNG, JPEG or WebP image")
        v = [s for s in streams if s.get("codec_type") == "video"]
        meta = {"width": v[0].get("width") if v else None, "height": v[0].get("height") if v else None}
    else:
        if not [s for s in streams if s.get("codec_type") == "audio"]:
            raise StoryboardError(f"{a['url']} has no audio stream")
        meta = {"duration_s": round(float(info.get("format", {}).get("duration", 0) or 0), 3)}
    return {"path": dest, "sha256": sha256_file(dest), "bytes": dest.stat().st_size, **meta}


# --------------------------------------------------------------------------- text (Pillow)

def font_candidates(kind: str) -> list[str]:
    cands = list(LATIN_FONTS if kind == "latin" else ARABIC_FONTS[kind])
    try:
        out = subprocess.run(["fc-match", "--format=%{file}", FC_FAMILIES[kind]],
                             capture_output=True, text=True).stdout.strip()
        if out:
            cands.append(out)
    except FileNotFoundError:
        pass
    return [c for c in dict.fromkeys(cands) if os.path.isfile(c)]


class TextEngine:
    """Shapes and draws caption layers (full-frame transparent RGBA) with Pillow."""

    def __init__(self, need_rtl: bool, arabic_font: str):
        from PIL import Image, ImageDraw, ImageFilter, ImageFont, features
        self.Image, self.ImageDraw, self.ImageFilter, self.ImageFont = Image, ImageDraw, ImageFilter, ImageFont
        self.raqm = bool(features.check("raqm"))
        self.latin = font_candidates("latin")
        self.arabic = font_candidates(arabic_font)
        self.used: list[str] = []
        self._fonts: dict = {}
        self._sig: dict = {}
        self._pick: dict = {}
        if not self.latin:
            raise RuntimeError("no Latin bold font found (install fonts-noto-core)")
        if need_rtl:
            if not self.raqm:
                raise StoryboardError("Arabic text needs Pillow with libraqm; this runner has none, so letters "
                                      "would render unjoined (refused)")
            if not self.arabic:
                raise RuntimeError("no Arabic font found (install fonts-noto-core)")
            self._self_test()

    def font(self, path: str, size: int):
        k = (path, size)
        if k not in self._fonts:
            eng = self.ImageFont.Layout.RAQM if self.raqm else self.ImageFont.Layout.BASIC
            self._fonts[k] = self.ImageFont.truetype(path, size, layout_engine=eng)
        return self._fonts[k]

    def _self_test(self) -> None:
        path = self.arabic[0]
        sample = "ببب"

        def ink(f, **kw):
            im = self.Image.new("L", (400, 160), 0)
            self.ImageDraw.Draw(im).text((20, 20), sample, font=f, fill=255, **kw)
            return im.tobytes()

        shaped = ink(self.font(path, 48), direction="rtl", language="ar")
        basic = ink(self.ImageFont.truetype(path, 48, layout_engine=self.ImageFont.Layout.BASIC))
        if shaped == basic or not any(shaped):
            raise StoryboardError(f"Pillow raqm did not join Arabic letters with {os.path.basename(path)}")

    def _glyph(self, path: str, f, ch: str) -> bytes:
        k = (path, f.size, ch)
        if k not in self._sig:
            im = self.Image.new("L", (3 * f.size + 8, 3 * f.size + 8), 0)
            self.ImageDraw.Draw(im).text((f.size, f.size), ch, font=f, fill=255)
            box = im.getbbox()
            self._sig[k] = im.crop(box).tobytes() if box else b""
        return self._sig[k]

    def covers(self, path: str, f, text: str) -> bool:
        notdef = self._glyph(path, f, "\U000F0000")  # private use: drawn as .notdef (tofu)
        for ch in set(text):
            if ch.isspace() or unicodedata.category(ch) in ("Mn", "Me", "Cf"):
                continue
            if self._glyph(path, f, ch) == notdef:
                return False
        return True

    def kw(self, direction: str) -> dict:
        if not self.raqm:
            return {}
        return {"direction": direction, "language": "ar"} if direction == "rtl" else {"direction": "ltr"}

    def pick(self, line: str, size: int, what: str):
        k = (line, size)
        if k in self._pick:
            return self._pick[k]
        direction = "rtl" if RTL.search(line) else "ltr"
        order = self.arabic + self.latin if direction == "rtl" else self.latin + self.arabic
        for path in order:
            f = self.font(path, size)
            if self.covers(path, f, line):
                name = os.path.basename(path)
                if name not in self.used:
                    self.used.append(name)
                self._pick[k] = (f, direction)
                return self._pick[k]
        raise StoryboardError(f"{what}: no installed font has every character of {line!r} (put Latin words "
                              "such as the app name on their own line, use Arabic-Indic digits in Arabic lines)")

    @staticmethod
    def stroke(size: int) -> int:
        return max(4, size // 11)

    def width(self, line: str, size: int, what: str) -> float:
        f, d = self.pick(line, size, what)
        return f.getlength(line, **self.kw(d)) + 2 * self.stroke(size)

    def fit(self, text: str, sizes: tuple, max_lines: int, what: str) -> tuple[int, list[str]]:
        paras = [" ".join(p.split()) for p in text.split("\n") if p.strip()]
        for fs in sizes:
            lines, ok = [], True
            for para in paras:
                cur = ""
                for w in para.split(" "):
                    cand = f"{cur} {w}" if cur else w
                    if self.width(cand, fs, what) <= SAFE_W:
                        cur = cand
                    elif cur and self.width(w, fs, what) <= SAFE_W:
                        lines.append(cur)
                        cur = w
                    else:
                        ok = False
                        break
                if not ok:
                    break
                lines.append(cur)
            if ok and len(lines) <= max_lines:
                return fs, lines
        raise StoryboardError(f"{what}: does not fit in {max_lines} lines of {SAFE_W}px at {sizes[-1]}px; shorten it")

    def _metrics(self, lines: list[str], fs: int, what: str):
        d = self.ImageDraw.Draw(self.Image.new("L", (1, 1)))
        asc = desc = 1
        for ln in lines:
            f, di = self.pick(ln, fs, what)
            l, t, r, b = d.textbbox((0, 0), ln, font=f, anchor="ls", stroke_width=self.stroke(fs), **self.kw(di))
            asc, desc = max(asc, -t), max(desc, b)
        gap = int(fs * 0.12)
        return asc, desc, asc + desc + gap, gap

    def layer(self, blocks: list[tuple[list[str], int]], style: str, what: str,
              reveal: int | None = None, centre_y: int = CAP_CY, top_min: int = CAP_TOP,
              bottom_max: int = CAP_BOTTOM, scrim: bool = True, band_alpha: int = BAND_ALPHA):
        """Full-frame RGBA layer: text blocks (lines, size) stacked and centred on centre_y.
        reveal = number of words of the first block to show (word pops); layout never moves.
        band_alpha only matters for style "band" (default BAND_ALPHA; 255 for "band": "solid")."""
        geo = []
        total = 0
        for k, (lines, fs) in enumerate(blocks):
            asc, desc, pitch, gap = self._metrics(lines, fs, what)
            h = len(lines) * pitch - gap
            geo.append((asc, pitch, h))
            total += h + (28 if k else 0)
        top = max(top_min, min(centre_y - total // 2, bottom_max - total))
        if top + total > bottom_max:
            raise StoryboardError(f"{what}: the caption block is {total}px tall; it does not fit between "
                                  f"y={top_min} and y={bottom_max}; shorten it")
        img = self.Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if style == "band":
            band = self.Image.new("RGBA", (W, total + 72), (0, 0, 0, band_alpha))
            img.alpha_composite(band, (0, top - 36))
        elif scrim:  # light top scrim so white text reads on bright footage
            grad = self.Image.linear_gradient("L").resize((1, 1000)).point(lambda v: int((255 - v) * 0.42))
            shade = self.Image.new("RGBA", (W, 1000), (0, 0, 0, 0))
            shade.putalpha(grad.resize((W, 1000)))
            img.alpha_composite(shade, (0, 0))
        text_l = self.Image.new("RGBA", (W, H), (255, 255, 255, 0))
        shadow = self.Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dt_, ds = self.ImageDraw.Draw(text_l), self.ImageDraw.Draw(shadow)
        y = top
        budget = reveal
        for k, (lines, fs) in enumerate(blocks):
            asc, pitch, h = geo[k]
            sw = self.stroke(fs)
            for li, ln in enumerate(lines):
                show = ln
                if k == 0 and budget is not None:
                    ws = ln.split(" ")
                    show = " ".join(ws[:max(0, budget)])
                    budget -= len(ws)
                if show:
                    f, di = self.pick(show, fs, what)
                    base = (CX, y + asc + li * pitch)
                    ds.text((base[0], base[1] + 5), show, font=f, fill=(0, 0, 0, 150), anchor="ms",
                            stroke_width=sw, stroke_fill=(0, 0, 0, 150), **self.kw(di))
                    dt_.text(base, show, font=f, fill=(255, 255, 255, 255), anchor="ms",
                             stroke_width=sw, stroke_fill=(0, 0, 0, 255), **self.kw(di))
            y += h + 28
        img.alpha_composite(shadow.filter(self.ImageFilter.GaussianBlur(4)))
        img.alpha_composite(text_l)
        return img


# --------------------------------------------------------------------------- video

def base_chain(crop, push: float, n: int) -> str:
    x0, y0, x1, y1 = crop
    sw, sh = (W * SS, H * SS) if push > 0 else (W, H)
    c = (f"setpts=PTS-STARTPTS,fps={FPS},"
         f"crop=w=trunc(iw*{x1 - x0:.5f}/2)*2:h=trunc(ih*{y1 - y0:.5f}/2)*2:x=iw*{x0:.5f}:y=ih*{y0:.5f},"
         f"scale={sw}:{sh}:force_original_aspect_ratio=increase:flags=lanczos,crop={sw}:{sh},setsar=1")
    if push > 0:  # gentle push-in over the whole shot, from the centre
        c += (f",zoompan=z='1+{push:.4f}*on/{n}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2'"
              f":d=1:s={W}x{H}:fps={FPS}")
    return c


def asset_input(asset: dict, path: pathlib.Path, start: float, dur: float) -> list[str]:
    if asset["type"] == "video":
        return ["-ss", f"{start:.3f}", "-t", f"{dur + 1:.3f}", "-i", str(path)]
    return ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur + 1:.3f}", "-i", str(path)]


def caption_stages(caps: list[dict], style: str, te: TextEngine, work: pathlib.Path, tag: str,
                   band_alpha: int = BAND_ALPHA) -> list[tuple]:
    """(png, t0, t1) overlays for one shot. Word pops: one PNG per revealed word, same layout."""
    stages = []
    for ci, c in enumerate(caps):
        what = f"shot {tag} caption {ci + 1}"
        fs, lines = te.fit(c["text"], CAPTION_SIZES, CAPTION_MAX_LINES, what)
        c["fs"], c["lines"] = fs, lines
        n = sum(len(ln.split(" ")) for ln in lines)
        if c["pop"] == "words":
            for k in range(1, n + 1):
                t0 = c["at"] + (k - 1) * POP_STEP
                t1 = c["at"] + k * POP_STEP if k < n else c["until"]
                png = work / f"cap-{tag}-{ci}-{k}.png"
                te.layer([(lines, fs)], style, what, reveal=k, band_alpha=band_alpha).save(png)
                stages.append((png, t0, t1))
        else:
            png = work / f"cap-{tag}-{ci}.png"
            te.layer([(lines, fs)], style, what, band_alpha=band_alpha).save(png)
            stages.append((png, c["at"], c["until"]))
    return stages


def render_shot(i: int, shot: dict, asset: dict, path: pathlib.Path, te: TextEngine,
                work: pathlib.Path) -> tuple[pathlib.Path, int]:
    n = max(2, round(shot["duration"] * FPS))
    if asset["type"] == "video":
        have = asset["fetched"]["duration_s"]
        if shot["start"] + n / FPS > have - 0.05:
            raise StoryboardError(f"shots[{i}]: start {shot['start']}s + {n / FPS:.2f}s runs past the end of "
                                  f"{asset['name']} ({have}s)")
    stages = caption_stages(shot["captions"], shot["style"], te, work, str(i), shot["band_alpha"])
    inputs = asset_input(asset, path, shot["start"], shot["duration"])
    parts = [f"[0:v]{base_chain(shot['crop'], shot['push_in'], n)}[b]"]
    cur = "b"
    for k, (png, t0, t1) in enumerate(stages):
        inputs += ["-i", str(png)]
        parts.append(f"[{cur}][{k + 1}:v]overlay=0:0:enable='gte(t,{t0:.3f})*lt(t,{t1:.3f})'[o{k}]")
        cur = f"o{k}"
    parts.append(f"[{cur}]format=yuv420p[out]")
    clip = work / f"clip-{i}.mp4"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + inputs +
        ["-filter_complex", ";".join(parts), "-map", "[out]", "-frames:v", str(n), "-r", str(FPS), "-an",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", str(clip)])
    return clip, n


def render_end_card(end: dict, last_clip: pathlib.Path, te: TextEngine, work: pathlib.Path) -> tuple[pathlib.Path, int]:
    """Full-bleed end card: the last shot's final frame, blurred and darkened, with the app name and
    the subscription line (no empty dark frame)."""
    n = max(2, round(end["duration"] * FPS))
    still = work / "end-bg.png"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-sseof", "-0.1", "-i", str(last_clip),
         "-frames:v", "1", "-update", "1", str(still)])
    blocks = []
    name_fs, name_lines = te.fit(end["app_name"], (104, 96, 88), 1, "end_card.app_name")
    blocks.append((name_lines, name_fs))
    st_fs, st_lines = te.fit(end["store_line"], (56, 52, 48), 2, "end_card.store_line")
    blocks.append((st_lines, st_fs))
    if end["url_line"]:
        u_fs, u_lines = te.fit(end["url_line"], (46, 42), 1, "end_card.url_line")
        blocks.append((u_lines, u_fs))
    png = work / "end-text.png"
    te.layer(blocks, "outline", "end card", centre_y=860, top_min=SAFE_T, bottom_max=H - SAFE_B,
             scrim=False).save(png)
    clip = work / "clip-end.mp4"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-loop", "1", "-framerate", str(FPS), "-t", f"{n / FPS + 1:.3f}", "-i", str(still),
         "-loop", "1", "-framerate", str(FPS), "-t", f"{n / FPS + 1:.3f}", "-i", str(png),
         "-filter_complex",
         "[0:v]gblur=sigma=30,eq=brightness=-0.2:saturation=0.75[bg];"
         "[1:v]format=rgba,fade=t=in:st=0:d=0.35:alpha=1[t];[bg][t]overlay=0:0,format=yuv420p[out]",
         "-map", "[out]", "-frames:v", str(n), "-r", str(FPS), "-an",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", str(clip)])
    return clip, n


def sound_bed(src: pathlib.Path, start: float, total: float, work: pathlib.Path) -> tuple[pathlib.Path, dict]:
    """Trim + fades, then two-pass EBU R128 loudnorm to -14 LUFS / -1.5 dBTP."""
    raw = work / "bed-raw.wav"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{start:.3f}", "-i", str(src),
         "-t", f"{total:.4f}", "-vn",
         "-af", f"aformat=sample_rates=44100:channel_layouts=stereo,afade=t=in:d=0.5,"
                f"afade=t=out:st={max(0.0, total - 1.2):.3f}:d=1.2,apad=whole_dur={total:.4f}",
         "-ar", "44100", "-ac", "2", str(raw)])
    ln = f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA={TARGET_LRA}"
    p = run(["ffmpeg", "-hide_banner", "-nostats", "-y", "-i", str(raw), "-af", ln + ":print_format=json",
             "-f", "null", "-"])
    m = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", p.stderr, re.DOTALL)
    if not m:
        raise RuntimeError("loudnorm pass 1 printed no measurement")
    meas = json.loads(m[-1])
    out = work / "bed.wav"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw), "-af",
         f"{ln}:measured_I={meas['input_i']}:measured_TP={meas['input_tp']}:measured_LRA={meas['input_lra']}"
         f":measured_thresh={meas['input_thresh']}:offset={meas['target_offset']}:linear=true,"
         "aresample=44100", "-ar", "44100", "-ac", "2", str(out)])
    return out, {"source_integrated_lufs": float(meas["input_i"]), "source_true_peak_dbtp": float(meas["input_tp"])}


def measure_lufs(path: pathlib.Path) -> float:
    p = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-map", "0:a", "-af", "ebur128=framelog=quiet",
             "-f", "null", "-"])
    m = re.findall(r"I:\s+(-?[0-9.]+|-inf)\s+LUFS", p.stderr)
    if not m or m[-1] == "-inf":
        raise RuntimeError("could not measure the output loudness")
    return float(m[-1])


def assemble(clips: list[tuple[pathlib.Path, int]], bed: pathlib.Path, out: pathlib.Path) -> tuple[float, int, int]:
    total = sum(n for _, n in clips) / FPS
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    for c, _ in clips:
        cmd += ["-i", str(c)]
    cmd += ["-i", str(bed)]
    fc = [f"[{k}:v]settb=AVTB,fps={FPS},format=yuv420p[s{k}]" for k in range(len(clips))]
    fc.append("".join(f"[s{k}]" for k in range(len(clips))) + f"concat=n={len(clips)}:v=1:a=0[v]")
    fc.append(f"[{len(clips)}:a]atrim=0:{total:.4f},asetpts=PTS-STARTPTS[a]")
    akbps = 128
    maxrate = max(1500, min(8000, int(BUDGET_BYTES * 8 / total / 1000) - akbps))
    crf = 20
    for _ in range(4):
        run(cmd + ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]",
                   "-c:v", "libx264", "-preset", "slow", "-profile:v", "high", "-crf", str(crf),
                   "-maxrate", f"{maxrate}k", "-bufsize", f"{2 * maxrate}k", "-pix_fmt", "yuv420p",
                   "-r", str(FPS), "-g", str(2 * FPS), "-c:a", "aac", "-b:a", f"{akbps}k", "-ar", "44100",
                   "-t", f"{total:.4f}", "-movflags", "+faststart", str(out)])
        size = out.stat().st_size
        if size < MAX_BYTES:
            return total, size, crf
        log(f"  {size} bytes is over the limit; re-encoding smaller")
        crf += 3
        maxrate = max(800, int(maxrate * 0.7))
    raise RuntimeError(f"could not get the video under {MAX_BYTES} bytes")


def verify(path: pathlib.Path, total: float) -> dict:
    info = probe(path)
    v = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    a = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    if not v or not a:
        raise RuntimeError("output needs one video and one audio stream")
    v, a = v[0], a[0]
    if (v.get("width"), v.get("height")) != (W, H) or v.get("r_frame_rate") != f"{FPS}/1":
        raise RuntimeError(f"output is {v.get('width')}x{v.get('height')} @ {v.get('r_frame_rate')}, "
                           f"expected {W}x{H} @ {FPS}/1")
    if v.get("codec_name") != "h264" or a.get("codec_name") != "aac":
        raise RuntimeError(f"output codecs {v.get('codec_name')}/{a.get('codec_name')}, expected h264/aac")
    dur = float(info.get("format", {}).get("duration", 0))
    if abs(dur - total) > 0.25:
        raise RuntimeError(f"output duration {dur:.2f}s, expected {total:.2f}s")
    return {"width": W, "height": H, "fps": FPS, "duration_s": round(dur, 3), "video_codec": "h264",
            "audio_codec": "aac"}


def write_video_sheet(mp4: pathlib.Path, frames: list[int], end_n: int, out: pathlib.Path) -> None:
    here = str(pathlib.Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import contact_sheet  # noqa: E402  (repo file next to this one)
    contact_sheet.write_contact_sheet(mp4, [n / FPS for n in frames], out, xfade=0.0, end_card=end_n / FPS)
    if not out.is_file() or out.stat().st_size == 0:
        raise RuntimeError(f"contact sheet missing after render: {out.name}")


# --------------------------------------------------------------------------- carousel

def slide_base(asset: dict, path: pathlib.Path, at: float, crop, out: pathlib.Path,
               fit: str = "cover", pad_colour: str | None = None) -> dict | None:
    """Base image of one slide. "cover" (default): full-bleed, exactly as before; returns None.
    "pad": crop only in ffmpeg, then contain + solid background in Pillow; returns the layout record."""
    x0, y0, x1, y1 = crop
    vf = f"crop=w=trunc(iw*{x1 - x0:.5f}/2)*2:h=trunc(ih*{y1 - y0:.5f}/2)*2:x=iw*{x0:.5f}:y=ih*{y0:.5f},"
    if fit == "pad":
        vf += "setsar=1,format=rgb24"
    else:
        vf += (f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},setsar=1,"
               "format=rgb24")
    pre = ["-ss", f"{at:.3f}"] if asset["type"] == "video" else []
    if asset["type"] == "video" and at > asset["fetched"]["duration_s"] - 0.05:
        raise StoryboardError(f"frame time {at}s is past the end of {asset['name']}")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + pre + ["-i", str(path), "-frames:v", "1",
                                                                        "-vf", vf, "-update", "1", str(out)])
    if fit != "pad":
        return None
    from PIL import Image
    with Image.open(out) as src:
        im = src.convert("RGB")
    cw, ch = im.size
    s, w, h, x, y = pad_geometry(cw, ch)
    colour = pad_colour or edge_colour(im)
    if (w, h) != (cw, ch):
        im = im.resize((w, h), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (W, H), tuple(int(colour[k:k + 2], 16) for k in (1, 3, 5)))
    canvas.paste(im, (x, y))
    canvas.save(out, format="PNG")
    return {"crop_px": [cw, ch], "scale": round(s, 4), "box": [x, y, w, h], "colour": colour,
            "colour_from": "storyboard" if pad_colour else "crop bottom edge (median)"}


def write_carousel_sheet(slides: list[pathlib.Path], out: pathlib.Path, te: TextEngine) -> None:
    from PIL import Image, ImageDraw
    cw, ch, pad = 540, 960, 16
    cols = 2 if len(slides) <= 2 else 5
    rows = (len(slides) + cols - 1) // cols
    sheet = Image.new("RGB", (pad + cols * (cw + pad), pad + rows * (ch + pad)), (17, 17, 17))
    d = ImageDraw.Draw(sheet)
    lab = te.font(te.latin[0], 28)
    for k, p in enumerate(slides):
        im = Image.open(p).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
        x, y = pad + (k % cols) * (cw + pad), pad + (k // cols) * (ch + pad)
        sheet.paste(im, (x, y))
        d.rectangle((x, y, x + cw, y + 44), fill=(0, 0, 0))
        d.text((x + 12, y + 8), f"slide {k + 1}", font=lab, fill=(255, 255, 0))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, format="PNG")
    if not out.is_file() or out.stat().st_size == 0:
        raise RuntimeError(f"contact sheet missing after render: {out.name}")


# --------------------------------------------------------------------------- sound design (optional)

def sound_design_prepare(spec: dict, bed_path: pathlib.Path, cache: pathlib.Path) -> tuple[dict, dict]:
    """Before any shot is rendered: analyse the bed (tempo, beats, energy, start), snap cuts to beats (this
    changes shot durations and captions in spec), plan the effects and download their files.
    Returns (record for report3.json / the render record, {library id: local file})."""
    sdm = sound_design_module()
    sdm.require_libs()
    sd = spec["sound_design"]
    lib = sd["library"]
    shots = spec["shots"]
    end_n = max(2, round(spec["end"]["duration"] * FPS))
    frames = [max(2, round(s["duration"] * FPS)) for s in shots]
    total = (sum(frames) + end_n) / FPS
    margin = sdm.SNAP_TOL * len(shots) if sd["snap"] else 0.0
    bed = sdm.analyze_bed(bed_path, spec["sound"]["start"], total + margin)
    snaps = []
    if sd["snap"]:
        bounds = sdm.bounds_of(frames, FPS)
        min_d = [sdm.shot_min_duration(s, sd["counters"].get(i)) for i, s in enumerate(shots)]
        max_d = []
        for s in shots:
            a = spec["assets"][s["asset"]]
            m = 6.0
            if a["type"] == "video":
                m = min(m, a["fetched"]["duration_s"] - 0.05 - s["start"] - 1.0 / FPS)
            max_d.append(m)
        k = sd["payoff_shot"] if sd["payoff_shot"] is not None else len(shots) - 1
        new, snaps = sdm.snap_cuts(bounds, bed["beats_s"], bed["downbeats_s"], k if k > 0 else None,
                                   min_d, max_d, FPS)
        for i, s in enumerate(shots):
            nd = round(new[i + 1] - new[i], 4)
            if abs(nd - s["duration"]) > 1e-6:
                sdm.adjust_captions(s["captions"], s["duration"], nd)
                s["duration"] = nd
        frames = [max(2, round(s["duration"] * FPS)) for s in shots]
        total = (sum(frames) + end_n) / FPS
        if not 6.0 <= total <= 60.0:
            raise StoryboardError(f"after snapping to beats the video is {total:.1f}s (must be 6-60 s)")
        spec["total"] = total
        bed["beats_s"] = [b for b in bed["beats_s"] if b <= total]
        bed["downbeats_s"] = [b for b in bed["downbeats_s"] if b <= total]
        bed["energy_db_per_s"] = bed["energy_db_per_s"][:int(math.ceil(total))]
    bounds = sdm.bounds_of(frames, FPS)
    events = list(sd["manual"])
    if sd["auto"]:
        events += sdm.plan_auto(spec["app"], shots, bounds, end_n / FPS, sd["payoff_shot"], sd["counters"], lib)
    kept, dropped = sdm.thin(events, total)
    files, paths = {}, {}
    for e in kept:
        used, note = sdm.resolve(lib, e["id"])
        if used["id"] in paths:
            continue
        f = fetch_asset({"url": used["url"], "type": "audio", "source": None}, cache)
        if used.get("sha256") and used["sha256"] != f["sha256"]:
            raise RuntimeError(f"sfx {used['id']}: {used['url']} changed (sha256 {f['sha256']}, pinned "
                               f"{used['sha256']}); check the file and update sfx_library.json")
        paths[used["id"]] = f["path"]
        files[used["id"]] = {"title": used["title"], "author": used["author"], "url": used["url"],
                             "page_url": used["page_url"], "licence_url": used["licence_url"],
                             "licence": sdm.SFX_SOURCES[used["source"]]["name"], "sha256": f["sha256"],
                             "pinned": bool(used.get("sha256")), "duration_s": f.get("duration_s")}
        log(f"  sfx {used['id']}: {used['url']} ({f['bytes']} bytes)" + (f" [{note}]" if note else ""))
    rec = {"library": "sfx_library.json", "auto_sfx": sd["auto"], "snap_cuts_to_beats": sd["snap"],
           "loop": sd["loop"], "payoff_shot": sd["payoff_shot"] if sd["payoff_shot"] is not None else len(shots) - 1,
           "bed": bed, "snaps": snaps, "cuts_s": [round(b, 3) for b in bounds[1:]],
           "planned": kept, "dropped": dropped, "files": files}
    return rec, paths


def sound_design_mix(spec: dict, rec: dict, sfx_paths: dict, bed_path: pathlib.Path, frames: list[int],
                     total: float, work: pathlib.Path) -> tuple[pathlib.Path, dict]:
    sdm = sound_design_module()
    if abs(sdm.bounds_of(frames[:-1], FPS)[-1] - (rec["cuts_s"][-1] if rec["cuts_s"] else 0)) > 1e-3:
        raise RuntimeError("internal: rendered shot lengths differ from the sound-design plan")
    wav, mrec = sdm.mix(bed_path, rec["bed"]["start_s"], total, rec["planned"], sfx_paths,
                        spec["sound_design"]["library"], spec["sound_design"]["loop"], work)
    rec["mix"] = mrec
    return wav, {"source_integrated_lufs": mrec["bed_loudnorm"]["input_i"],
                 "source_true_peak_dbtp": mrec["bed_loudnorm"]["input_tp"]}


# --------------------------------------------------------------------------- per storyboard

def render_storyboard(sb_path: pathlib.Path, repo: pathlib.Path, work_root: pathlib.Path, force: bool,
                      branch: str, posters: pathlib.Path) -> dict:
    raw = sb_path.read_bytes()
    sb_sha = hashlib.sha256(raw).hexdigest()
    try:
        sb = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise StoryboardError(f"not valid UTF-8 JSON: {exc}")
    spec = validate(sb, sb_path, repo)
    app, sid, kind = spec["app"], spec["id"], spec["kind"]
    media = repo / "media" / app
    meta_path = media / f"{sid}.json"
    sheet_name = f"{app}-{sid}.contact.png"
    result = {"app": app, "id": sid, "kind": kind, "storyboard": sb_path.relative_to(repo).as_posix(),
              "contact_sheet": sheet_name}
    if kind == "video":
        mp4, jpg = media / f"{sid}.mp4", media / f"{sid}.jpg"
        outputs = [mp4, jpg]
        result.update(video=f"media/{app}/{sid}.mp4", poster=f"media/{app}/{sid}.jpg")
    else:
        sdir = media / sid
        outputs = [sdir / f"slide-{k + 1:02d}.jpg" for k in range(len(spec["slides"]))]
        result.update(slides=[p.relative_to(repo).as_posix() for p in outputs], poster=result_poster(outputs[0], repo))

    te = None
    if not force and meta_path.exists() and all(p.exists() for p in outputs):
        try:
            old = json.loads(meta_path.read_text(encoding="utf-8"))
            cached = old.get("storyboard_sha256") == sb_sha and old.get("renderer_version") == RENDERER3_VERSION
        except (ValueError, OSError):
            cached = False
        if cached:  # still write this run's contact sheet: every review looks
            if kind == "video":
                shot_s = [s["duration"] for s in spec["shots"]]
                if spec.get("sound_design") is not None and old.get("shots"):  # cuts may have been snapped
                    shot_s = [s["duration_s"] for s in old["shots"]]
                write_video_sheet(mp4, [max(2, round(d * FPS)) for d in shot_s],
                                  max(2, round(spec["end"]["duration"] * FPS)), posters / sheet_name)
                result.update(size_bytes=mp4.stat().st_size, duration_s=old.get("output", {}).get("duration_s"))
            else:
                te = TextEngine(False, spec["arabic_font"])
                write_carousel_sheet(outputs, posters / sheet_name, te)
            result["status"] = "unchanged"
            return result

    te = TextEngine(spec["rtl"], spec["arabic_font"])
    work = work_root / f"{app}-{sid}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    cache = work_root / "_cache3"
    cache.mkdir(exist_ok=True)

    # 1. Every asset first: a stock URL that cannot be fetched fails here, before any encode.
    for a in spec["assets"].values():
        a["fetched"] = fetch_asset(a, cache)
        log(f"  asset {a['name']}: {a['source']} {a['url']} ({a['fetched']['bytes']} bytes)")
    asset_rec = [{"name": a["name"], "type": a["type"], "source": a["source"], "title": a["title"],
                  "author": a["author"], "url": a["url"], "page_url": a["page_url"],
                  "licence": a["licence"], "licence_url": a["licence_url"], "sha256": a["fetched"]["sha256"],
                  "width": a["fetched"].get("width"), "height": a["fetched"].get("height"),
                  "duration_s": a["fetched"].get("duration_s")} for a in spec["assets"].values()]
    meta = {"app": app, "id": sid, "kind": kind, "lang": spec["lang"], "format": spec["format"],
            "storyboard": result["storyboard"], "storyboard_sha256": sb_sha,
            "renderer": "render3.py", "renderer_version": RENDERER3_VERSION,
            "rendered_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "rendered_from_branch": branch, "assets": asset_rec, "post_caption": spec["post_caption"],
            "contact_sheet": sheet_name, "_tracking": sb.get("_tracking")}

    if kind == "video":
        sound = dict(spec["sound"])
        sfetch = fetch_asset({**sound, "type": "audio"}, cache)
        log(f"  sound: {sound['url']} ({sfetch['bytes']} bytes)")
        sd_rec = None
        if spec.get("sound_design") is not None:
            sd_rec, sfx_paths = sound_design_prepare(spec, sfetch["path"], cache)
            sound["start"] = sd_rec["bed"]["start_s"]
        clips = []
        for i, shot in enumerate(spec["shots"]):
            a = spec["assets"][shot["asset"]]
            log(f"  shot {i + 1}/{len(spec['shots'])}: {a['name']} {shot['duration']}s")
            clips.append(render_shot(i, shot, a, a["fetched"]["path"], te, work))
        clips.append(render_end_card(spec["end"], clips[-1][0], te, work))
        total = sum(n for _, n in clips) / FPS
        if sd_rec is None:
            bed, bed_meas = sound_bed(sfetch["path"], sound["start"], total, work)
        else:
            bed, bed_meas = sound_design_mix(spec, sd_rec, sfx_paths, sfetch["path"], [n for _, n in clips],
                                             total, work)
        out = work / "out.mp4"
        total, size, crf = assemble(clips, bed, out)
        output = verify(out, total)
        lufs = measure_lufs(out)
        if abs(lufs - TARGET_LUFS) > LUFS_TOL:
            raise RuntimeError(f"sound measured {lufs:.1f} LUFS, target {TARGET_LUFS} +/- {LUFS_TOL}")
        if sd_rec is not None:
            sdm = sound_design_module()
            checks = sdm.measure(out)
            sd_rec["checks"] = checks
            bad = sdm.refusals(checks)
            if bad:
                raise RuntimeError("SOUND CHECK refused the render: " + "; ".join(bad))
        poster = work / "poster.jpg"
        t_poster = max(0.3, clips[0][1] / FPS - 0.2)
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t_poster:.3f}", "-i", str(out),
             "-frames:v", "1", "-q:v", "3", str(poster)])
        media.mkdir(parents=True, exist_ok=True)
        shutil.move(str(out), mp4)
        shutil.move(str(poster), jpg)
        write_video_sheet(mp4, [n for _, n in clips[:-1]], clips[-1][1], posters / sheet_name)
        output.update(size_bytes=size, crf=crf, integrated_lufs=round(lufs, 1))
        meta.update(output=output,
                    sound={k: sound[k] for k in ("source", "title", "author", "url", "page_url", "licence_url",
                                                 "start")} | {"sha256": sfetch["sha256"], **bed_meas,
                                                              "target_lufs": TARGET_LUFS},
                    shots=[{"asset": s["asset"], "duration_s": s["duration"], "start_s": s["start"],
                            "crop": list(s["crop"]), "push_in": s["push_in"], "caption_style": s["style"],
                            **({"band": "solid"} if s["band_alpha"] == BAND_SOLID_ALPHA else {}),
                            "captions": [{"text": c["text"], "at": c["at"], "until": c["until"], "pop": c["pop"],
                                          "px": c.get("fs"), "lines": c.get("lines")} for c in s["captions"]]}
                           for s in spec["shots"]],
                    end_card={k: spec["end"][k] for k in ("app_name", "store_line", "url_line", "duration")},
                    site_url=f"{SITE_BASE}/media/{app}/{sid}.mp4")
        result.update(size_bytes=size, duration_s=output["duration_s"], lufs=round(lufs, 1))
        if sd_rec is not None:  # only sound-design storyboards get the key (legacy records are unchanged)
            meta["sound_design"] = sd_rec
            result["sound_design"] = sd_rec
    else:
        sdir = media / sid
        if sdir.exists():
            shutil.rmtree(sdir)
        sdir.mkdir(parents=True)
        rec = []
        for k, s in enumerate(spec["slides"]):
            a = spec["assets"][s["asset"]]
            base = work / f"slide-base-{k}.png"
            pad_rec = slide_base(a, a["fetched"]["path"], s["at"], s["crop"], base, s["fit"], s["pad_colour"])
            what = f"slides[{k}]"
            fs, lines = te.fit(s["text"], TITLE_SIZES, CAPTION_MAX_LINES, what + ".text")
            blocks = [(lines, fs)]
            sub_rec = None
            if s["sub"]:
                sfs, slines = te.fit(s["sub"], SUB_SIZES, 2, what + ".sub")
                blocks.append((slines, sfs))
                sub_rec = {"px": sfs, "lines": slines}
            from PIL import Image
            img = Image.open(base).convert("RGBA")
            img.alpha_composite(te.layer(blocks, s["style"], what, bottom_max=1000, band_alpha=s["band_alpha"]))
            img.convert("RGB").save(outputs[k], format="JPEG", quality=92, subsampling=0, optimize=True)
            rec.append({"slide": outputs[k].name, "asset": s["asset"], "at_s": s["at"], "crop": list(s["crop"]),
                        "caption_style": s["style"], "text": s["text"], "sub": s["sub"],
                        "px": fs, "lines": lines, "sub_layout": sub_rec,
                        **({"band": "solid"} if s["band_alpha"] == BAND_SOLID_ALPHA else {}),
                        **({"fit": "pad", "pad": pad_rec} if pad_rec else {})})
        write_carousel_sheet(outputs, posters / sheet_name, te)
        meta.update(variant=spec["variant"], slides=rec)
        result["size_bytes"] = sum(p.stat().st_size for p in outputs)
    meta["fonts"] = te.used
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)
    result["status"] = "rendered"
    return result


def result_poster(first_slide: pathlib.Path, repo: pathlib.Path) -> str:
    return first_slide.relative_to(repo).as_posix()


# --------------------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--branch", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", default="")
    args = ap.parse_args()

    repo = pathlib.Path(args.repo).resolve()
    work_root = pathlib.Path(args.work).resolve() / "r3"
    report = pathlib.Path(args.report).resolve()
    for p in (work_root, report):
        p.mkdir(parents=True, exist_ok=True)
    if not SAFE_PATH.match(str(work_root)):
        log(f"work directory path must match {SAFE_PATH.pattern} (it is used inside ffmpeg filters)")
        return 2
    if args.only and not SLUG.match(args.only):
        log("--only must be a storyboard id slug")
        return 2
    content = repo / "content"
    boards = sorted(content.rglob("storyboard3.json")) if content.is_dir() else []
    log(f"render3 v{RENDERER3_VERSION}: {len(boards)} storyboard3 file(s)")
    posters = report / "posters"
    posters.mkdir(exist_ok=True)

    results, seen = [], {}
    for sb_path in boards:
        rel = sb_path.relative_to(repo).as_posix()
        log(f"- {rel}")
        try:
            try:
                peek = json.loads(sb_path.read_text(encoding="utf-8"))
                key = (peek.get("app"), peek.get("id")) if isinstance(peek, dict) else None
            except (ValueError, UnicodeDecodeError):
                peek, key = None, None
            if args.only and (not key or key[1] != args.only):
                continue
            if key and key in seen:
                raise StoryboardError(f"duplicate app/id {key[0]}/{key[1]} (also in {seen[key]})")
            if key:
                seen[key] = rel
            # An id already used by a schema-1 storyboard would overwrite its media.
            if key and all(isinstance(k, str) and SLUG.match(k) for k in key) \
                    and (content / key[0] / key[1] / "storyboard.json").exists():
                raise StoryboardError(f"id {key[1]} is also a schema-1 storyboard; pick a new id")
            reason = hold_reason(peek)
            if reason:
                try:
                    validate(peek, sb_path, repo)
                    check = "ok"
                except Exception as exc:
                    check = f"would be invalid: {exc}"
                results.append({"storyboard": rel, "status": "held", "hold": reason, "schema_check": check})
                log(f"  HELD (not rendered): {reason} [schema check: {check}]")
                continue
            r = render_storyboard(sb_path, repo, work_root, args.force, args.branch, posters)
            log(f"  {r['status']}: {r.get('video') or r.get('slides', [''])[0]} ({r.get('size_bytes', 0)} bytes)")
        except StoryboardError as exc:
            r = {"storyboard": rel, "status": "invalid", "error": str(exc)}
            log(f"  INVALID: {exc}")
        except Exception as exc:  # keep rendering the others; the run still fails at the end
            r = {"storyboard": rel, "status": "failed", "error": str(exc)[-1500:]}
            log(f"  FAILED: {exc}")
        results.append(r)

    rows = []
    for r in results:
        if r["status"] in ("rendered", "unchanged"):
            src = repo / r["poster"]
            if src.exists():
                shutil.copyfile(src, posters / f"{r['app']}-{r['id']}.jpg")
            main_file = r.get("video") or (r.get("slides") or [""])[0]
            raw = f"https://raw.githubusercontent.com/{REPO_SLUG}/{args.branch}/{main_file}" if args.branch else ""
            extra = f"{r.get('duration_s')} s, {r.get('lufs')} LUFS" if r["kind"] == "video" else \
                f"{len(r.get('slides', []))} slides"
            rows.append(f"| {r['status']} | {r['kind']} | `{r['storyboard']}` | {extra} | "
                        f"{r.get('size_bytes', 0) / 1048576:.2f} MB | [poster](posters/{r['app']}-{r['id']}.jpg) · "
                        f"[contact sheet](posters/{r['contact_sheet']}) | {raw} |")
        elif r["status"] == "held":
            rows.append(f"| held | | `{r['storyboard']}` | | | {r['hold'].replace('|', '/')[:300]} | |")
        else:
            rows.append(f"| **{r['status']}** | | `{r['storyboard']}` | | | "
                        f"{r.get('error', '').replace('|', '/')[:300]} | |")
    ok = all(r["status"] in ("rendered", "unchanged", "held") for r in results)
    body = ["## render3 (full-bleed shorts and photo carousels)", "",
            f"- Storyboards: {len(results)}; rendered {sum(r['status'] == 'rendered' for r in results)}, "
            f"unchanged {sum(r['status'] == 'unchanged' for r in results)}, "
            f"held {sum(r['status'] == 'held' for r in results)}, "
            f"invalid/failed {sum(r['status'] in ('invalid', 'failed') for r in results)}",
            f"- Result: {'success' if ok else 'failure'}",
            "- Review every contact sheet (content/README-renderer3.md, section Review) before anything is posted.", "",
            "| Status | Kind | Storyboard | Length | Size | Review images | Branch URL |",
            "|---|---|---|---|---|---|---|"] + rows + [""]
    (report / "body3.md").write_text("\n".join(body), encoding="utf-8")
    (report / "report3.json").write_text(json.dumps({"renderer_version": RENDERER3_VERSION, "ok": ok,
                                                     "results": results}, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
