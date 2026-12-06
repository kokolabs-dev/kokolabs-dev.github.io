#!/usr/bin/env python3
"""render-shorts: turn every content/**/storyboard.json into a short vertical video.

Output per storyboard (repo-relative):
  media/<app>/<id>.mp4   1080x1920, 30 fps, H.264 + AAC, under 8 MB
  media/<app>/<id>.jpg   poster frame (first shot, caption visible)
  media/<app>/<id>.json  render record: storyboard hash, sources, sizes, music credit

Unchanged storyboards (same storyboard sha256 and renderer version, files present)
are skipped, so re-runs do not add new binaries to git history. --force re-renders.

Stdlib only for left-to-right text. Needs ffmpeg, ffprobe (and fc-match, optional) on PATH.
Right-to-left (Arabic) storyboards additionally need Pillow built with libraqm (HarfBuzz +
FriBiDi): their captions and end-card text are shaped into transparent PNGs and composited
with ffmpeg overlay. Without raqm (and without drawtext text_shaping) they fail closed.
Storyboard format: content/README.md.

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
import subprocess
import sys
import textwrap
import time
import unicodedata
import urllib.parse
import urllib.request

RENDERER_VERSION = "1"
# Cache-key salt for right-to-left storyboards only (Latin keeps RENDERER_VERSION "1").
RTL_RENDER_SALT = "rtl-raqm-1"

W, H, FPS = 1080, 1920, 30
SS = 2                       # supersampling of the still before zoompan (smoother motion)
MAX_BYTES = 8 * 1024 * 1024  # hard limit per video
BUDGET_BYTES = int(7.2 * 1024 * 1024)  # what the bitrate is planned for

# Safe area for TikTok / Reels / Shorts UI: top tabs, right-hand buttons, bottom caption bar.
SAFE_L, SAFE_R, SAFE_T, SAFE_B = 60, 140, 220, 480
CX = (SAFE_L + (W - SAFE_R)) // 2  # horizontal centre of the safe area (500)

XFADE = 0.3                  # crossfade between shots, seconds
CAPTION_FS = 60
CAPTION_BW = 22              # padding of the caption box
CAPTION_WRAP = 22            # characters per caption line
CAPTION_PITCH = int(CAPTION_FS * 1.25) + 2 * CAPTION_BW + 8
MAX_LINES = 4

MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_MUSIC_BYTES = 15 * 1024 * 1024
SITE_BASE = "https://kokolabs-dev.github.io"
REPO_SLUG = "kokolabs-dev/kokolabs-dev.github.io"

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
SAFE_PATH = re.compile(r"^[A-Za-z0-9_./-]+$")
RTL = re.compile("[֐-ࣿיִ-﷿ﹰ-﻿]")

DEFAULT_BRAND = {
    "bg": "#1c1917",          # end card background
    "accent": "#c2410c",      # bar on the end card
    "caption_bg": "#111111",  # caption box (drawn at 85% opacity)
    "text": "#ffffff",
    "muted": "#e7e5e4",
}

TOP_KEYS = {"schema", "app", "id", "lang", "brand", "shots", "end_card", "music", "notes"}
SHOT_KEYS = {"image", "duration", "text", "text_position", "zoom", "pan", "fit", "notes"}
END_KEYS = {"app_name", "store_line", "url_line", "duration"}
MUSIC_KEYS = {"path", "credit", "license", "source_url"}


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

    shots_in = sb.get("shots")
    if not (isinstance(shots_in, list) and 1 <= len(shots_in) <= 12):
        raise StoryboardError("shots must be a list of 1 to 12 shots")
    shots = []
    for i, s in enumerate(shots_in):
        where = f"shots[{i}]"
        if not isinstance(s, dict):
            raise StoryboardError(f"{where} must be an object")
        check_keys(s, SHOT_KEYS, where)
        image = text_field(s.get("image"), f"{where}.image", 2000, True)
        dur = number(s.get("duration", 3.0), f"{where}.duration", 1.0, 10.0)
        text = text_field(s.get("text"), f"{where}.text", 140, False)
        pos = s.get("text_position", "bottom")
        if pos not in ("top", "middle", "bottom"):
            raise StoryboardError(f"{where}.text_position must be top, middle or bottom")
        fit = s.get("fit", "contain")
        if fit not in ("contain", "cover"):
            raise StoryboardError(f"{where}.fit must be contain or cover")
        z = s.get("zoom") or {}
        if not isinstance(z, dict):
            raise StoryboardError(f"{where}.zoom must be an object {{from, to}}")
        zf = number(z.get("from", 1.0), f"{where}.zoom.from", 1.0, 1.6)
        zt = number(z.get("to", 1.06), f"{where}.zoom.to", 1.0, 1.6)
        p = s.get("pan") or {}
        if not isinstance(p, dict):
            raise StoryboardError(f"{where}.pan must be an object {{from, to}}")
        pf = point(p.get("from", [0.5, 0.5]), f"{where}.pan.from")
        pt = point(p.get("to", list(pf)), f"{where}.pan.to")
        lines = wrap(text, CAPTION_WRAP, MAX_LINES, f"{where}.text") if text else []
        shots.append({"image": image, "duration": dur, "lines": lines, "text": text,
                      "position": pos, "fit": fit, "zoom": (zf, zt), "pan": (pf, pt)})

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

    music = sb.get("music")
    if music is not None:
        if not isinstance(music, dict):
            raise StoryboardError("music must be null or an object")
        check_keys(music, MUSIC_KEYS, "music")
        for k in sorted(MUSIC_KEYS):
            text_field(music.get(k), f"music.{k}", 500, True)
        # Royalty-free music only, with credit and licence recorded; local files only.

    total = sum(s["duration"] for s in shots) + end["duration"] - XFADE * len(shots)
    if not 5.0 <= total <= 60.0:
        raise StoryboardError(f"total duration {total:.1f}s must be between 5 and 60 seconds")

    all_text = " ".join([s["text"] for s in shots] + [e.get("app_name") or "", e.get("store_line") or "", e.get("url_line") or ""])
    return {"app": app, "id": sid, "lang": sb.get("lang", "en"), "brand": brand, "shots": shots,
            "end": end, "music": music, "total": total, "rtl": bool(RTL.search(all_text))}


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

    def ink_box(self, f, line: str, direction: str) -> tuple[int, int, int, int]:
        d = self.ImageDraw.Draw(self.Image.new("L", (1, 1)))
        return tuple(int(v) for v in d.textbbox((0, 0), line, font=f, anchor="ls", direction=direction,
                                                 language=self.language if direction == "rtl" else None))

    def write_png(self, path: pathlib.Path, line: str, f, direction: str, size: tuple[int, int],
                  baseline: tuple[int, int], fill: tuple[int, int, int], box: tuple[int, int, int] | None = None) -> None:
        # Text layer starts as the text colour at alpha 0, so antialiased edges carry no dark fringe.
        layer = self.Image.new("RGBA", size, fill + (0,))
        self.ImageDraw.Draw(layer).text(baseline, line, font=f, fill=fill + (255,), anchor="ls", direction=direction,
                                        language=self.language if direction == "rtl" else None)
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


def rtl_caption_items(lines: list[str], position: str, rt: RtlText, brand: dict, work: pathlib.Path, tag: str) -> list[dict]:
    """Caption lines as PNGs (box included), placed like the drawtext captions: centred in the
    safe area, box top = text top - CAPTION_BW, fade-in min(1, t/0.35)."""
    if not lines:
        return []
    shaped = []
    for li, line in enumerate(lines):
        f, direction = rt.pick(line, CAPTION_FS, f"shot {tag} caption line {li + 1}")
        shaped.append((line, f, direction, rt.ink_box(f, line, direction)))
    asc = max(1, max(-bb[1] for *_, bb in shaped))   # same box height for every line of the block
    desc = max(0, max(bb[3] for *_, bb in shaped))
    box_h = asc + desc + 2 * CAPTION_BW
    pitch = max(CAPTION_PITCH, box_h + 8)             # Arabic ascenders/descenders: never overlap boxes
    n = len(lines)
    block = n * pitch
    if position == "top":
        y0 = SAFE_T + CAPTION_BW
    elif position == "middle":
        y0 = (H - block) // 2
    else:
        y0 = H - SAFE_B - block
    max_w = W - SAFE_L - SAFE_R
    items = []
    for li, (line, f, direction, (l, t, r, b)) in enumerate(shaped):
        box_w = (r - l) + 2 * CAPTION_BW
        if box_w > max_w:
            raise StoryboardError(f"shot {tag} caption line {li + 1} is {box_w}px wide with its box "
                                  f"(safe area {max_w}px); shorten it")
        png = work / f"cap-{tag}-{li}.png"
        rt.write_png(png, line, f, direction, (box_w, box_h), (CAPTION_BW - l, CAPTION_BW + asc),
                     hex_rgb(brand["text"]), box=hex_rgb(brand["caption_bg"]))
        items.append({"png": png, "x": max(SAFE_L, CX - box_w // 2), "y": y0 - CAPTION_BW + li * pitch,
                      "fade_st": 0.0, "fade_d": 0.35})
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
             box: str | None = None, alpha: str | None = None) -> str:
    parts = [f"fontfile={font}", f"textfile={textfile}", "expansion=none",
             f"fontsize={fs}", f"fontcolor={color}", f"x='{x}'", f"y={y}"]
    if box:
        parts += ["box=1", f"boxcolor={box}", f"boxborderw={CAPTION_BW}"]
    if alpha:
        parts.append(f"alpha='{alpha}'")
    return "drawtext=" + ":".join(parts)


def write_text(path: pathlib.Path, text: str) -> pathlib.Path:
    path.write_text(text, encoding="utf-8")  # no trailing newline: drawtext would draw an empty line
    return path


def caption_filters(lines: list[str], position: str, font: str, brand: dict, work: pathlib.Path, tag: str) -> list[str]:
    if not lines:
        return []
    n = len(lines)
    block = n * CAPTION_PITCH
    if position == "top":
        y0 = SAFE_T + CAPTION_BW
    elif position == "middle":
        y0 = (H - block) // 2
    else:
        y0 = H - SAFE_B - block
    out = []
    for li, line in enumerate(lines):
        tf = write_text(work / f"cap-{tag}-{li}.txt", line)
        out.append(drawtext(font, tf, CAPTION_FS, ffcolor(brand["text"]),
                            f"max({SAFE_L + CAPTION_BW},{CX}-text_w/2)", y0 + li * CAPTION_PITCH,
                            box=ffcolor(brand["caption_bg"], 0.85), alpha="min(1,t/0.35)"))
    return out


def render_shot(i: int, shot: dict, img: pathlib.Path, work: pathlib.Path, font: str, brand: dict,
                rtl: RtlText | None = None) -> tuple[pathlib.Path, float]:
    sw, sh = W * SS, H * SS
    still = work / f"still-{i}.png"
    if shot["fit"] == "cover":
        fg = f"scale={sw}:{sh}:force_original_aspect_ratio=increase:flags=lanczos,crop={sw}:{sh}"
    else:
        fg = f"scale={sw}:{sh}:force_original_aspect_ratio=decrease:flags=lanczos"
    fc = (f"[0:v]format=rgb24,split=2[a][b];"
          f"[a]scale={sw}:{sh}:force_original_aspect_ratio=increase:flags=bilinear,crop={sw}:{sh},"
          f"boxblur=40:2,eq=brightness=-0.15:saturation=0.85[bg];"
          f"[b]{fg}[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,format=rgb24[out]")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(img),
         "-filter_complex", fc, "-map", "[out]", "-frames:v", "1", str(still)])

    n = max(2, round(shot["duration"] * FPS))
    d = n - 1
    ease = f"(on/{d})*(on/{d})*(3-2*(on/{d}))"  # smoothstep: gentle start and stop
    zf, zt = shot["zoom"]
    (fx0, fy0), (fx1, fy1) = shot["pan"]
    z = f"{zf:.5f}+({zt - zf:.5f})*{ease}"
    x = f"(iw-iw/zoom)*({fx0:.5f}+({fx1 - fx0:.5f})*{ease})"
    y = f"(ih-ih/zoom)*({fy0:.5f}+({fy1 - fy0:.5f})*{ease})"
    vf = [f"zoompan=z='{z}':x='{x}':y='{y}':d={n}:s={W}x{H}:fps={FPS}", "setsar=1"]
    if rtl is not None:  # right-to-left only: shaped caption PNGs composited with overlay
        items = rtl_caption_items(shot["lines"], shot["position"], rtl, brand, work, str(i))
        inputs, graph = overlay_graph(vf, items, ["format=yuv420p"])
        clip = work / f"clip-{i}.mp4"
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(still)] + inputs
            + ["-filter_complex", graph, "-map", "[out]",
               "-frames:v", str(n), "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
               "-pix_fmt", "yuv420p", str(clip)])
        return clip, n / FPS
    vf += caption_filters(shot["lines"], shot["position"], font, brand, work, str(i))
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


def assemble(clips: list[tuple[pathlib.Path, float]], music: pathlib.Path | None, out: pathlib.Path) -> tuple[float, int, int]:
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    for c, _ in clips:
        cmd += ["-i", str(c)]
    if music:
        cmd += ["-i", str(music)]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]  # silent track: some apps reject video-only files
    fc = [f"[{k}:v]settb=AVTB,fps={FPS},format=yuv420p[s{k}]" for k in range(len(clips))]
    prev, acc = "s0", clips[0][1]
    for k in range(1, len(clips)):
        fc.append(f"[{prev}][s{k}]xfade=transition=fade:duration={XFADE}:offset={acc - XFADE:.4f}[x{k}]")
        prev = f"x{k}"
        acc += clips[k][1] - XFADE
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


def render_storyboard(sb_path: pathlib.Path, repo: pathlib.Path, work_root: pathlib.Path, force: bool,
                      font_override: str | None, shaping: bool, branch: str) -> dict:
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

    if not force and mp4.exists() and jpg.exists() and meta_path.exists():
        try:
            old = json.loads(meta_path.read_text(encoding="utf-8"))
            if old.get("storyboard_sha256") == sb_sha and old.get("renderer_version") == renderer_version(spec["rtl"]):
                result.update(status="unchanged", size_bytes=mp4.stat().st_size, duration_s=old.get("output", {}).get("duration_s"))
                return result
        except (ValueError, OSError):
            pass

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
    total, size, crf = assemble(clips, music_file, out)
    output = verify(out, total)
    poster = work / "poster.jpg"
    t_poster = min(spec["shots"][0]["duration"] * 0.6, 2.0)
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t_poster:.3f}", "-i", str(out),
         "-frames:v", "1", "-q:v", "3", str(poster)])

    media.mkdir(parents=True, exist_ok=True)
    shutil.move(str(out), mp4)
    shutil.move(str(poster), jpg)
    output.update(size_bytes=size, crf=crf, poster_bytes=jpg.stat().st_size)
    meta = {
        "app": app, "id": sid, "lang": spec["lang"],
        "storyboard": result["storyboard"], "storyboard_sha256": sb_sha,
        "renderer_version": renderer_version(spec["rtl"]),
        "rendered_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "rendered_from_branch": branch,
        "font": os.path.basename(font),
        "output": output,
        "shots": [{"source": s, "duration_s": sh["duration"], "text": sh["text"]} for s, sh in zip(sources, spec["shots"])],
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
    result.update(status="rendered", size_bytes=size, duration_s=output["duration_s"])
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
    shaping = drawtext_supports_shaping()
    log(f"render-shorts v{RENDERER_VERSION}: {len(boards)} storyboard(s); drawtext text shaping: {shaping}")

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
                key = None
            if args.only and (not key or key[1] != args.only):
                continue
            if key and key in seen:
                raise StoryboardError(f"duplicate app/id {key[0]}/{key[1]} (also in {seen[key]})")
            if key:
                seen[key] = rel
            r = render_storyboard(sb_path, repo, work_root, args.force, args.font, shaping, args.branch)
            log(f"  {r['status']}: {r['video']} ({r.get('size_bytes', 0)} bytes, {r.get('duration_s')}s)")
        except StoryboardError as exc:
            r = {"storyboard": rel, "status": "invalid", "error": str(exc)}
            log(f"  INVALID: {exc}")
        except Exception as exc:  # keep rendering the others
            r = {"storyboard": rel, "status": "failed", "error": str(exc)[-1500:]}
            log(f"  FAILED: {exc}")
        results.append(r)

    # Report for the workflow summary and ci-results.
    posters = report / "posters"
    posters.mkdir(exist_ok=True)
    rows = []
    for r in results:
        if r["status"] in ("rendered", "unchanged"):
            src = repo / r["poster"]
            if src.exists():
                shutil.copyfile(src, posters / f"{r['app']}-{r['id']}.jpg")
            raw = (f"https://raw.githubusercontent.com/{REPO_SLUG}/{args.branch}/{r['video']}" if args.branch else "")
            rows.append(f"| {r['status']} | `{r['storyboard']}` | {r.get('duration_s')} s | "
                        f"{r.get('size_bytes', 0) / 1048576:.2f} MB | {SITE_BASE}/{r['video']} | {raw} |")
        else:
            rows.append(f"| **{r['status']}** | `{r['storyboard']}` | | | {r.get('error', '').replace('|', '/')[:300]} | |")
    ok = all(r["status"] in ("rendered", "unchanged") for r in results)
    body = ["## render-shorts", "",
            f"- Storyboards: {len(results)}; rendered {sum(r['status'] == 'rendered' for r in results)}, "
            f"unchanged {sum(r['status'] == 'unchanged' for r in results)}, "
            f"invalid/failed {sum(r['status'] in ('invalid', 'failed') for r in results)}",
            f"- Result: {'success' if ok else 'failure'}",
            "- Site URLs go live only after the branch is integrated into `operator/pages`; "
            "until then use the branch (raw) URL.", "",
            "| Status | Storyboard | Duration | Size | Site URL (after integrate) | Branch URL |",
            "|---|---|---|---|---|---|"] + rows + [""]
    (report / "body.md").write_text("\n".join(body), encoding="utf-8")
    (report / "report.json").write_text(json.dumps({"renderer_version": RENDERER_VERSION, "ok": ok,
                                                    "results": results}, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
