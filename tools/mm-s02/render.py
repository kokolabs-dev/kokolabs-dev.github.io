#!/usr/bin/env python3
"""MM-S02 screenshot renderer (written 2026-12-08, NOT YET RUN: the session that wrote it has no shell).

Per locale (en/fr/ar/id) x screen (prayer/focus/room):
  1. download the live App Store marketing screenshot at native size (sources.json),
  2. repaint the old caption block (default rows 9-26% of height; prayer frame columns 0-75% only,
     so the mascot on the right stays) with the background colour sampled per row from the frame's margin,
  3. typeset the new headline + subline from captions.json (ar: right-aligned, RTL, shaped with raqm),
  4. verify every pixel outside the repainted rectangle is identical to the source (logo row, phone, mascot),
     and that the rows just outside the rectangle are plain background (otherwise old headline pixels
     could survive), then write MM-S02-<loc>-iphone-<screen>.png at the source pixel size.
Per locale it also writes MM-S02-<loc>-contact-sheet.png: original vs new per screen, plus 3-up
320 px search-card mocks (original and new).

Usage: python3 render.py --out OUT_DIR [--sources sources.json] [--captions captions.json]
       [--font-bold PATH --font-regular PATH --font-ar-bold PATH --font-ar-regular PATH]
       [--band 0.09 0.26] [--band-max 0.32] [--prayer-xmax 0.75] [--locales en fr ar id]
Band bottom (2026-12-09, prop:mm:s02-band-bottom-fix-r2): adaptive. From the nominal bottom (0.26 H) it moves
down to the first row whose 3 rows are plain background (BG_TOL), capped at --band-max H; if none is found
the guard check fails. Only the repaint grows: captions are still typeset inside the nominal band.
Width 1206 is accepted only when sources.json has top-level "origin": "live-listing".
Exit code: 0 = all frames rendered and every check passed; 1 = a check failed (incl. a source download
           error or a caption char missing from its font, both recorded in report.json); 2 = bad inputs.
Reviewed 2026-12-08 (prop:mm:s02-render-workflow): download errors no longer crash without report.json,
glyph-coverage check added, sources.json validated. Still NOT YET RUN.
Needs: Pillow with libraqm (python3 -c "from PIL import features; print(features.check('raqm'))"),
       fonts-noto-core (Noto Sans + Noto Sans Arabic).
"""
import argparse, hashlib, io, json, os, statistics, sys, urllib.request

from PIL import Image, ImageChops, ImageDraw, ImageFont, features

HERE = os.path.dirname(os.path.abspath(__file__))
SCREENS = ["prayer", "focus", "room"]
NATIVE_IPHONE_WIDTHS = {1320, 1290, 1284, 1242, 1179, 1170, 1125}  # portrait iPhone store sizes
LIVE_LISTING_EXTRA_WIDTHS = {1206}  # accepted only when sources.json has top-level "origin": "live-listing"
BAND_MAX = 0.32      # adaptive band bottom may move down from the nominal bottom to at most this fraction of H
FONT_DIR = "/usr/share/fonts/truetype/noto"
UA = "kokolabs-mm-s02-render/1"
BG_TOL = 18          # max per-channel distance from the row background to count as background
SEAM_WARN = 8        # warn if the repaint differs from the original column right of the prayer band by more


def die(msg, code=2):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(code)


def native_url(thumb_url):
    # Lookup API gives .../<file>.png/320x480bb.jpg. mzstatic serves the stored source when asked for a
    # size larger than it; we request a PNG so nothing is JPEG-recompressed. Size is verified after download.
    return thumb_url.rsplit("/", 1)[0] + "/9999x9999bb.png"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    return data, Image.open(io.BytesIO(data)).convert("RGB")


def dist(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]))


def median_rgb(px):
    return tuple(int(statistics.median(c[i] for c in px)) for i in range(3))


def row_bg(img, y, x0, x1, W):
    """Background colour of row y near the left and right edges of [x0, x1)."""
    m = max(2, round(W * 0.02))
    left = median_rgb([img.getpixel((x, y)) for x in range(x0, x0 + m)])
    if x1 >= W:  # full-width band: the right margin is background too
        right = median_rgb([img.getpixel((x, y)) for x in range(W - m, W)])
    else:        # prayer band: right of x1 is the mascot, so use the left colour only
        right = left
    return left, right


def row_is_bg(img, y, x0, x1, W):
    left, right = row_bg(img, y, x0, x1, W)
    n = max(1, x1 - x0 - 1)
    worst = 0
    for x in range(x0, x1, 2):
        t = (x - x0) / n
        exp = tuple(round(left[i] + (right[i] - left[i]) * t) for i in range(3))
        worst = max(worst, dist(img.getpixel((x, y)), exp))
    return worst <= BG_TOL, worst


def old_text_colour(img, rect, W):
    x0, y0, x1, y1 = rect
    far = []
    for y in range(y0, y1, 2):
        left, _ = row_bg(img, y, x0, x1, W)
        for x in range(x0, x1, 2):
            p = img.getpixel((x, y))
            d = dist(p, left)
            if d > 60:
                far.append((d, p))
    if not far:
        return None
    far.sort(reverse=True)
    return median_rgb([p for _, p in far[: max(1, len(far) // 2)]])


def wrap(draw, text, font, max_w, rtl):
    kw = {"direction": "rtl", "language": "ar"} if rtl else {}
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if not cur or draw.textlength(trial, font=font, **kw) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def typeset(region, cap, fonts, rtl, align, colour, H):
    """Draw headline + subline into region (a PIL image the size of the repainted rect)."""
    rw, rh = region.size
    pad_x = round(rw * 0.07)
    max_w = rw - 2 * pad_x
    draw = ImageDraw.Draw(region)
    kw = {"direction": "rtl", "language": "ar"} if rtl else {}
    for scale in [1.0, 0.95, 0.9, 0.85, 0.8, 0.75, 0.7, 0.65, 0.6]:
        hs, ss = round(H * 0.040 * scale), round(H * 0.022 * scale)
        hf = ImageFont.truetype(fonts["bold"], hs, layout_engine=ImageFont.Layout.RAQM if rtl else ImageFont.Layout.BASIC)
        sf = ImageFont.truetype(fonts["regular"], ss, layout_engine=ImageFont.Layout.RAQM if rtl else ImageFont.Layout.BASIC)
        hl = wrap(draw, cap["headline"], hf, max_w, rtl)
        sl = wrap(draw, cap["subline"], sf, max_w, rtl) if cap.get("subline") else []
        lh_h, lh_s, gap = round(hs * 1.18), round(ss * 1.3), round(hs * 0.45)
        total = len(hl) * lh_h + (gap + len(sl) * lh_s if sl else 0)
        widest = max([draw.textlength(l, font=hf, **kw) for l in hl] + [draw.textlength(l, font=sf, **kw) for l in sl])
        if total <= rh * 0.9 and widest <= max_w and len(hl) <= 2 and len(sl) <= 2:
            break
    else:
        return False, "caption does not fit the band even at 60% size"
    y = (rh - total) // 2
    for lines, font, lh in [(hl, hf, lh_h), (sl, sf, lh_s)]:
        for line in lines:
            w = draw.textlength(line, font=font, **kw)
            if align == "right":
                x = rw - pad_x - w
            elif align == "left":
                x = pad_x
            else:
                x = (rw - w) / 2
            draw.text((x, y), line, font=font, fill=colour, **kw)
            y += lh
        y += gap
    return True, f"headline {hs}px x{len(hl)} lines, subline {ss}px x{len(sl)} lines"


def missing_glyphs(cap, fonts, rtl):
    """Characters the caption font has no glyph for (they would render as empty boxes).
    Noto Sans Arabic has no Latin letters, so e.g. a Latin 'Pro' in an Arabic caption is caught here.
    A char is missing if its bitmap equals the .notdef bitmap (U+E000, private use, absent from Noto)."""
    engine = ImageFont.Layout.RAQM if rtl else ImageFont.Layout.BASIC

    def sig(font, ch):
        l, t, r, b = font.getbbox(ch)
        img = Image.new("L", (max(1, r - l) + 4, max(1, b - t) + 4))
        ImageDraw.Draw(img).text((2 - l, 2 - t), ch, font=font, fill=255)
        return img.size, img.tobytes()

    out = []
    for key, role in [("headline", "bold"), ("subline", "regular")]:
        font = ImageFont.truetype(fonts[role], 64, layout_engine=engine)
        notdef = sig(font, "")
        for ch in sorted(set(cap.get(key, "") or "")):
            if ch.isspace():
                continue
            if sig(font, ch) == notdef:
                out.append(f"{key}:U+{ord(ch):04X}")
    return out


def render_frame(loc, screen, url, cap, args, fonts_for):
    rec = {"locale": loc, "screen": screen, "source_thumb_url": url, "checks": {}, "ok": False}
    src_url = native_url(url)
    rec["source_native_url"] = src_url
    try:
        data, src = fetch(src_url)
    except Exception as e:  # network/HTTP/decode error: record it and go on (was an uncaught traceback)
        rec["error"] = f"source download failed: {type(e).__name__}: {e}"
        return rec, None, None
    rec["source_sha256"] = hashlib.sha256(data).hexdigest()
    W, H = src.size
    rec["size"] = [W, H]
    widths = NATIVE_IPHONE_WIDTHS | (LIVE_LISTING_EXTRA_WIDTHS if args.origin == "live-listing" else set())
    rec["checks"]["native_iphone_width"] = W in widths and H > W
    y0, y1_nom = round(H * args.band[0]), round(H * args.band[1])
    x0, x1 = 0, (round(W * args.prayer_xmax) if screen == "prayer" else W)
    nominal_rect = (x0, y0, x1, y1_nom)
    rec["nominal_rect"] = list(nominal_rect)

    # Adaptive band bottom (2026-12-09): the old caption block can run past the nominal bottom (run on
    # 5e3ee11: en/room, ar/prayer, ar/room, id/prayer had non-background rows at 0.26*H). Starting at the
    # nominal bottom, move down to the first y whose 3 rows y..y+2 are plain background (BG_TOL), with
    # y <= BAND_MAX*H. If none is found, keep the nominal bottom and fail the guard.
    y_cap = round(H * args.band_max)
    y1, found = y1_nom, False
    bg_cache = {}

    def is_bg(y):
        if y not in bg_cache:
            bg_cache[y] = row_is_bg(src, y, x0, x1, W)[0] if 0 <= y < H else False
        return bg_cache[y]

    for y in range(y1_nom, min(y_cap, H - 3) + 1):
        if is_bg(y) and is_bg(y + 1) and is_bg(y + 2):
            y1, found = y, True
            break
    rec["band_y1"] = y1
    rec["band_y1_frac"] = round(y1 / H, 4)
    rec["band_y1_found"] = found
    rect = (x0, y0, x1, y1)
    rec["repaint_rect"] = list(rect)

    # Old headline must lie fully inside the rect: the 3 rows on each side must be plain background.
    guard = {}
    for y in list(range(max(0, y0 - 3), y0)) + list(range(y1, min(H, y1 + 3))):
        ok, worst = row_is_bg(src, y, x0, x1, W)
        guard[y] = worst
    rec["checks"]["guard_rows_plain_background"] = found and all(v <= BG_TOL for v in guard.values())
    rec["guard_row_max_delta"] = guard

    colour = old_text_colour(src, nominal_rect, W)
    rec["text_colour"] = colour
    if colour is None:
        rec["error"] = "no old caption pixels found in the band: wrong band or wrong source"
        return rec, src, None

    out = src.copy()
    region = Image.new("RGB", (x1 - x0, y1 - y0))
    seam = []
    for y in range(y0, y1):
        left, right = row_bg(src, y, x0, x1, W)
        n = max(1, x1 - x0 - 1)
        for x in range(x0, x1):
            t = (x - x0) / n
            region.putpixel((x - x0, y - y0), tuple(round(left[i] + (right[i] - left[i]) * t) for i in range(3)))
        if x1 < W:
            seam.append(dist(left, src.getpixel((x1, y))))
    if seam:
        rec["prayer_seam_median_delta"] = statistics.median(seam)
        rec["checks"]["prayer_seam_ok"] = rec["prayer_seam_median_delta"] <= SEAM_WARN

    rtl = loc == "ar"
    missing = missing_glyphs(cap, fonts_for(rtl), rtl)
    rec["missing_glyphs"] = missing
    rec["checks"]["all_glyphs_in_font"] = not missing
    align = "right" if rtl else cap.get("align", "left" if screen == "prayer" else "center")
    # Captions are placed from the nominal band only; rows y1_nom..y1 are just repainted background.
    cap_region = region.crop((0, 0, x1 - x0, y1_nom - y0))
    fitted, note = typeset(cap_region, cap, fonts_for(rtl), rtl, align, colour, H)
    region.paste(cap_region, (0, 0))
    rec["typeset"] = note
    rec["checks"]["caption_fits"] = fitted
    out.paste(region, (x0, y0))

    # Pixel identity outside the rect (logo row, phone, mascot).
    mask = Image.new("L", (W, H), 255)
    ImageDraw.Draw(mask).rectangle([x0, y0, x1 - 1, y1 - 1], fill=0)
    diff = ImageChops.difference(src, out).convert("L")
    rec["checks"]["identical_outside_rect"] = ImageChops.multiply(diff, mask).getbbox() is None
    rec["checks"]["same_size_as_source"] = out.size == src.size
    rec["ok"] = all(rec["checks"].values())
    return rec, src, out


def fit_h(img, h):
    return img.resize((round(img.width * h / img.height), h), Image.LANCZOS)


def search_card(frames, label, font):
    card_w, pad, gap = 320, 10, 6
    fw = (card_w - 2 * pad - 2 * gap) // 3
    fh = round(fw * frames[0].height / frames[0].width)
    card = Image.new("RGB", (card_w, fh + 2 * pad + 22), "white")
    d = ImageDraw.Draw(card)
    d.text((pad, 4), label, fill=(60, 60, 60), font=font)
    for i, f in enumerate(frames):
        card.paste(f.resize((fw, fh), Image.LANCZOS), (pad + i * (fw + gap), 22 + pad // 2))
    d.rectangle([0, 0, card_w - 1, card.height - 1], outline=(200, 200, 200))
    return card


def contact_sheet(loc, originals, news, path):
    th = 640
    label = ImageFont.load_default()
    pairs = [(fit_h(o, th), fit_h(n, th)) for o, n in zip(originals, news)]
    pw = max(a.width + b.width for a, b in pairs) + 30
    old_card = search_card(originals, "original (320px search card)", label)
    new_card = search_card(news, "new (320px search card)", label)
    W = max(pw * 3 + 20, old_card.width + new_card.width + 60)
    H = 30 + th + 30 + max(old_card.height, new_card.height) + 20
    sheet = Image.new("RGB", (W, H), (240, 240, 240))
    d = ImageDraw.Draw(sheet)
    d.text((10, 8), f"MM-S02 {loc}: original | new  (prayer, focus, room)", fill=(0, 0, 0), font=label)
    x = 10
    for (a, b), s in zip(pairs, SCREENS):
        sheet.paste(a, (x, 30))
        sheet.paste(b, (x + a.width + 6, 30))
        d.text((x, 30 + th + 4), f"{s}: original | new", fill=(0, 0, 0), font=label)
        x += a.width + b.width + 30
    y = 30 + th + 30
    sheet.paste(old_card, (10, y))
    sheet.paste(new_card, (40 + old_card.width, y))
    sheet.save(path, optimize=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--sources", default=os.path.join(HERE, "sources.json"))
    ap.add_argument("--captions", default=os.path.join(HERE, "captions.json"))
    ap.add_argument("--font-bold", default=os.path.join(FONT_DIR, "NotoSans-Bold.ttf"))
    ap.add_argument("--font-regular", default=os.path.join(FONT_DIR, "NotoSans-Regular.ttf"))
    ap.add_argument("--font-ar-bold", default=os.path.join(FONT_DIR, "NotoSansArabic-Bold.ttf"))
    ap.add_argument("--font-ar-regular", default=os.path.join(FONT_DIR, "NotoSansArabic-Regular.ttf"))
    ap.add_argument("--band", nargs=2, type=float, default=[0.09, 0.26])
    ap.add_argument("--band-max", type=float, default=BAND_MAX)
    ap.add_argument("--prayer-xmax", type=float, default=0.75)
    ap.add_argument("--locales", nargs="+", default=["en", "fr", "ar", "id"])
    args = ap.parse_args()

    if not args.band[0] < args.band[1] <= args.band_max < 1:
        die(f"need band top < band bottom <= --band-max < 1, got {args.band} / {args.band_max}")
    sources_doc = json.load(open(args.sources, encoding="utf-8"))
    args.origin = sources_doc.get("origin")
    sources = sources_doc["frames"]
    captions = json.load(open(args.captions, encoding="utf-8"))
    missing = [f"{l}/{s}" for l in args.locales for s in SCREENS
               if not captions.get(l, {}).get(s, {}).get("headline", "").strip()]
    no_src = [f"{l}/{s}" for l in args.locales for s in SCREENS if not sources.get(l, {}).get(s)]
    if no_src:
        die("sources.json has no frame URL for " + ", ".join(no_src))
    if missing:
        die("captions.json has no headline for " + ", ".join(missing) + " (fill from mm-s02-ppo-pack.md section 4)")
    if "ar" in args.locales and not features.check("raqm"):
        die("Pillow lacks libraqm: Arabic would render unshaped/LTR. Install libraqm and reinstall Pillow.")
    for f in [args.font_bold, args.font_regular] + ([args.font_ar_bold, args.font_ar_regular] if "ar" in args.locales else []):
        if not os.path.exists(f):
            die("font not found: " + f)

    def fonts_for(rtl):
        return {"bold": args.font_ar_bold if rtl else args.font_bold,
                "regular": args.font_ar_regular if rtl else args.font_regular}

    os.makedirs(args.out, exist_ok=True)
    report, all_ok = [], True
    for loc in args.locales:
        originals, news = [], []
        for s in SCREENS:
            rec, src, out = render_frame(loc, s, sources[loc][s], captions[loc][s], args, fonts_for)
            report.append(rec)
            all_ok &= rec["ok"]
            if out is None:
                continue
            name = f"MM-S02-{loc}-iphone-{s}.png"
            out.save(os.path.join(args.out, name), optimize=True)
            rec["output"] = name
            originals.append(src)
            news.append(out)
        if len(news) == 3:
            name = f"MM-S02-{loc}-contact-sheet.png"
            contact_sheet(loc, originals, news, os.path.join(args.out, name))
        else:
            all_ok = False

    with open(os.path.join(args.out, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    with open(os.path.join(args.out, "body.md"), "w", encoding="utf-8") as f:
        f.write(f"## MM-S02 frames\n\nsources.json origin: `{args.origin}`; nominal band {args.band[0]}-{args.band[1]} H, "
                f"adaptive bottom capped at {args.band_max} H, BG_TOL {BG_TOL}.\n\n"
                "| Frame | Size | Band y1 | Checks | Source (native) |\n|---|---|---|---|---|\n")
        for r in report:
            failed = [k for k, v in r["checks"].items() if not v]
            if "band_y1" in r:
                by1 = f"{r['band_y1']} ({r['band_y1_frac']:.3f} H{'' if r['band_y1_found'] else ', not found'})"
            else:
                by1 = "-"
            f.write(f"| {r.get('output', r['locale'] + '/' + r['screen'] + ' (not written)')} | "
                    f"{'x'.join(map(str, r.get('size', []))) or '-'} | {by1} | "
                    f"{'PASS' if r['ok'] else 'FAIL: ' + ', '.join(failed or [r.get('error', '?')])} | "
                    f"{r['source_native_url']} |\n")
        f.write("\nA PASS here is mechanical only. 'No old headline pixel remains' and caption quality still need a "
                "visual review of the contact sheets (PRINCIPLES 10).\n")
    print("ALL CHECKS PASSED" if all_ok else "SOME CHECKS FAILED (see body.md)")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
