#!/usr/bin/env python3
"""render-shorts: turn every content/**/storyboard.json into a short vertical video.

Output per storyboard (repo-relative):
  media/<app>/<id>.mp4   1080x1920, 30 fps, H.264 + AAC, under 8 MB
  media/<app>/<id>.jpg   poster frame (first shot, caption visible)
  media/<app>/<id>.json  render record: storyboard hash, sources, sizes, music credit
  <report>/posters/<app>-<id>.contact.png  contact sheet (hook frame at 0.3 s, middle of every
                         shot, end card), written by contact_sheet.py for every clip, cached or
                         not; a missing sheet is a render error (r3)

Layout (renderer 2 / r3): each shot is a split frame, a solid brand.bg caption band (top or
bottom of the safe area) plus an image area holding the cropped source with `contain`, so a
caption can never sit over UI. Captions: white bold, black outline, max 2 lines measured in
pixels, 96 -> 88 -> 80 px, never smaller. Hard cuts with a 0.25 s punch-in; shot 1 is blurred
for the first 1.2 s unless hook_visual is "sharp".

Unchanged storyboards (same storyboard sha256 and renderer version, files present)
are skipped, so re-runs do not add new binaries to git history. --force re-renders.

Stdlib only for left-to-right text. Needs ffmpeg, ffprobe (and fc-match, optional) on PATH.
Right-to-left (Arabic) storyboards additionally need Pillow built with libraqm (HarfBuzz +
FriBiDi): their captions and end-card text are shaped into transparent PNGs and composited
with ffmpeg overlay. Without raqm (and without drawtext text_shaping) they fail closed.
Storyboard format: content/README.md.

Still mode (r6): every content/<app>/<set id>/still-set.json with frame-*.json specs becomes
stills under media/<app>/stills/<set id>/ in the sizes it lists: PNG at 1290x2796 (appstore) and
1080x1350 (carousel), baseline JPEG at 1080x1920 (carousel916, TikTok photo carousel), plus a
contact sheet and JPEG previews in <report>/posters/. Needs Pillow with raqm. See
"still images" below and content/README.md.

Usage:
  python3 -I render.py --repo <repo root> --work <temp dir> --report <dir>
                       [--branch <name>] [--force] [--only <storyboard id>]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import textwrap
import time
import unicodedata
import urllib.parse
import urllib.request

# "2" = r3 layout (crop, caption band, outlined captions, cuts + punch-in, hook blur, contact
# sheets). Bumped from "1" so the cache re-renders every clip, Latin and right-to-left.
RENDERER_VERSION = "2"
# Extra cache-key salt for right-to-left storyboards ("2+rtl-raqm-1").
RTL_RENDER_SALT = "rtl-raqm-1"

W, H, FPS = 1080, 1920, 30
SS = 2                       # supersampling of the still before zoompan (smoother motion)
MAX_BYTES = 8 * 1024 * 1024  # hard limit per video
BUDGET_BYTES = int(7.2 * 1024 * 1024)  # what the bitrate is planned for

# Safe area for TikTok / Reels / Shorts UI: top tabs, right-hand buttons, bottom caption bar.
SAFE_L, SAFE_R, SAFE_T, SAFE_B = 60, 140, 220, 480
CX = (SAFE_L + (W - SAFE_R)) // 2  # horizontal centre of the safe area (500)

SAFE_W = W - SAFE_L - SAFE_R  # 880 px: caption lines and image area must fit this width

XFADE = 0.3                  # crossfade length when a storyboard asks for "transition": "xfade"
PUNCH_S, PUNCH_ZOOM = 0.25, 1.06   # every shot opens with a 0.25 s punch-in 1.00 -> 1.06, then holds

# Captions (r3): white bold, black outline + soft shadow, no box, max 2 lines measured in pixels.
CAPTION_SIZES = (96, 88, 80)  # tried in this order; never smaller than 80 px
CAPTION_MAX_LINES = 2
CAPTION_COLOR = "#ffffff"
CAPTION_BORDER = 6           # drawtext borderw / Pillow stroke_width, black
CAPTION_SHADOW_Y = 4         # shadow offset, black at 60%
CAPTION_LEADING = 1.2        # line pitch = font size * leading

# Caption bands (solid brand.bg) and the image area beside them, inside the safe area.
BANDS = {"top": (SAFE_T, 620), "bottom": (1000, H - SAFE_B)}  # y ranges: 220-620, 1000-1440
BAND_GAP = 30                # space between the band and the image area

# Shot 1 hook: image blurred for t < 1.2 s, then sharpened over 0.3 s (in 3 steps).
HOOK_BLUR = ["gblur=sigma=24:enable='lt(t,1.2)'",
             "gblur=sigma=8:enable='between(t,1.2,1.35)'",
             "gblur=sigma=2.5:enable='between(t,1.35,1.5)'"]

MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_MUSIC_BYTES = 15 * 1024 * 1024
SITE_BASE = "https://kokolabs-dev.github.io"
REPO_SLUG = "kokolabs-dev/kokolabs-dev.github.io"

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
SAFE_PATH = re.compile(r"^[A-Za-z0-9_./-]+$")
RTL = re.compile("[֐-ࣿיִ-﷿ﹰ-﻿]")

DEFAULT_BRAND = {
    "bg": "#1c1917",          # end card background, caption bands and image-area background
    "accent": "#c2410c",      # bar on the end card
    "caption_bg": "#111111",  # unused since renderer 2 (no caption box); accepted for old storyboards
    "text": "#ffffff",
    "muted": "#e7e5e4",
}

TOP_KEYS = {"schema", "app", "id", "lang", "brand", "shots", "end_card", "music", "notes", "transition"}
SHOT_KEYS = {"image", "duration", "text", "caption_band", "crop", "hook_visual", "notes"}
# Removed in renderer 2 (r3): over-image captions and Ken Burns drift. Refused with a clear message.
REMOVED_SHOT_KEYS = {"text_position", "zoom", "pan", "fit"}
END_KEYS = {"app_name", "store_line", "url_line", "duration"}
MUSIC_KEYS = {"path", "credit", "license", "source_url"}

# End-card truth guard (r5). Both apps need a subscription for new users (CleanStreak listing: "New users
# need a subscription to complete setup"; MishMish Play: "New accounts may require a MishMish Pro
# subscription"), so every end card names the subscription in the storyboard's language and never says
# free. A storyboard in a language missing here is refused: add its word before using the language.
END_CARD_SUBSCRIPTION_WORDS = {
    "en": ("subscription",),
    "fr": ("abonnement",),
    "ar": ("اشتراك",),  # also matches الاشتراك / باشتراك
}
END_CARD_FORBIDDEN = (
    re.compile(r"\bfree\b", re.IGNORECASE),
    re.compile("gratuit", re.IGNORECASE),  # gratuit, gratuite, gratuitement
    re.compile("مجان"),                    # مجاني, مجانا, مجانية
)


def _fold(text: str) -> str:
    """NFC, casefold, without combining marks (Arabic harakat, shadda) and tatweel, for word matching."""
    t = unicodedata.normalize("NFD", text)
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn" and ch != "ـ")
    return unicodedata.normalize("NFC", t).casefold()


def check_end_card_claims(lang, texts: list) -> None:
    """Refuse an end card that says free/gratuit/مجاني or lacks the subscription word for its language."""
    folded = _fold(" ".join(t for t in texts if isinstance(t, str)))
    for pat in END_CARD_FORBIDDEN:
        m = pat.search(folded)
        if m:
            raise StoryboardError(f'end_card must not say "{m.group(0)}": the apps need a subscription '
                                  "(never free / gratuit / مجاني)")
    primary = lang.split("-")[0].lower() if isinstance(lang, str) and lang else "en"
    words = END_CARD_SUBSCRIPTION_WORDS.get(primary)
    if words is None:
        raise StoryboardError(f"end_card: no subscription word known for lang {primary!r}; add it to "
                              "END_CARD_SUBSCRIPTION_WORDS in render.py")
    if not any(_fold(w) in folded for w in words):
        raise StoryboardError(f"end_card must mention the subscription in {primary!r} "
                              f"(one of {list(words)}), e.g. 'Appli avec abonnement - App Store et Google Play'")


def hold_reason(sb) -> str | None:
    """Reason a storyboard is held out of the render set ("_hold": "<reason>"), or None.
    Held storyboards are not rendered, get no contact sheet, are listed as "held" in the report and do
    not fail the run. The reason is required so a hold is never silent."""
    if not isinstance(sb, dict) or "_hold" not in sb:
        return None
    h = sb["_hold"]
    if not (isinstance(h, str) and h.strip()):
        raise StoryboardError('"_hold" must be a non-empty reason string')
    return h.strip()


class StoryboardError(Exception):
    """The storyboard is invalid; nothing was rendered for it."""


# --------------------------------------------------------------------------- helpers

def log(msg: str) -> None:
    print(msg, flush=True)


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed ({p.returncode}): {p.stderr[-2000:]}")
    return p.stdout


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def ffcolor(hex_color: str, alpha: float | None = None) -> str:
    c = "0x" + hex_color[1:].lower()
    return f"{c}@{alpha}" if alpha is not None else c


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


def wrap(text: str, width: int, max_lines: int, what: str) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        para = " ".join(para.split())
        if para:
            lines += textwrap.wrap(para, width=width, break_long_words=True, break_on_hyphens=False)
    if len(lines) > max_lines:
        raise StoryboardError(f"{what}: {len(lines)} lines after wrapping at {width} characters (max {max_lines}); shorten it")
    return lines


def point(v, name: str) -> tuple[float, float]:
    if not (isinstance(v, list) and len(v) == 2):
        raise StoryboardError(f"{name} must be [x, y] with values 0..1")
    return number(v[0], name + "[0]", 0, 1), number(v[1], name + "[1]", 0, 1)


def host_allowed(url: str) -> bool:
    p = urllib.parse.urlparse(url)
    if p.scheme != "https" or not p.hostname:
        return False
    h = p.hostname.lower()
    if re.fullmatch(r"is[0-9]+-ssl\.mzstatic\.com", h):  # public App Store screenshots
        return True
    if h == "kokolabs-dev.github.io":
        return True
    if h == "raw.githubusercontent.com" and p.path.startswith("/kokolabs-dev/"):
        return True
    return False


def is_store_screenshot(ref: str) -> bool:
    """True for App Store marketing screenshots (*.mzstatic.com): they carry a headline and a device
    frame, so they need a `crop` to the phone screen (r3)."""
    h = (urllib.parse.urlparse(ref).hostname or "").lower()
    return h == "mzstatic.com" or h.endswith(".mzstatic.com")


def shot_layout(has_text: bool, band: str) -> tuple[tuple[int, int] | None, tuple[int, int, int, int]]:
    """(caption band y range or None, image area x, y, w, h). The image area is the rest of the safe
    area beside the band, so the caption cannot cover the image by construction."""
    if not has_text:
        return None, (SAFE_L, SAFE_T, SAFE_W, H - SAFE_B - SAFE_T)
    b0, b1 = BANDS[band]
    if band == "top":
        y0, y1 = b1 + BAND_GAP, H - SAFE_B
    else:
        y0, y1 = SAFE_T, b0 - BAND_GAP
    return (b0, b1), (SAFE_L, y0, SAFE_W, (y1 - y0) // 2 * 2)


class FontMetrics:
    """Advance widths from a TrueType/OpenType font (cmap + hmtx), stdlib only, so the Latin path
    can measure caption lines in pixels without Pillow. Kerning is ignored (it only narrows text)."""

    def __init__(self, path: str):
        data = pathlib.Path(path).read_bytes()
        base = struct.unpack(">I", data[12:16])[0] if data[:4] == b"ttcf" else 0  # first face of a collection
        tables = {}
        for k in range(struct.unpack(">H", data[base + 4:base + 6])[0]):
            rec = base + 12 + 16 * k
            tables[data[rec:rec + 4].decode("latin-1")] = struct.unpack(">I", data[rec + 8:rec + 12])[0]
        self.d = data
        self.upem = self.u16(tables["head"] + 18)
        n_hm = self.u16(tables["hhea"] + 34)
        hmtx = tables["hmtx"]
        self.adv = [self.u16(hmtx + 4 * g) for g in range(n_hm)]
        self.sub, self.fmt = self._cmap(tables["cmap"])
        self._cache: dict = {}

    def u16(self, o: int) -> int:
        return struct.unpack(">H", self.d[o:o + 2])[0]

    def u32(self, o: int) -> int:
        return struct.unpack(">I", self.d[o:o + 4])[0]

    def _cmap(self, cmap: int) -> tuple[int, int]:
        best = None
        for k in range(self.u16(cmap + 2)):
            rec = cmap + 4 + 8 * k
            plat, enc, off = self.u16(rec), self.u16(rec + 2), self.u32(rec + 4)
            fmt = self.u16(cmap + off)
            rank = {(3, 10, 12): 0, (0, 4, 12): 1, (3, 1, 4): 2, (0, 3, 4): 3}.get((plat, enc, fmt))
            if rank is not None and (best is None or rank < best[0]):
                best = (rank, cmap + off, fmt)
        if best is None:
            raise RuntimeError("font has no Unicode cmap (format 4 or 12)")
        return best[1], best[2]

    def glyph(self, cp: int) -> int:
        s = self.sub
        if self.fmt == 12:
            for k in range(self.u32(s + 12)):
                g = s + 16 + 12 * k
                start, end = self.u32(g), self.u32(g + 4)
                if start <= cp <= end:
                    return self.u32(g + 8) + cp - start
            return 0
        if cp > 0xFFFF:
            return 0
        seg2 = self.u16(s + 6)
        ends, starts = s + 14, s + 16 + seg2
        deltas, ranges = starts + seg2, starts + 2 * seg2
        for k in range(seg2 // 2):
            if cp <= self.u16(ends + 2 * k):
                start = self.u16(starts + 2 * k)
                if cp < start:
                    return 0
                ro = self.u16(ranges + 2 * k)
                if ro == 0:
                    return (cp + self.u16(deltas + 2 * k)) & 0xFFFF
                g = self.u16(ranges + 2 * k + ro + 2 * (cp - start))
                return (g + self.u16(deltas + 2 * k)) & 0xFFFF if g else 0
        return 0

    def width(self, text: str, size: int) -> float:
        units = 0
        for ch in text:
            if ch not in self._cache:
                g = self.glyph(ord(ch))
                self._cache[ch] = self.adv[min(g, len(self.adv) - 1)]
            units += self._cache[ch]
        return units * size / self.upem


def fit_caption(text: str, measure, what: str, sizes: tuple = CAPTION_SIZES,
                max_w: int = SAFE_W) -> tuple[int, list[str]]:
    """(font size, lines): the first size in `sizes` (video: CAPTION_SIZES) at which the caption wraps
    to at most CAPTION_MAX_LINES lines, each (outline included) no wider than max_w (video: SAFE_W).
    "\\n" forces a break. Refuses instead of going below the smallest size: small text is what failed."""
    paras = [" ".join(p.split()) for p in text.split("\n")]
    paras = [p for p in paras if p]
    for fs in sizes:
        fits = lambda s: measure(s, fs) + 2 * CAPTION_BORDER <= max_w  # noqa: E731
        lines: list[str] = []
        ok = True
        for para in paras:
            cur = ""
            for word in para.split(" "):
                cand = f"{cur} {word}" if cur else word
                if fits(cand):
                    cur = cand
                elif cur and fits(word):
                    lines.append(cur)
                    cur = word
                else:
                    ok = False
                    break
            if not ok:
                break
            lines.append(cur)
        if ok and len(lines) <= CAPTION_MAX_LINES:
            return fs, lines
    widest = max((p for p in paras), key=lambda p: measure(p, sizes[-1]), default="")
    raise StoryboardError(f"{what}: does not fit in {CAPTION_MAX_LINES} lines of {max_w}px at "
                          f"{sizes[-1]}px (widest line {widest!r} is "
                          f"{measure(widest, sizes[-1]) + 2 * CAPTION_BORDER:.0f}px); shorten it, "
                          "the renderer never uses smaller text")


def caption_block(n: int, pitch: int, band: tuple[int, int], what: str) -> int:
    """Top y of an n-line caption block centred vertically in its band."""
    block = n * pitch
    if block > band[1] - band[0]:
        raise StoryboardError(f"{what}: {n} lines need {block}px, the caption band has {band[1] - band[0]}px")
    return band[0] + (band[1] - band[0] - block) // 2


def image_ext(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def inside(child: pathlib.Path, root: pathlib.Path) -> bool:
    try:
        child.relative_to(root)
        return True
    except ValueError:
        return False


# --------------------------------------------------------------------------- validation

def validate(sb: dict, sb_path: pathlib.Path, repo: pathlib.Path) -> dict:
    if not isinstance(sb, dict):
        raise StoryboardError("storyboard must be a JSON object")
    check_keys(sb, TOP_KEYS, "storyboard")
    if sb.get("schema") != 1:
        raise StoryboardError('"schema": 1 is required')
    app, sid = sb.get("app"), sb.get("id")
    if not (isinstance(app, str) and SLUG.match(app)):
        raise StoryboardError("app must be a lowercase slug (a-z, 0-9, -)")
    if not (isinstance(sid, str) and SLUG.match(sid)):
        raise StoryboardError("id must be a lowercase slug (a-z, 0-9, -)")
    rel = sb_path.resolve().relative_to((repo / "content").resolve())
    if rel.parts[0] != app:
        raise StoryboardError(f'app "{app}" does not match its folder content/{rel.parts[0]}/')

    brand = dict(DEFAULT_BRAND)
    b = sb.get("brand") or {}
    if not isinstance(b, dict):
        raise StoryboardError("brand must be an object")
    check_keys(b, set(DEFAULT_BRAND), "brand")
    for k, v in b.items():
        if k.startswith("_"):
            continue
        if not (isinstance(v, str) and HEX.match(v)):
            raise StoryboardError(f"brand.{k} must be a #rrggbb colour")
        brand[k] = v

    transition = sb.get("transition", "cut")
    if transition not in ("cut", "xfade"):
        raise StoryboardError('transition must be "cut" or "xfade"')
    xfade = XFADE if transition == "xfade" else 0.0

    shots_in = sb.get("shots")
    if not (isinstance(shots_in, list) and 1 <= len(shots_in) <= 12):
        raise StoryboardError("shots must be a list of 1 to 12 shots")
    shots = []
    for i, s in enumerate(shots_in):
        where = f"shots[{i}]"
        if not isinstance(s, dict):
            raise StoryboardError(f"{where} must be an object")
        removed = sorted(k for k in s if k in REMOVED_SHOT_KEYS)
        if removed:
            raise StoryboardError(f"{where}: {removed} removed in renderer {RENDERER_VERSION} (r3): use crop, "
                                  "caption_band and hook_visual (content/README.md)")
        check_keys(s, SHOT_KEYS, where)
        image = text_field(s.get("image"), f"{where}.image", 2000, True)
        dur = number(s.get("duration", 2.0), f"{where}.duration", 1.0, 10.0)
        text = text_field(s.get("text"), f"{where}.text", 140, i == 0)  # shot 1 must carry the hook
        band = s.get("caption_band", "top")
        if band not in BANDS:
            raise StoryboardError(f"{where}.caption_band must be top or bottom")
        crop = s.get("crop")
        if crop is None:
            if is_store_screenshot(image):
                raise StoryboardError(f"{where}.crop is required for App Store screenshots (mzstatic.com): "
                                      "[x0, y0, x1, y1], 0..1, the phone screen only, below the store headline")
            crop = [0.0, 0.0, 1.0, 1.0]
        if not (isinstance(crop, list) and len(crop) == 4):
            raise StoryboardError(f"{where}.crop must be [x0, y0, x1, y1] with values 0..1")
        x0, y0, x1, y1 = (number(v, f"{where}.crop[{k}]", 0, 1) for k, v in enumerate(crop))
        if x1 - x0 < 0.05 or y1 - y0 < 0.05:
            raise StoryboardError(f"{where}.crop must have x1 > x0 and y1 > y0 (at least 0.05 apart)")
        hook = s.get("hook_visual")
        if hook is not None and i != 0:
            raise StoryboardError(f"{where}.hook_visual is only allowed on shot 1")
        if i == 0:
            hook = hook or "blur"
            if hook not in ("blur", "sharp"):
                raise StoryboardError(f'{where}.hook_visual must be "blur" or "sharp"')
            if hook == "blur" and dur < 1.5:
                raise StoryboardError(f"{where}.duration must be at least 1.5 s with hook_visual blur (sharp from 1.5 s)")
        cap_band, area = shot_layout(bool(text), band)
        shots.append({"image": image, "duration": dur, "text": text, "band_name": band,
                      "band": cap_band, "area": area, "crop": (x0, y0, x1, y1), "hook_visual": hook,
                      "lines": [], "fs": 0})  # lines and fs are fitted in pixels once the font is known

    e = sb.get("end_card")
    if not isinstance(e, dict):
        raise StoryboardError("end_card is required (app_name, store_line)")
    check_keys(e, END_KEYS, "end_card")
    end = {
        "name": wrap(text_field(e.get("app_name"), "end_card.app_name", 40, True), 16, 3, "end_card.app_name"),
        "store": wrap(text_field(e.get("store_line"), "end_card.store_line", 70, True), 30, 3, "end_card.store_line"),
        "url": wrap(text_field(e.get("url_line"), "end_card.url_line", 60, False), 34, 2, "end_card.url_line"),
        "duration": number(e.get("duration", 2.5), "end_card.duration", 1.5, 5.0),
        "app_name": e.get("app_name"), "store_line": e.get("store_line"),
    }
    check_end_card_claims(sb.get("lang", "en"), [e.get("app_name"), e.get("store_line"), e.get("url_line")])

    music = sb.get("music")
    if music is not None:
        if not isinstance(music, dict):
            raise StoryboardError("music must be null or an object")
        check_keys(music, MUSIC_KEYS, "music")
        for k in sorted(MUSIC_KEYS):
            text_field(music.get(k), f"music.{k}", 500, True)
        # Royalty-free music only, with credit and licence recorded; local files only.

    total = sum(s["duration"] for s in shots) + end["duration"] - xfade * len(shots)
    if not 5.0 <= total <= 60.0:
        raise StoryboardError(f"total duration {total:.1f}s must be between 5 and 60 seconds")

    all_text = " ".join([s["text"] for s in shots] + [e.get("app_name") or "", e.get("store_line") or "", e.get("url_line") or ""])
    return {"app": app, "id": sid, "lang": sb.get("lang", "en"), "brand": brand, "shots": shots,
            "end": end, "music": music, "total": total, "rtl": bool(RTL.search(all_text)),
            "transition": transition, "xfade": xfade}


# --------------------------------------------------------------------------- inputs

def fetch_image(ref: str, sb_dir: pathlib.Path, repo: pathlib.Path, cache: pathlib.Path) -> tuple[pathlib.Path, dict]:
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", ref):
        if not host_allowed(ref):
            raise StoryboardError(f"image URL not allowed (https on mzstatic.com, kokolabs-dev.github.io or raw.githubusercontent.com/kokolabs-dev only): {ref}")
        data = b""
        last = None
        for attempt in range(3):
            try:
                req = urllib.request.Request(ref, headers={"User-Agent": "kokolabs-render-shorts/1"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    if not host_allowed(r.geturl()):
                        raise StoryboardError(f"image URL redirected to a host that is not allowed: {r.geturl()}")
                    data = r.read(MAX_IMAGE_BYTES + 1)
                break
            except StoryboardError:
                raise
            except Exception as exc:  # network blip: retry
                last = exc
                time.sleep(2 * (attempt + 1))
        else:
            raise RuntimeError(f"could not download {ref}: {last}")
        source = {"url": ref}
    else:
        root = repo.resolve()
        p = (root / ref.lstrip("/")) if ref.startswith("/") else (sb_dir / ref)
        p = p.resolve()
        if not inside(p, root):
            raise StoryboardError(f"image path leaves the repository: {ref}")
        if not p.is_file():
            raise StoryboardError(f"image not found: {ref}")
        data = p.read_bytes()
        source = {"path": p.relative_to(root).as_posix()}
    if len(data) > MAX_IMAGE_BYTES:
        raise StoryboardError(f"image larger than {MAX_IMAGE_BYTES // (1024 * 1024)} MB: {ref}")
    ext = image_ext(data)
    if not ext:
        raise StoryboardError(f"not a PNG, JPEG or WebP image: {ref}")
    digest = sha256_bytes(data)
    dest = cache / f"img-{digest[:20]}.{ext}"
    if not dest.exists():
        dest.write_bytes(data)
    source["sha256"] = digest
    return dest, source


def local_music(ref: str, repo: pathlib.Path, cache: pathlib.Path) -> tuple[pathlib.Path, str]:
    root = repo.resolve()
    p = (root / ref.lstrip("/")).resolve()
    if not inside(p, root) or not p.is_file():
        raise StoryboardError(f"music.path must be a file inside the repository: {ref}")
    data = p.read_bytes()
    if len(data) > MAX_MUSIC_BYTES:
        raise StoryboardError("music file larger than 15 MB")
    digest = sha256_bytes(data)
    dest = cache / f"music-{digest[:20]}{p.suffix.lower() if SAFE_PATH.match(p.suffix) else ''}"
    if not dest.exists():
        dest.write_bytes(data)
    return dest, digest


def find_font(rtl: bool, explicit: str | None) -> str:
    cands: list[str] = []
    if explicit:
        cands.append(explicit)
    if rtl:
        cands += ["/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"]
        family = "Noto Sans Arabic:bold"
    else:
        cands += ["/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"]
        family = "Noto Sans:bold"
    try:
        out = subprocess.run(["fc-match", "--format=%{file}", family], capture_output=True, text=True).stdout.strip()
        if out:
            cands.append(out)
    except FileNotFoundError:
        pass
    cands.append("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    for c in cands:
        if c and os.path.isfile(c) and SAFE_PATH.match(c):
            return c
    raise RuntimeError("no usable bold sans-serif font found (install fonts-noto-core)")


def drawtext_supports_shaping() -> bool:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-h", "filter=drawtext"], capture_output=True, text=True)
    return "text_shaping" in (p.stdout + p.stderr)


# --------------------------------------------------------------------------- right-to-left text (Pillow + raqm)
# Used only when a storyboard contains right-to-left text. The Latin path never imports Pillow.

RTL_LANGS = {"ar", "fa", "ur", "he", "yi", "ps", "ckb", "sd", "ug", "dv"}
DEJAVU_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
CAPTION_BOX_ALPHA = round(0.85 * 255)  # same 85% opacity as the drawtext caption box
END_PAD = 4                            # transparent margin around end-card text PNGs


def renderer_version(rtl: bool) -> str:
    """Cache key version: unchanged ("1") for Latin storyboards, salted for right-to-left ones."""
    return f"{RENDERER_VERSION}+{RTL_RENDER_SALT}" if rtl else RENDERER_VERSION


def rtl_language(lang) -> str:
    primary = lang.split("-")[0].lower() if isinstance(lang, str) else ""
    return primary if primary in RTL_LANGS else "ar"


def hex_rgb(hex_color: str) -> tuple[int, int, int]:
    return tuple(int(hex_color[k:k + 2], 16) for k in (1, 3, 5))


def pillow_raqm_available() -> bool:
    """True only if Pillow is importable and reports libraqm (and FriBiDi/HarfBuzz where it lists them)."""
    try:
        from PIL import features
    except Exception:
        return False
    try:
        if not features.check("raqm"):
            return False
        listed = getattr(features, "features", {})
        for extra in ("fribidi", "harfbuzz"):
            if extra in listed and features.check_feature(extra) is False:
                return False
        return True
    except Exception:
        return False


class RtlText:
    """Shapes text lines with Pillow's RAQM layout engine and writes them as transparent PNGs."""

    def __init__(self, rtl_fonts: list[str], ltr_fonts: list[str], language: str):
        from PIL import Image, ImageDraw, ImageFont
        self.Image, self.ImageDraw, self.ImageFont = Image, ImageDraw, ImageFont
        self.rtl_fonts = list(dict.fromkeys(f for f in rtl_fonts if f))
        self.ltr_fonts = list(dict.fromkeys(f for f in ltr_fonts if f))
        self.language = language
        self.used: list[str] = []
        self._fonts: dict = {}
        self._notdef: dict = {}

    def font(self, path: str, size: int):
        key = (path, size)
        if key not in self._fonts:
            self._fonts[key] = self.ImageFont.truetype(path, size, layout_engine=self.ImageFont.Layout.RAQM)
        return self._fonts[key]

    def self_test(self) -> None:
        """Fail closed unless Arabic letters really join: raqm output must differ from unshaped output."""
        path = self.rtl_fonts[0]
        sample = "ببب"  # three beh: initial/medial/final forms differ from isolated ones

        def ink(f, **kw) -> bytes:
            im = self.Image.new("L", (400, 160), 0)
            self.ImageDraw.Draw(im).text((20, 20), sample, font=f, fill=255, **kw)
            return im.tobytes()

        shaped = ink(self.font(path, 48), direction="rtl", language=self.language)
        basic = ink(self.ImageFont.truetype(path, 48, layout_engine=self.ImageFont.Layout.BASIC))
        if shaped == basic or not any(shaped):
            raise RuntimeError(f"Pillow raqm did not join Arabic letters with {os.path.basename(path)}")

    def _sig(self, f, ch: str) -> bytes:
        im = self.Image.new("L", (3 * f.size + 8, 3 * f.size + 8), 0)
        self.ImageDraw.Draw(im).text((f.size, f.size), ch, font=f, fill=255)
        box = im.getbbox()
        return im.crop(box).tobytes() if box else b""

    def covers(self, path: str, f, text: str) -> bool:
        """False if any visible character would be drawn as the font's .notdef box (tofu)."""
        key = (path, f.size)
        if key not in self._notdef:
            self._notdef[key] = self._sig(f, "\U000F0000")  # private use: no font maps it
        ref = self._notdef[key]
        for ch in sorted(set(text)):
            if ch.isspace() or unicodedata.category(ch) in ("Mn", "Me", "Cf"):
                continue  # marks and format characters cannot be checked in isolation
            if self._sig(f, ch) == ref:
                return False
        return True

    def pick(self, line: str, size: int, what: str):
        """Font and base direction for one line: the Arabic font first for RTL lines, the Latin
        font first for lines without RTL characters (app name, URL)."""
        direction = "rtl" if RTL.search(line) else "ltr"
        for path in (self.rtl_fonts if direction == "rtl" else self.ltr_fonts):
            f = self.font(path, size)
            if self.covers(path, f, line):
                name = os.path.basename(path)
                if name not in self.used:
                    self.used.append(name)
                return f, direction
        raise StoryboardError(f"{what}: no installed font has every character of {line!r}; "
                              "remove the unsupported characters")

    def ink_box(self, f, line: str, direction: str, stroke: int = 0) -> tuple[int, int, int, int]:
        d = self.ImageDraw.Draw(self.Image.new("L", (1, 1)))
        return tuple(int(v) for v in d.textbbox((0, 0), line, font=f, anchor="ls", direction=direction,
                                                 language=self.language if direction == "rtl" else None,
                                                 stroke_width=stroke))

    def write_png(self, path: pathlib.Path, line: str, f, direction: str, size: tuple[int, int],
                  baseline: tuple[int, int], fill: tuple[int, int, int], box: tuple[int, int, int] | None = None,
                  stroke: int = 0, shadow_y: int = 0) -> None:
        # Text layer starts as the text colour at alpha 0, so antialiased edges carry no dark fringe.
        kw = dict(font=f, anchor="ls", direction=direction, language=self.language if direction == "rtl" else None)
        layer = self.Image.new("RGBA", size, fill + (0,))
        self.ImageDraw.Draw(layer).text(baseline, line, fill=fill + (255,), stroke_width=stroke,
                                        stroke_fill=(0, 0, 0, 255), **kw)
        if shadow_y:  # r3 caption: soft black shadow (60%) under the outlined text
            shade = self.Image.new("RGBA", size, (0, 0, 0, 0))
            self.ImageDraw.Draw(shade).text((baseline[0], baseline[1] + shadow_y), line, fill=(0, 0, 0, 153),
                                            stroke_width=stroke, stroke_fill=(0, 0, 0, 153), **kw)
            layer = self.Image.alpha_composite(shade, layer)
        if box is not None:
            layer = self.Image.alpha_composite(self.Image.new("RGBA", size, box + (CAPTION_BOX_ALPHA,)), layer)
        layer.save(path, format="PNG")


def make_rtl_text(font: str, language: str) -> RtlText | None:
    """An RtlText ready to use, or None if Pillow/raqm is missing or does not actually shape."""
    if not pillow_raqm_available():
        log("  Pillow raqm: not available")
        return None
    try:
        latin = find_font(False, None)
    except RuntimeError:
        latin = ""
    dejavu = DEJAVU_BOLD if os.path.isfile(DEJAVU_BOLD) else ""
    try:
        rt = RtlText([font, dejavu], [latin, font, dejavu], language)
        rt.self_test()
    except Exception as exc:
        log(f"  Pillow raqm: unusable ({exc})")
        return None
    log("  Pillow raqm: available, Arabic joining verified")
    return rt


def overlay_graph(head: list[str], items: list[dict], tail: list[str]) -> tuple[list[str], str]:
    """ffmpeg input args and filter_complex: [0:v] -> head filters -> one overlay per PNG item
    (looped still, alpha fade-in from fade_st over fade_d seconds, at x/y) -> tail filters -> [out]."""
    inputs: list[str] = []
    parts = [f"[0:v]{','.join(head) if head else 'null'}[base]"]
    cur = "base"
    for k, it in enumerate(items):
        inputs += ["-loop", "1", "-framerate", str(FPS), "-i", str(it["png"])]
        parts.append(f"[{k + 1}:v]format=rgba,fade=t=in:st={it['fade_st']:g}:d={it['fade_d']:g}:alpha=1[t{k}]")
        parts.append(f"[{cur}][t{k}]overlay=x={it['x']}:y={it['y']}[v{k}]")
        cur = f"v{k}"
    parts.append(f"[{cur}]{','.join(tail) if tail else 'null'}[out]")
    return inputs, ";".join(parts)


def rtl_caption_items(lines: list[str], fs: int, band: tuple[int, int] | None, rt: RtlText,
                      work: pathlib.Path, tag: str, max_w: int = SAFE_W, cx: int = CX,
                      min_x: int = SAFE_L) -> list[dict]:
    """r3 caption lines as transparent PNGs: white, black outline and shadow, no box, centred in
    the safe area and vertically in the caption band (same layout as caption_filters).
    max_w / cx / min_x default to the video safe area; the still mode passes its own frame geometry."""
    if not lines or band is None:
        return []
    shaped = []
    for li, line in enumerate(lines):
        f, direction = rt.pick(line, fs, f"shot {tag} caption line {li + 1}")
        shaped.append((line, f, direction, rt.ink_box(f, line, direction, stroke=CAPTION_BORDER)))
    asc = max(1, max(-bb[1] for *_, bb in shaped))   # same line box for every line of the block
    desc = max(0, max(bb[3] for *_, bb in shaped))
    pitch = max(round(fs * CAPTION_LEADING), asc + desc + 8)  # Arabic ascenders/descenders: no overlap
    y0 = caption_block(len(lines), pitch, band, f"shot {tag} caption")
    items = []
    for li, (line, f, direction, (l, t, r, b)) in enumerate(shaped):
        if r - l > max_w:
            raise StoryboardError(f"shot {tag} caption line {li + 1} is {r - l}px wide with its outline "
                                  f"(safe area {max_w}px); shorten it")
        w_, h_ = (r - l) + 2 * END_PAD, asc + desc + CAPTION_SHADOW_Y + 2 * END_PAD
        png = work / f"cap-{tag}-{li}.png"
        rt.write_png(png, line, f, direction, (w_, h_), (END_PAD - l, END_PAD + asc),
                     hex_rgb(CAPTION_COLOR), stroke=CAPTION_BORDER, shadow_y=CAPTION_SHADOW_Y)
        items.append({"png": png, "x": max(min_x, cx - (r - l) // 2) - END_PAD,
                      "y": y0 + li * pitch - END_PAD, "fade_st": 0.0, "fade_d": 0.04})
    return items


def render_end_card_rtl(end: dict, work: pathlib.Path, brand: dict, rt: RtlText) -> tuple[pathlib.Path, float]:
    """Same layout, sizes, colours and fades as render_end_card, with shaped PNG text overlays."""
    n = max(2, round(end["duration"] * FPS))
    name_fs, name_pitch = 92, 112
    store_fs, store_pitch = 44, 62
    url_fs, url_pitch = 36, 52
    bar_gap, bar_h = 40, 8
    height = (len(end["name"]) * name_pitch + bar_gap + bar_h + bar_gap
              + len(end["store"]) * store_pitch + (20 + len(end["url"]) * url_pitch if end["url"] else 0))
    y = (SAFE_T + (H - SAFE_B)) // 2 - height // 2
    items, spans = [], []
    max_w = W - SAFE_L - SAFE_R

    def add(line: str, fs: int, color: str, y_top: int, fade_st: float, png: pathlib.Path, what: str) -> None:
        f, direction = rt.pick(line, fs, what)
        l, t, r, b = rt.ink_box(f, line, direction)
        if r - l > max_w:
            raise StoryboardError(f"{what} is {r - l}px wide (safe area {max_w}px); shorten it")
        base_y = y_top + f.getmetrics()[0]  # drawtext y is the top of the line: baseline = y + ascent
        rt.write_png(png, line, f, direction, (r - l + 2 * END_PAD, b - t + 2 * END_PAD),
                     (END_PAD - l, END_PAD - t), hex_rgb(brand[color]))
        items.append({"png": png, "x": CX - (r - l) // 2 - END_PAD, "y": base_y + t - END_PAD,
                      "fade_st": fade_st, "fade_d": 0.4})
        spans.append((base_y + t, base_y + b, what))

    for li, line in enumerate(end["name"]):
        add(line, name_fs, "text", y, 0.0, work / f"end-name-{li}.png", f"end_card.app_name line {li + 1}")
        y += name_pitch
    y += bar_gap
    bar = f"drawbox=x={CX - 40}:y={y}:w=80:h={bar_h}:color={ffcolor(brand['accent'])}:t=fill"
    spans.append((y, y + bar_h, "end card bar"))
    y += bar_h + bar_gap
    for li, line in enumerate(end["store"]):
        add(line, store_fs, "muted", y, 0.2, work / f"end-store-{li}.png", f"end_card.store_line line {li + 1}")
        y += store_pitch
    if end["url"]:
        y += 20
        for li, line in enumerate(end["url"]):
            add(line, url_fs, "muted", y, 0.2, work / f"end-url-{li}.png", f"end_card.url_line line {li + 1}")
            y += url_pitch
    for (_, bottom, a), (top, _, b) in zip(spans, spans[1:]):
        if bottom > top:
            raise StoryboardError(f"end card: {a} overlaps {b}; shorten the text")
    if spans[0][0] < 0 or spans[-1][1] > H:
        raise StoryboardError("end card text does not fit in the frame; shorten it")

    inputs, graph = overlay_graph([bar], items, ["format=yuv420p"])
    clip = work / "clip-end.mp4"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
         "-i", f"color=c={ffcolor(brand['bg'])}:s={W}x{H}:r={FPS}:d={n / FPS:.4f}"] + inputs
        + ["-filter_complex", graph, "-map", "[out]", "-frames:v", str(n), "-r", str(FPS),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", str(clip)])
    return clip, n / FPS


# --------------------------------------------------------------------------- rendering

def drawtext(font: str, textfile: pathlib.Path, fs: int, color: str, x: str, y: int,
             outline: bool = False, alpha: str | None = None) -> str:
    parts = [f"fontfile={font}", f"textfile={textfile}", "expansion=none",
             f"fontsize={fs}", f"fontcolor={color}", f"x='{x}'", f"y={y}"]
    if outline:  # r3 caption style: black outline + soft shadow, no box
        parts += [f"borderw={CAPTION_BORDER}", "bordercolor=black",
                  "shadowx=0", f"shadowy={CAPTION_SHADOW_Y}", "shadowcolor=black@0.6"]
    if alpha:
        parts.append(f"alpha='{alpha}'")
    return "drawtext=" + ":".join(parts)


def write_text(path: pathlib.Path, text: str) -> pathlib.Path:
    path.write_text(text, encoding="utf-8")  # no trailing newline: drawtext would draw an empty line
    return path


def caption_filters(lines: list[str], fs: int, band: tuple[int, int] | None, font: str,
                    work: pathlib.Path, tag: str) -> list[str]:
    """r3 captions with drawtext: white bold, outlined, centred in the safe area and vertically in
    the caption band. No fade: the hook must be fully readable in the 0.3 s contact-sheet cell."""
    if not lines or band is None:
        return []
    pitch = round(fs * CAPTION_LEADING)
    y0 = caption_block(len(lines), pitch, band, f"shot {tag} caption")
    out = []
    for li, line in enumerate(lines):
        tf = write_text(work / f"cap-{tag}-{li}.txt", line)
        out.append(drawtext(font, tf, fs, ffcolor(CAPTION_COLOR),
                            f"max({SAFE_L},{CX}-text_w/2)", y0 + li * pitch, outline=True))
    return out


def render_shot(i: int, shot: dict, img: pathlib.Path, work: pathlib.Path, font: str, brand: dict,
                rtl: RtlText | None = None) -> tuple[pathlib.Path, float]:
    # Still = the cropped source placed with `contain` in the image area on solid brand.bg
    # (no blurred backdrop: a blurred store screenshot still shows headline shapes).
    ax, ay, aw, ah = shot["area"]
    sw, sh = aw * SS, ah * SS
    x0, y0, x1, y1 = shot["crop"]
    bg = ffcolor(brand["bg"])
    still = work / f"still-{i}.png"
    vf_still = (f"format=rgb24,crop=w=iw*{x1 - x0:.5f}:h=ih*{y1 - y0:.5f}:x=iw*{x0:.5f}:y=ih*{y0:.5f},"
                f"scale={sw}:{sh}:force_original_aspect_ratio=decrease:flags=lanczos,"
                f"pad={sw}:{sh}:(ow-iw)/2:(oh-ih)/2:color={bg},format=rgb24")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(img),
         "-vf", vf_still, "-frames:v", "1", str(still)])

    # Hard cut in, 0.25 s punch-in 1.00 -> 1.06 around the centre, then hold (no Ken Burns drift).
    n = max(2, round(shot["duration"] * FPS))
    z = f"1+{PUNCH_ZOOM - 1:.4f}*min(1,on/{PUNCH_S * FPS:g})"
    vf = [f"zoompan=z='{z}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={n}:s={aw}x{ah}:fps={FPS}", "setsar=1"]
    if shot["hook_visual"] == "blur":
        vf += HOOK_BLUR  # nothing in the image is readable in the 0.3 s hook frame
    vf.append(f"pad={W}:{H}:{ax}:{ay}:color={bg}")  # the caption band is this solid brand.bg
    if rtl is not None:  # right-to-left only: shaped caption PNGs composited with overlay
        items = rtl_caption_items(shot["lines"], shot["fs"], shot["band"], rtl, work, str(i))
        inputs, graph = overlay_graph(vf, items, ["format=yuv420p"])
        clip = work / f"clip-{i}.mp4"
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(still)] + inputs
            + ["-filter_complex", graph, "-map", "[out]",
               "-frames:v", str(n), "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
               "-pix_fmt", "yuv420p", str(clip)])
        return clip, n / FPS
    vf += caption_filters(shot["lines"], shot["fs"], shot["band"], font, work, str(i))
    vf.append("format=yuv420p")
    clip = work / f"clip-{i}.mp4"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(still), "-vf", ",".join(vf),
         "-frames:v", str(n), "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
         "-pix_fmt", "yuv420p", str(clip)])
    return clip, n / FPS


def render_end_card(end: dict, work: pathlib.Path, font: str, brand: dict,
                    rtl: RtlText | None = None) -> tuple[pathlib.Path, float]:
    if rtl is not None:  # right-to-left only
        return render_end_card_rtl(end, work, brand, rtl)
    n = max(2, round(end["duration"] * FPS))
    name_fs, name_pitch = 92, 112
    store_fs, store_pitch = 44, 62
    url_fs, url_pitch = 36, 52
    bar_gap, bar_h = 40, 8
    height = (len(end["name"]) * name_pitch + bar_gap + bar_h + bar_gap
              + len(end["store"]) * store_pitch + (20 + len(end["url"]) * url_pitch if end["url"] else 0))
    y = (SAFE_T + (H - SAFE_B)) // 2 - height // 2
    vf = []
    for li, line in enumerate(end["name"]):
        tf = write_text(work / f"end-name-{li}.txt", line)
        vf.append(drawtext(font, tf, name_fs, ffcolor(brand["text"]), f"{CX}-text_w/2", y, alpha="min(1,t/0.4)"))
        y += name_pitch
    y += bar_gap
    vf.append(f"drawbox=x={CX - 40}:y={y}:w=80:h={bar_h}:color={ffcolor(brand['accent'])}:t=fill")
    y += bar_h + bar_gap
    for li, line in enumerate(end["store"]):
        tf = write_text(work / f"end-store-{li}.txt", line)
        vf.append(drawtext(font, tf, store_fs, ffcolor(brand["muted"]), f"{CX}-text_w/2", y, alpha="min(1,max(0,(t-0.2)/0.4))"))
        y += store_pitch
    if end["url"]:
        y += 20
        for li, line in enumerate(end["url"]):
            tf = write_text(work / f"end-url-{li}.txt", line)
            vf.append(drawtext(font, tf, url_fs, ffcolor(brand["muted"]), f"{CX}-text_w/2", y, alpha="min(1,max(0,(t-0.2)/0.4))"))
            y += url_pitch
    vf.append("format=yuv420p")
    clip = work / "clip-end.mp4"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
         "-i", f"color=c={ffcolor(brand['bg'])}:s={W}x{H}:r={FPS}:d={n / FPS:.4f}",
         "-vf", ",".join(vf), "-frames:v", str(n), "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "12", "-pix_fmt", "yuv420p", str(clip)])
    return clip, n / FPS


def assemble(clips: list[tuple[pathlib.Path, float]], music: pathlib.Path | None, out: pathlib.Path,
             xfade: float = 0.0) -> tuple[float, int, int]:
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    for c, _ in clips:
        cmd += ["-i", str(c)]
    if music:
        cmd += ["-i", str(music)]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]  # silent track: some apps reject video-only files
    fc = [f"[{k}:v]settb=AVTB,fps={FPS},format=yuv420p[s{k}]" for k in range(len(clips))]
    if xfade > 0:  # "transition": "xfade"
        prev, acc = "s0", clips[0][1]
        for k in range(1, len(clips)):
            fc.append(f"[{prev}][s{k}]xfade=transition=fade:duration={xfade}:offset={acc - xfade:.4f}[x{k}]")
            prev = f"x{k}"
            acc += clips[k][1] - xfade
    else:  # "transition": "cut" (default): hard cuts
        fc.append("".join(f"[s{k}]" for k in range(len(clips))) + f"concat=n={len(clips)}:v=1:a=0[vcat]")
        prev, acc = "vcat", sum(d for _, d in clips)
    total = acc
    a = len(clips)
    if music:
        fc.append(f"[{a}:a]atrim=0:{total:.4f},afade=t=in:d=0.3,afade=t=out:st={max(0.0, total - 1.0):.4f}:d=1,volume=0.8[aout]")
        akbps = 128
    else:
        fc.append(f"[{a}:a]atrim=0:{total:.4f}[aout]")
        akbps = 48
    vkbps = int(BUDGET_BYTES * 8 / total / 1000) - akbps
    maxrate = max(800, min(6000, vkbps))
    crf = 21
    for attempt in range(4):
        run(cmd + ["-filter_complex", ";".join(fc), "-map", f"[{prev}]", "-map", "[aout]",
                   "-c:v", "libx264", "-preset", "slow", "-profile:v", "high", "-crf", str(crf),
                   "-maxrate", f"{maxrate}k", "-bufsize", f"{2 * maxrate}k", "-pix_fmt", "yuv420p",
                   "-r", str(FPS), "-g", str(2 * FPS), "-c:a", "aac", "-b:a", f"{akbps}k", "-ar", "44100",
                   "-t", f"{total:.4f}", "-movflags", "+faststart", str(out)])
        size = out.stat().st_size
        if size < MAX_BYTES:
            return total, size, crf
        log(f"  {size} bytes is over the limit; re-encoding smaller")
        crf += 3
        maxrate = max(500, int(maxrate * 0.7))
    raise RuntimeError(f"could not get the video under {MAX_BYTES} bytes")


def probe(path: pathlib.Path) -> dict:
    out = run(["ffprobe", "-v", "error", "-show_entries",
               "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration",
               "-of", "json", str(path)])
    return json.loads(out)


def verify(path: pathlib.Path, total: float) -> dict:
    info = probe(path)
    v = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    if not v:
        raise RuntimeError("output has no video stream")
    v = v[0]
    if (v.get("width"), v.get("height")) != (W, H):
        raise RuntimeError(f"output is {v.get('width')}x{v.get('height')}, expected {W}x{H}")
    if v.get("r_frame_rate") != f"{FPS}/1":
        raise RuntimeError(f"output frame rate {v.get('r_frame_rate')}, expected {FPS}/1")
    dur = float(info.get("format", {}).get("duration", 0))
    if abs(dur - total) > 0.25:
        raise RuntimeError(f"output duration {dur:.2f}s, expected {total:.2f}s")
    return {"width": W, "height": H, "fps": FPS, "duration_s": round(dur, 3), "video_codec": v.get("codec_name")}


def write_sheet(mp4: pathlib.Path, spec: dict, posters: pathlib.Path) -> str:
    """Contact sheet for one clip (contact_sheet.py, same folder) into the report's posters/ folder,
    next to the poster copy, so the ci-results publish step carries it. Missing sheet = render error."""
    here = str(pathlib.Path(__file__).resolve().parent)
    if here not in sys.path:  # `python3 -I` does not put the script's folder on sys.path
        sys.path.insert(0, here)
    import contact_sheet  # noqa: E402  (repo file next to render.py)

    name = f"{spec['app']}-{spec['id']}.contact.png"
    out = posters / name
    durations = [max(2, round(s["duration"] * FPS)) / FPS for s in spec["shots"]]  # real clip lengths
    end_s = max(2, round(spec["end"]["duration"] * FPS)) / FPS
    try:
        contact_sheet.write_contact_sheet(mp4, durations, out, xfade=spec["xfade"], end_card=end_s)
    except Exception as exc:
        raise RuntimeError(f"contact sheet failed: {exc}")
    if not out.is_file() or out.stat().st_size == 0:
        raise RuntimeError(f"contact sheet missing after render: {name}")
    return name


def render_storyboard(sb_path: pathlib.Path, repo: pathlib.Path, work_root: pathlib.Path, force: bool,
                      font_override: str | None, shaping: bool, branch: str, posters: pathlib.Path) -> dict:
    raw = sb_path.read_bytes()
    sb_sha = sha256_bytes(raw)
    try:
        sb = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise StoryboardError(f"not valid UTF-8 JSON: {exc}")
    spec = validate(sb, sb_path, repo)
    app, sid = spec["app"], spec["id"]
    media = repo / "media" / app
    mp4, jpg, meta_path = media / f"{sid}.mp4", media / f"{sid}.jpg", media / f"{sid}.json"
    result = {"app": app, "id": sid, "storyboard": sb_path.relative_to(repo).as_posix(),
              "video": f"media/{app}/{sid}.mp4", "poster": f"media/{app}/{sid}.jpg"}
    screens = repo / "content" / app / "screens"
    warnings = []
    if screens.is_dir() and any(screens.glob("*.png")) and any(is_store_screenshot(s["image"]) for s in spec["shots"]):
        warnings.append(f"uses App Store screenshots although content/{app}/screens/ exists; prefer the clean in-app captures")
    if warnings:
        result["warnings"] = warnings

    if not force and mp4.exists() and jpg.exists() and meta_path.exists():
        try:
            old = json.loads(meta_path.read_text(encoding="utf-8"))
            cached = (old.get("storyboard_sha256") == sb_sha
                      and old.get("renderer_version") == renderer_version(spec["rtl"]))
        except (ValueError, OSError):
            cached = False
        if cached:  # still write this run's contact sheet: every review looks at every clip
            result.update(status="unchanged", size_bytes=mp4.stat().st_size,
                          duration_s=old.get("output", {}).get("duration_s"),
                          contact_sheet=write_sheet(mp4, spec, posters))
            return result

    rtl_text = None
    if spec["rtl"]:
        # Prefer Pillow + raqm (shaped PNG overlays); else ffmpeg drawtext with text_shaping;
        # else fail closed: Arabic letters would render unjoined.
        rtl_font = find_font(True, font_override)
        rtl_text = make_rtl_text(rtl_font, rtl_language(spec["lang"]))
        if rtl_text is None and not shaping:
            raise StoryboardError("right-to-left text needs Pillow with libraqm, or ffmpeg drawtext with text shaping "
                                  "(harfbuzz); this runner has neither, so Arabic letters would render unjoined")
    font = find_font(spec["rtl"], font_override)

    # Fit every caption in pixels before any download or encode (2 lines max, 96 -> 88 -> 80 px).
    if rtl_text is not None:
        def measure(line: str, fs: int) -> float:
            f, direction = rtl_text.pick(line, fs, "caption")
            l, _, r, _ = rtl_text.ink_box(f, line, direction)
            return r - l
    else:
        fm = FontMetrics(font)
        measure = fm.width
        if spec["rtl"]:
            # drawtext fallback (no Pillow raqm): every caption and end-card line is drawn with this one
            # Arabic font, which has no Latin letters, so an app name like "CleanStreak" would come out
            # as .notdef boxes. Fail closed instead of rendering tofu.
            lines = [(f"shots[{i}].text", s["text"]) for i, s in enumerate(spec["shots"])]
            lines += [("end_card", ln) for ln in spec["end"]["name"] + spec["end"]["store"] + spec["end"]["url"]]
            for what, t in lines:
                missing = sorted({ch for ch in t if not ch.isspace()
                                  and unicodedata.category(ch) not in ("Mn", "Me", "Cf")
                                  and fm.glyph(ord(ch)) == 0})
                if missing:
                    raise StoryboardError(f"{what}: {os.path.basename(font)} has no glyph for {missing}; the "
                                          "drawtext fallback draws every line with one font and Pillow raqm "
                                          "is not available on this runner")
    for i, shot in enumerate(spec["shots"]):
        if shot["text"]:
            shot["fs"], shot["lines"] = fit_caption(shot["text"], measure, f"shots[{i}].text")

    work = work_root / f"{app}-{sid}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    cache = work_root / "_cache"
    cache.mkdir(exist_ok=True)

    sources, clips = [], []
    for i, shot in enumerate(spec["shots"]):
        img, src = fetch_image(shot["image"], sb_path.parent, repo, cache)
        sources.append(src)
        log(f"  shot {i + 1}/{len(spec['shots'])}: {shot['duration']}s")
        clips.append(render_shot(i, shot, img, work, font, spec["brand"], rtl_text))
    clips.append(render_end_card(spec["end"], work, font, spec["brand"], rtl_text))

    music_file, music_rec = None, None
    if spec["music"]:
        music_file, msha = local_music(spec["music"]["path"], repo, cache)
        music_rec = {k: spec["music"][k] for k in sorted(MUSIC_KEYS)}
        music_rec["sha256"] = msha

    out = work / "out.mp4"
    total, size, crf = assemble(clips, music_file, out, spec["xfade"])
    output = verify(out, total)
    poster = work / "poster.jpg"
    t_poster = max(0.3, clips[0][1] - 0.2)  # end of the hook shot: caption on, hook image sharp
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t_poster:.3f}", "-i", str(out),
         "-frames:v", "1", "-q:v", "3", str(poster)])

    media.mkdir(parents=True, exist_ok=True)
    shutil.move(str(out), mp4)
    shutil.move(str(poster), jpg)
    output.update(size_bytes=size, crf=crf, poster_bytes=jpg.stat().st_size)
    sheet = write_sheet(mp4, spec, posters)  # before the record: no sheet = no cache entry, re-render next run
    meta = {
        "app": app, "id": sid, "lang": spec["lang"],
        "storyboard": result["storyboard"], "storyboard_sha256": sb_sha,
        "renderer_version": renderer_version(spec["rtl"]),
        "rendered_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "rendered_from_branch": branch,
        "font": os.path.basename(font),
        "output": output,
        "transition": spec["transition"],
        "contact_sheet": sheet,  # in ci-results/render-shorts/<branch>/posters/
        "warnings": warnings,
        "shots": [{"source": s, "duration_s": sh["duration"], "text": sh["text"], "crop": list(sh["crop"]),
                   "caption_band": sh["band_name"] if sh["text"] else None, "caption_px": sh["fs"] or None,
                   "caption_lines": sh["lines"], "hook_visual": sh["hook_visual"]}
                  for s, sh in zip(sources, spec["shots"])],
        "end_card": {"app_name": spec["end"]["app_name"], "store_line": spec["end"]["store_line"]},
        "music": music_rec,  # null = silent track, no music
        "site_url": f"{SITE_BASE}/media/{app}/{sid}.mp4",
        "poster_url": f"{SITE_BASE}/media/{app}/{sid}.jpg",
    }
    if spec["rtl"]:  # extra record fields for right-to-left storyboards only
        meta["text_engine"] = "pillow-raqm-overlay" if rtl_text is not None else "ffmpeg-drawtext-shaping"
        if rtl_text is not None:
            meta["fonts"] = rtl_text.used
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)
    result.update(status="rendered", size_bytes=size, duration_s=output["duration_s"], contact_sheet=sheet)
    return result


# --------------------------------------------------------------------------- still images (r6)
# A still set is content/<app>/<set id>/still-set.json plus one JSON spec per frame
# (frame-01.json, frame-02.json, ...). Each frame becomes a PNG per size:
#   appstore  1290x2796  App Store iPhone 6.7"/6.9" screenshot (RGB, no alpha)
#   carousel  1080x1350  TikTok / Instagram 4:5 photo carousel slide
#   carousel916  1080x1920  TikTok photo carousel slide (Zernio/TikTok spec: JPEG, 9:16, <= 20 MB),
#             saved as baseline JPEG (RGB, quality 90, no alpha); caption band and footer kept inside
#             the safe area STILL_SAFE_916 (text never under TikTok's top tabs, right-hand buttons
#             or bottom caption/description overlay)
# written to media/<app>/stills/<set id>/<frame>-<size>.<png|jpg> (committed to the branch by the
# workflow's media step), with full-size JPEG previews and a contact sheet of all frames in
# <report>/posters/ (published to operator/ci-results by the existing publish step).
# Layout: a solid brand.bg caption band at the top, the cropped source with `contain` and rounded
# corners below it, a one-line footer (subscription line) at the bottom. Captions are shaped with
# the same RtlText (Pillow + raqm) code, outline, shadow and right-to-left handling as the video
# path (rtl_caption_items). Still mode always needs Pillow with raqm; without it the set fails closed.

STILL_SET_FILE = "still-set.json"
STILL_RENDERER_VERSION = "still-2"
STILL_TEXT_ONLY_SIZES = (96, 88, 80)
STILL_SET_KEYS = {"schema", "app", "id", "lang", "brand", "footer", "sizes", "notes"}
STILL_FRAME_KEYS = {"schema", "image", "crop", "text", "notes"}
STILL_MAX_FRAMES = 10   # App Store accepts up to 10 screenshots per device size
STILL_GAP = 30          # space between caption band / footer and the image area
# Safe area for carousel916 text, px from each edge. Common creator guidance for TikTok's UI overlays
# (top tabs ~150 px, right-hand action buttons ~120 px, bottom caption/username/music ~400 px on a
# 1080x1920 frame), NOT a number TikTok publishes; left 40 px is our own margin.
STILL_SAFE_916 = {"top": 160, "right": 120, "bottom": 400, "left": 40}
STILL_LAYOUTS = {
    # band: caption band y range; caption: font sizes tried in order (never smaller);
    # footer_h: footer strip at the bottom; sheet_h: cell height on the contact sheet.
    "appstore": {"size": (1290, 2796), "margin": 90, "band": (120, 700), "caption": (116, 106, 96),
                 "footer_fs": 44, "footer_h": 160, "radius": 48, "sheet_h": 900},
    "carousel": {"size": (1080, 1350), "margin": 80, "band": (40, 360), "caption": (88, 80, 72),
                 "footer_fs": 34, "footer_h": 90, "radius": 32, "sheet_h": 540},
    # 9:16 TikTok photo carousel. "safe": px kept free of text from each edge; text and the image
    # area live in x 40..960 (920 px wide, the same text width as "carousel", so captions that fit
    # there fit here), the caption band at y 180..500, the footer strip at y 1430..1520 (above the
    # bottom 400 px overlay). The bottom 400 px stay solid brand.bg. "format": baseline JPEG.
    "carousel916": {"size": (1080, 1920), "margin": 40, "band": (180, 500), "caption": (88, 80, 72),
                    "footer_fs": 34, "footer_h": 90, "radius": 32, "sheet_h": 768,
                    "safe": STILL_SAFE_916, "format": "jpeg", "jpeg_quality": 90},
}
STILL_DEFAULT_SIZES = ("appstore", "carousel")  # sizes when a set omits "sizes" (unchanged since r6)
STILL_MAX_OUTPUT_BYTES = 20 * 1024 * 1024  # TikTok photo limit (Zernio/TikTok spec): <= 20 MB per image


def still_ext(size: str) -> str:
    return "jpg" if STILL_LAYOUTS[size].get("format") == "jpeg" else "png"


def still_file(frame_name: str, size: str) -> str:
    """Output file name of one frame at one size: <frame>-<size>.png, or .jpg for JPEG layouts."""
    return f"{frame_name}-{size}.{still_ext(size)}"


def still_safe_rect(size: str) -> tuple[int, int, int, int]:
    """(x0, y0, x1, y1) where text may go: the layout's safe area, or the whole frame without one."""
    L = STILL_LAYOUTS[size]
    fw, fh = L["size"]
    s = L.get("safe")
    if not s:
        return 0, 0, fw, fh
    return s["left"], s["top"], fw - s["right"], fh - s["bottom"]


def still_geometry(size: str) -> dict:
    """Layout boxes of one still size. text_x: x range of captions, footer and image area;
    band / footer: y ranges; image: (x, y, w, h). Layouts without "safe" (appstore, carousel) keep the
    r6 geometry exactly: text_x = margin..width-margin, footer strip at the very bottom."""
    L = STILL_LAYOUTS[size]
    fw, fh = L["size"]
    m = L["margin"]
    s = L.get("safe")
    if s:
        tx0, tx1 = max(m, s["left"]), fw - max(m, s["right"])
        footer_bottom = fh - s["bottom"]
    else:
        tx0, tx1 = m, fw - m
        footer_bottom = fh
    footer = (footer_bottom - L["footer_h"], footer_bottom)
    top = L["band"][1] + STILL_GAP
    bottom = footer[0] - STILL_GAP
    return {"frame": (fw, fh), "text_x": (tx0, tx1), "band": tuple(L["band"]), "footer": footer,
            "image": (tx0, top, tx1 - tx0, bottom - top)}


def box_in_safe(size: str, box: tuple[int, int, int, int]) -> bool:
    """True if the (x0, y0, x1, y1) box lies inside the size's text safe area."""
    sx0, sy0, sx1, sy1 = still_safe_rect(size)
    x0, y0, x1, y1 = box
    return sx0 <= x0 and sy0 <= y0 and x1 <= sx1 and y1 <= sy1


def save_still(im, path: pathlib.Path, size: str) -> dict:
    """Save one rendered still in its layout's format; returns {file, format, width, height, bytes}.
    JPEG layouts: converted to RGB (no alpha), baseline (not progressive), quality from the layout."""
    L = STILL_LAYOUTS[size]
    if L.get("format") == "jpeg":
        im.convert("RGB").save(path, format="JPEG", quality=L.get("jpeg_quality", 90),
                               progressive=False, optimize=False)
        fmt = "JPEG"
    else:
        im.save(path, format="PNG", optimize=True)
        fmt = "PNG"
    n = path.stat().st_size
    if L.get("format") == "jpeg" and n > STILL_MAX_OUTPUT_BYTES:
        raise RuntimeError(f"{path.name} is {n} bytes, over the {STILL_MAX_OUTPUT_BYTES} byte limit")
    return {"file": path.name, "format": fmt, "width": im.size[0], "height": im.size[1], "bytes": n}


# Truth guard for still captions and footers (folded text: no harakat, casefolded).
# cs-ar-005 failed on a daily-use claim; no health/medical outcome claims; never "free".
STILL_FORBIDDEN = END_CARD_FORBIDDEN + (
    re.compile("كل يوم"), re.compile("يومي"),            # every day / daily (يومي، يومية، يوميا، اليومي)
    re.compile(r"\bdaily\b", re.IGNORECASE), re.compile(r"every\s*day", re.IGNORECASE),
    re.compile("quotidien|chaque jour", re.IGNORECASE),
    # health, treatment, cure (not "طبي": it is inside تطبيق, "app")
    re.compile("صحة|صحت|علاج|شفاء|يشفي|الطبية|طبيا"),
    re.compile(r"\b(health|healthy|cure|cured|treat|treatment|medical)\b", re.IGNORECASE),
    # French: matched on folded text, which has no accents ("santé" -> "sante"), so write the
    # patterns unaccented; the old "santé|guérir" could never match (mm-fr-stills-001, 7 Dec).
    # Word starts, so "apaisante" / "reposante" are not refused.
    re.compile(r"\bsante\b|\bguerir|\btraitement|\bmedical", re.IGNORECASE),
)


def check_still_claims(text: str, what: str) -> None:
    folded = _fold(text)
    for pat in STILL_FORBIDDEN:
        m = pat.search(folded)
        if m:
            raise StoryboardError(f'{what} must not say "{m.group(0)}" (still truth guard: no "free", no '
                                  "daily-use claim, no health or medical outcome claim)")


def still_set_sha(set_path: pathlib.Path, frame_paths: list[pathlib.Path]) -> str:
    parts = [[p.name, sha256_bytes(p.read_bytes())] for p in [set_path] + frame_paths]
    return sha256_bytes(json.dumps(parts).encode("utf-8"))


def validate_still_set(set_path: pathlib.Path, repo: pathlib.Path) -> tuple[dict, str]:
    try:
        s = json.loads(set_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise StoryboardError(f"not valid UTF-8 JSON: {exc}")
    if not isinstance(s, dict):
        raise StoryboardError("still set must be a JSON object")
    check_keys(s, STILL_SET_KEYS, "still set")
    if s.get("schema") != 1:
        raise StoryboardError('"schema": 1 is required')
    app, sid = s.get("app"), s.get("id")
    if not (isinstance(app, str) and SLUG.match(app)):
        raise StoryboardError("app must be a lowercase slug (a-z, 0-9, -)")
    if not (isinstance(sid, str) and SLUG.match(sid)):
        raise StoryboardError("id must be a lowercase slug (a-z, 0-9, -)")
    rel = set_path.resolve().relative_to((repo / "content").resolve())
    if rel.parts[0] != app:
        raise StoryboardError(f'app "{app}" does not match its folder content/{rel.parts[0]}/')
    lang = s.get("lang", "en")

    brand = dict(DEFAULT_BRAND)
    b = s.get("brand") or {}
    if not isinstance(b, dict):
        raise StoryboardError("brand must be an object")
    check_keys(b, set(DEFAULT_BRAND), "brand")
    for k, v in b.items():
        if k.startswith("_"):
            continue
        if not (isinstance(v, str) and HEX.match(v)):
            raise StoryboardError(f"brand.{k} must be a #rrggbb colour")
        brand[k] = v

    sizes = s.get("sizes", list(STILL_DEFAULT_SIZES))  # carousel916 only when a set asks for it
    if not (isinstance(sizes, list) and sizes and all(x in STILL_LAYOUTS for x in sizes)
            and len(set(sizes)) == len(sizes)):
        raise StoryboardError(f"sizes must be a non-empty list of {sorted(STILL_LAYOUTS)}")

    # Footer: one line on every frame; same guard as the video end card (subscription word, never free).
    footer = text_field(s.get("footer"), "footer", 70, True)
    if "\n" in footer:
        raise StoryboardError("footer must be one line")
    check_end_card_claims(lang, [footer])
    check_still_claims(footer, "footer")

    frame_paths = sorted(set_path.parent.glob("frame-*.json"))
    if not 1 <= len(frame_paths) <= STILL_MAX_FRAMES:
        raise StoryboardError(f"a still set needs 1 to {STILL_MAX_FRAMES} frame-*.json files "
                              f"(found {len(frame_paths)})")
    frames = []
    for fp in frame_paths:
        name = fp.stem
        if not SLUG.match(name):
            raise StoryboardError(f"{fp.name}: frame file name must be a slug like frame-01.json")
        try:
            f = json.loads(fp.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise StoryboardError(f"{fp.name}: not valid UTF-8 JSON: {exc}")
        if not isinstance(f, dict):
            raise StoryboardError(f"{fp.name} must be a JSON object")
        check_keys(f, STILL_FRAME_KEYS, fp.name)
        if f.get("schema", 1) != 1:
            raise StoryboardError(f'{fp.name}: "schema" must be 1')
        text = text_field(f.get("text"), f"{fp.name}.text", 140, True)
        check_still_claims(text, f"{fp.name}.text")
        if "image" not in f and sizes == ["carousel916"]:
            if "crop" in f:
                raise StoryboardError(f"{fp.name}.crop requires an image")
            frames.append({"name": name, "file": fp, "image": None, "text": text, "crop": None, "fit": {}})
            continue
        image = text_field(f.get("image"), f"{fp.name}.image", 2000, True)
        crop = f.get("crop")
        if crop is None:
            if is_store_screenshot(image):
                raise StoryboardError(f"{fp.name}.crop is required for App Store screenshots (mzstatic.com): "
                                      "[x0, y0, x1, y1], 0..1, the phone screen only, below the store headline")
            crop = [0.0, 0.0, 1.0, 1.0]
        if not (isinstance(crop, list) and len(crop) == 4):
            raise StoryboardError(f"{fp.name}.crop must be [x0, y0, x1, y1] with values 0..1")
        x0, y0, x1, y1 = (number(v, f"{fp.name}.crop[{k}]", 0, 1) for k, v in enumerate(crop))
        if x1 - x0 < 0.05 or y1 - y0 < 0.05:
            raise StoryboardError(f"{fp.name}.crop must have x1 > x0 and y1 > y0 (at least 0.05 apart)")
        frames.append({"name": name, "file": fp, "image": image, "text": text, "crop": (x0, y0, x1, y1),
                       "fit": {}})
    spec = {"app": app, "id": sid, "lang": lang, "brand": brand, "sizes": sizes, "footer": footer,
            "frames": frames}
    return spec, still_set_sha(set_path, frame_paths)


def render_still(frame: dict, img: pathlib.Path | None, size: str, spec: dict, rt: RtlText,
                 work: pathlib.Path):
    """One frame at one size as an RGB Pillow image."""
    Image, ImageDraw = rt.Image, rt.ImageDraw
    L = STILL_LAYOUTS[size]
    fw, fh = L["size"]
    g = still_geometry(size)
    tx0, tx1 = g["text_x"]
    tw, tcx = tx1 - tx0, (tx0 + tx1) // 2
    brand = spec["brand"]
    canvas = Image.new("RGBA", (fw, fh), hex_rgb(brand["bg"]) + (255,))

    if img is None:
        _, sy0, _, sy1 = still_safe_rect(size)
        band = (sy0, sy1)
    else:
        band = L["band"]
        # Image area: below the caption band, above the footer strip; source cropped, `contain`, rounded.
        ax, top, aw, ah = g["image"]
        with Image.open(img) as src:
            src = src.convert("RGB")
            x0, y0, x1, y1 = frame["crop"]
            sw, sh = src.size
            src = src.crop((round(x0 * sw), round(y0 * sh), round(x1 * sw), round(y1 * sh)))
        scale = min(aw / src.width, ah / src.height)
        nw, nh = max(1, round(src.width * scale)), max(1, round(src.height * scale))
        src = src.resize((nw, nh), Image.Resampling.LANCZOS)
        mask = Image.new("L", (nw, nh), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, nw - 1, nh - 1), radius=L["radius"], fill=255)
        canvas.paste(src, (ax + (aw - nw) // 2, top + (ah - nh) // 2), mask)

    # Caption: same shaped-PNG path as the video (rtl_caption_items), centred in text_x (the frame
    # centre for appstore/carousel, the safe-area centre for carousel916).
    fs, lines = frame["fit"][size]
    tag = f"{frame['name']}-{size}"
    text_boxes = []  # ink boxes (without the transparent END_PAD margin) for the safe-area check
    for it in rtl_caption_items(lines, fs, band, rt, work, tag, max_w=tw, cx=tcx, min_x=tx0):
        with Image.open(it["png"]) as layer:
            pos = (max(0, it["x"]), max(0, it["y"]))
            canvas.alpha_composite(layer.convert("RGBA"), pos)
            text_boxes.append((f"caption {tag}", (pos[0] + END_PAD, pos[1] + END_PAD,
                                                  pos[0] + layer.width - END_PAD, pos[1] + layer.height - END_PAD)))

    # Footer: one muted line, centred in the footer strip.
    line = spec["footer"]
    f, direction = rt.pick(line, L["footer_fs"], f"footer ({size})")
    l, t, r, b = rt.ink_box(f, line, direction)
    if r - l > tw:
        raise StoryboardError(f"footer is {r - l}px wide at {size} (max {tw}px); shorten it")
    png = work / f"footer-{tag}.png"
    rt.write_png(png, line, f, direction, (r - l + 2 * END_PAD, b - t + 2 * END_PAD),
                 (END_PAD - l, END_PAD - t), hex_rgb(brand["muted"]))
    y_strip = g["footer"][0]
    fx, fy = tcx - (r - l) // 2 - END_PAD, y_strip + (L["footer_h"] - (b - t)) // 2 - END_PAD
    with Image.open(png) as layer:
        canvas.alpha_composite(layer.convert("RGBA"), (fx, fy))
    text_boxes.append((f"footer {tag}", (fx + END_PAD, fy + END_PAD, fx + END_PAD + (r - l), fy + END_PAD + (b - t))))
    if L.get("safe"):  # carousel916: no text under TikTok's overlays
        for what, box in text_boxes:
            if not box_in_safe(size, box):
                raise StoryboardError(f"{what} at {box} leaves the {size} safe area {still_safe_rect(size)}; "
                                      "shorten the text")
    out = canvas.convert("RGB")
    if out.size != (fw, fh):
        raise RuntimeError(f"still {tag} is {out.size}, expected {fw}x{fh}")
    return out


def write_still_sheet(out_dir: pathlib.Path, spec: dict, out_png: pathlib.Path, rt: RtlText) -> None:
    """Contact sheet: one row per size, every frame in order, each cell labelled."""
    Image, ImageDraw, ImageFont = rt.Image, rt.ImageDraw, rt.ImageFont
    pad, label_h = 16, 44
    rows = []
    for size in spec["sizes"]:
        cell_h = STILL_LAYOUTS[size]["sheet_h"]
        cells = []
        for fr in spec["frames"]:
            with Image.open(out_dir / still_file(fr["name"], size)) as im:
                w, h = im.size
                cells.append((f"{fr['name']} {size} {w}x{h}",
                              im.convert("RGB").resize((round(w * cell_h / h), cell_h), Image.Resampling.LANCZOS)))
        rows.append(cells)
    width = max(sum(c.width for _, c in row) + pad * (len(row) + 1) for row in rows)
    height = sum(label_h + row[0][1].height + pad for row in rows) + pad
    sheet = Image.new("RGB", (width, height), (17, 17, 17))
    latin = next((p for p in rt.ltr_fonts if p), None)
    font = ImageFont.truetype(latin, 24) if latin else None
    d = ImageDraw.Draw(sheet)
    y = pad
    for row in rows:
        x = pad
        for label, c in row:
            if font:
                d.text((x, y + 8), label, fill=(255, 221, 0), font=font)
            sheet.paste(c, (x, y + label_h))
            x += c.width + pad
        y += label_h + row[0][1].height + pad
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png, format="PNG", optimize=True)
    if not out_png.is_file() or out_png.stat().st_size == 0:
        raise RuntimeError(f"contact sheet missing after render: {out_png.name}")


def render_still_set(set_path: pathlib.Path, repo: pathlib.Path, work_root: pathlib.Path, force: bool,
                     font_override: str | None, branch: str, posters: pathlib.Path) -> dict:
    spec, set_sha = validate_still_set(set_path, repo)
    app, sid = spec["app"], spec["id"]
    folder = f"media/{app}/stills/{sid}"
    out_dir = repo / folder
    rec_path = out_dir / "record.json"
    names = [still_file(fr["name"], size) for fr in spec["frames"] for size in spec["sizes"]]
    result = {"kind": "stills", "app": app, "id": sid, "still_set": set_path.relative_to(repo).as_posix(),
              "folder": folder, "frames": len(spec["frames"]), "sizes": spec["sizes"]}

    rt = make_rtl_text(find_font(True, font_override), rtl_language(spec["lang"]))
    if rt is None:
        raise StoryboardError("still mode needs Pillow with libraqm (Arabic shaping); this runner has none")

    def measure(line: str, fs: int) -> float:
        f, direction = rt.pick(line, fs, "caption")
        l, _, r, _ = rt.ink_box(f, line, direction)
        return r - l

    for fr in spec["frames"]:  # fit every caption in pixels before any download
        for size in spec["sizes"]:
            L = STILL_LAYOUTS[size]
            tx0, tx1 = still_geometry(size)["text_x"]  # carousel916: 920 px inside the safe area
            sizes = STILL_TEXT_ONLY_SIZES if fr["image"] is None else L["caption"]
            fr["fit"][size] = fit_caption(fr["text"], measure, f"{fr['file'].name}.text ({size})",
                                          sizes=sizes, max_w=tx1 - tx0)

    cached = False
    if not force and rec_path.exists() and all((out_dir / n).is_file() for n in names):
        try:
            old = json.loads(rec_path.read_text(encoding="utf-8"))
            cached = old.get("set_sha256") == set_sha and old.get("renderer_version") == STILL_RENDERER_VERSION
        except (ValueError, OSError):
            cached = False

    if not cached:
        work = work_root / f"stills-{app}-{sid}"
        if work.exists():
            shutil.rmtree(work)
        work.mkdir(parents=True)
        cache = work_root / "_cache"
        cache.mkdir(exist_ok=True)
        rendered, sources = {}, []
        for fr in spec["frames"]:
            img, src = None, None
            if fr["image"] is not None:
                img, src = fetch_image(fr["image"], set_path.parent, repo, cache)
            sources.append(src)
            for size in spec["sizes"]:
                log(f"  still {fr['name']} {size}")
                rendered[still_file(fr["name"], size)] = (render_still(fr, img, size, spec, rt, work), size)
        if out_dir.exists():
            shutil.rmtree(out_dir)  # frames removed from the set disappear from the branch too
        out_dir.mkdir(parents=True)
        for n, (im, size) in rendered.items():
            save_still(im, out_dir / n, size)  # PNG, or baseline JPEG for carousel916
        record = {
            "app": app, "id": sid, "lang": spec["lang"], "still_set": result["still_set"],
            "set_sha256": set_sha, "renderer_version": STILL_RENDERER_VERSION,
            "rendered_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "rendered_from_branch": branch, "fonts": rt.used, "text_engine": "pillow-raqm",
            "footer": spec["footer"],
            "sizes": {s: "x".join(map(str, STILL_LAYOUTS[s]["size"])) for s in spec["sizes"]},
            "frames": [{"name": fr["name"], "source": src, "text": fr["text"], "crop": fr["crop"],
                        "caption": {s: {"px": fr["fit"][s][0], "lines": fr["fit"][s][1]} for s in spec["sizes"]},
                        "files": [still_file(fr["name"], s) for s in spec["sizes"]]}
                       for fr, src in zip(spec["frames"], sources)],
        }
        rec_path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        shutil.rmtree(work, ignore_errors=True)

    # Every run: contact sheet + full-size JPEG previews into posters/ (published to ci-results).
    sheet = f"{app}-{sid}.contact.png"
    write_still_sheet(out_dir, spec, posters / sheet, rt)
    previews, outputs = [], []
    for n in names:
        pv = f"{app}-{sid}-{n.rsplit('.', 1)[0]}.jpg"
        with rt.Image.open(out_dir / n) as im:
            # width, height and bytes of every output file (rendered now or cached) for report.json
            outputs.append({"file": f"{folder}/{n}", "format": im.format, "mode": im.mode,
                            "width": im.size[0], "height": im.size[1],
                            "bytes": (out_dir / n).stat().st_size})
            im.convert("RGB").save(posters / pv, format="JPEG", quality=90)
        previews.append(pv)
    result.update(status="unchanged" if cached else "rendered", contact_sheet=sheet, files=names,
                  previews=previews, outputs=outputs)
    return result


# --------------------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--branch", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--font", default=None)
    args = ap.parse_args()

    repo = pathlib.Path(args.repo).resolve()
    work_root = pathlib.Path(args.work).resolve()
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
    boards = sorted(content.rglob("storyboard.json")) if content.is_dir() else []
    sets = sorted(content.rglob(STILL_SET_FILE)) if content.is_dir() else []
    shaping = drawtext_supports_shaping()
    log(f"render-shorts v{RENDERER_VERSION}: {len(boards)} storyboard(s), {len(sets)} still set(s); "
        f"drawtext text shaping: {shaping}")
    posters = report / "posters"  # poster copies and contact sheets, published to ci-results
    posters.mkdir(exist_ok=True)

    results, seen = [], {}
    for sb_path in boards:
        rel = sb_path.relative_to(repo).as_posix()
        log(f"- {rel}")
        try:
            # Peek at the id first so duplicates fail clearly instead of overwriting each other.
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
            reason = hold_reason(peek)
            if reason:  # out of the render set on purpose; schema-checked only, never rendered
                try:
                    validate(peek, sb_path, repo)
                    check = "ok"
                except Exception as exc:  # a held storyboard never fails the run
                    check = f"would be invalid: {exc}"
                results.append({"storyboard": rel, "status": "held", "hold": reason, "schema_check": check})
                log(f"  HELD (not rendered): {reason} [schema check: {check}]")
                continue
            r = render_storyboard(sb_path, repo, work_root, args.force, args.font, shaping, args.branch, posters)
            log(f"  {r['status']}: {r['video']} ({r.get('size_bytes', 0)} bytes, {r.get('duration_s')}s)")
        except StoryboardError as exc:
            r = {"storyboard": rel, "status": "invalid", "error": str(exc)}
            log(f"  INVALID: {exc}")
        except Exception as exc:  # keep rendering the others
            r = {"storyboard": rel, "status": "failed", "error": str(exc)[-1500:]}
            log(f"  FAILED: {exc}")
        results.append(r)

    # Still sets (r6): content/<app>/<set id>/still-set.json + frame-*.json -> PNG stills.
    for set_path in sets:
        rel = set_path.relative_to(repo).as_posix()
        log(f"- {rel}")
        try:
            try:
                peek = json.loads(set_path.read_text(encoding="utf-8"))
                key = (peek.get("app"), peek.get("id")) if isinstance(peek, dict) else None
            except (ValueError, UnicodeDecodeError):
                peek, key = None, None
            if args.only and (not key or key[1] != args.only):
                continue
            if key and key in seen:  # shared namespace: contact sheet names are <app>-<id>.contact.png
                raise StoryboardError(f"duplicate app/id {key[0]}/{key[1]} (also in {seen[key]})")
            if key:
                seen[key] = rel
            reason = hold_reason(peek)
            if reason:
                try:
                    validate_still_set(set_path, repo)
                    check = "ok"
                except Exception as exc:
                    check = f"would be invalid: {exc}"
                results.append({"storyboard": rel, "status": "held", "hold": reason, "schema_check": check})
                log(f"  HELD (not rendered): {reason} [schema check: {check}]")
                continue
            r = render_still_set(set_path, repo, work_root, args.force, args.font, args.branch, posters)
            log(f"  {r['status']}: {r['folder']} ({len(r['files'])} files)")
        except StoryboardError as exc:
            r = {"storyboard": rel, "status": "invalid", "error": str(exc)}
            log(f"  INVALID: {exc}")
        except Exception as exc:
            r = {"storyboard": rel, "status": "failed", "error": str(exc)[-1500:]}
            log(f"  FAILED: {exc}")
        results.append(r)

    # Report for the workflow summary and ci-results.
    rows = []
    for r in results:
        if r.get("kind") == "stills" and r["status"] in ("rendered", "unchanged"):
            raw = (f"https://raw.githubusercontent.com/{REPO_SLUG}/{args.branch}/{r['folder']}/" if args.branch else "")
            rows.append(f"| {r['status']} | `{r['still_set']}` | {r['frames']} stills × {', '.join(r['sizes'])} | "
                        f"{len(r['files'])} files ({', '.join(sorted({n.rsplit('.', 1)[1].upper() for n in r['files']}))}) | [contact sheet](posters/{r['contact_sheet']}) · previews "
                        f"posters/{r['app']}-{r['id']}-*.jpg | (stills: not on the site) | {raw} | |")
        elif r["status"] in ("rendered", "unchanged"):
            src = repo / r["poster"]
            if src.exists():
                shutil.copyfile(src, posters / f"{r['app']}-{r['id']}.jpg")
            raw = (f"https://raw.githubusercontent.com/{REPO_SLUG}/{args.branch}/{r['video']}" if args.branch else "")
            warn = "; ".join(r.get("warnings", [])).replace("|", "/")
            rows.append(f"| {r['status']} | `{r['storyboard']}` | {r.get('duration_s')} s | "
                        f"{r.get('size_bytes', 0) / 1048576:.2f} MB | [poster](posters/{r['app']}-{r['id']}.jpg) · "
                        f"[contact sheet](posters/{r['contact_sheet']}) | {SITE_BASE}/{r['video']} | {raw} | {warn} |")
        elif r["status"] == "held":
            note = f"held, not rendered, do not publish: {r['hold']} (schema check: {r['schema_check']})"
            rows.append(f"| held | `{r['storyboard']}` | | | | {note.replace('|', '/')[:400]} | | |")
        else:
            rows.append(f"| **{r['status']}** | `{r['storyboard']}` | | | | {r.get('error', '').replace('|', '/')[:300]} | | |")
    ok = all(r["status"] in ("rendered", "unchanged", "held") for r in results)
    body = ["## render-shorts", "",
            f"- Storyboards: {len(results)}; rendered {sum(r['status'] == 'rendered' for r in results)}, "
            f"unchanged {sum(r['status'] == 'unchanged' for r in results)}, "
            f"held {sum(r['status'] == 'held' for r in results)}, "
            f"invalid/failed {sum(r['status'] in ('invalid', 'failed') for r in results)}",
            f"- Result: {'success' if ok else 'failure'}",
            "- Site URLs go live only after the branch is integrated into `operator/pages`; "
            "until then use the branch (raw) URL.", "",
            "- Review: judge each clip on its contact sheet by `content/REVIEW-RULE.md` (never on the poster alone).", "",
            "| Status | Storyboard | Duration | Size | Review images | Site URL (after integrate) | Branch URL | Warnings |",
            "|---|---|---|---|---|---|---|---|"] + rows + [""]
    (report / "body.md").write_text("\n".join(body), encoding="utf-8")
    (report / "report.json").write_text(json.dumps({"renderer_version": RENDERER_VERSION, "ok": ok,
                                                    "results": results}, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
