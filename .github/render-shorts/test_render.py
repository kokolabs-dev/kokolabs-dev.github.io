#!/usr/bin/env python3
"""Unit tests for render.py storyboard validation (stdlib only, no ffmpeg needed).

Run:  python3 -I -m unittest discover -s .github/render-shorts -p "test_*.py" -v
"""
from __future__ import annotations

import copy
import json
import os
import pathlib
import shutil
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:  # `python3 -I` does not put the script's folder on sys.path
    sys.path.insert(0, str(HERE))

import render  # noqa: E402

REPO = HERE.parents[1]

BASE = {
    "schema": 1,
    "app": "mishmish",
    "id": "mm-test-001",
    "lang": "en",
    "shots": [{"image": "screens/x.png", "duration": 3.0, "text": "Hook", "crop": [0, 0, 1, 1]}],
    "end_card": {"app_name": "MishMish", "store_line": "Subscription app on the App Store", "duration": 2.5},
    "music": None,
}

STORE_LINES_OK = {
    "en": "On the App Store · subscription app",
    "fr": "Appli avec abonnement\nApp Store et Google Play",
    "ar": "تطبيق يتطلب اشتراكًا",
}
STORE_LINES_NO_SUBSCRIPTION = {
    "en": "Prayer tracker on the App Store and Google Play",
    "fr": "Suivi des prières sur l'App Store et Google Play",
    "ar": "على متجر التطبيقات",
}
STORE_LINES_FREE = {
    "en": "Free on the App Store · subscription app",
    "fr": "Appli gratuite avec abonnement",
    "ar": "تطبيق مجاني باشتراك",
}


class ValidateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name)
        self.sb_path = self.repo / "content" / "mishmish" / "mm-test-001" / "storyboard.json"
        self.sb_path.parent.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def board(self, lang: str, store_line: str) -> dict:
        sb = copy.deepcopy(BASE)
        sb["lang"] = lang
        sb["end_card"]["store_line"] = store_line
        return sb

    def validate(self, sb: dict) -> dict:
        return render.validate(sb, self.sb_path, self.repo)

    # Rule 1: the end card names the subscription in the storyboard's language.
    def test_end_card_with_subscription_word_passes(self):
        for lang, line in STORE_LINES_OK.items():
            with self.subTest(lang=lang):
                self.validate(self.board(lang, line))

    def test_end_card_without_subscription_word_is_refused(self):
        for lang, line in STORE_LINES_NO_SUBSCRIPTION.items():
            with self.subTest(lang=lang):
                with self.assertRaisesRegex(render.StoryboardError, "must mention the subscription"):
                    self.validate(self.board(lang, line))

    def test_end_card_in_unmapped_language_is_refused(self):
        with self.assertRaisesRegex(render.StoryboardError, "no subscription word known"):
            self.validate(self.board("de", "Abo-App im App Store"))

    # Rule 2: the end card never says free / gratuit / مجاني.
    def test_end_card_without_free_word_passes(self):
        for lang, line in STORE_LINES_OK.items():
            with self.subTest(lang=lang):
                render.check_end_card_claims(lang, ["MishMish", line, ""])

    def test_end_card_with_free_word_is_refused(self):
        for lang, line in STORE_LINES_FREE.items():
            with self.subTest(lang=lang):
                with self.assertRaisesRegex(render.StoryboardError, "must not say"):
                    self.validate(self.board(lang, line))

    # Hold: a storyboard is taken out of the render set only with a stated reason.
    def test_hold_with_reason_is_held(self):
        sb = self.board("en", STORE_LINES_OK["en"])
        self.assertIsNone(render.hold_reason(sb))
        sb["_hold"] = "privacy: captures not provably demo"
        self.assertEqual(render.hold_reason(sb), "privacy: captures not provably demo")

    def test_hold_without_reason_is_refused(self):
        sb = self.board("en", STORE_LINES_OK["en"])
        sb["_hold"] = "  "
        with self.assertRaisesRegex(render.StoryboardError, "_hold"):
            render.hold_reason(sb)


class RepoStoryboardsTest(unittest.TestCase):
    """Every storyboard in the checkout is either held with a reason or passes validation
    (schema, removed keys, end-card guard). Caption pixel fitting needs the font and is not checked here."""

    def test_every_storyboard_is_valid_or_held(self):
        boards = sorted((REPO / "content").rglob("storyboard.json"))
        self.assertTrue(boards, "no storyboards found")
        for p in boards:
            with self.subTest(storyboard=p.relative_to(REPO).as_posix()):
                sb = json.loads(p.read_text(encoding="utf-8"))
                if render.hold_reason(sb):
                    continue
                render.validate(sb, p, REPO)


class StillSetTest(unittest.TestCase):
    """Still mode (r6): set + frame validation and the still truth guard. No Pillow needed."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name)
        self.dir = self.repo / "content" / "cleanstreak" / "cs-test-stills"
        self.dir.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, footer="يلزم اشتراك للمستخدمين الجدد", text="تابع المدة\nمنذ توقفك", crop=(0, 0.065, 1, 0.88)):
        s = {"schema": 1, "app": "cleanstreak", "id": "cs-test-stills", "lang": "ar", "footer": footer}
        (self.dir / "still-set.json").write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
        f = {"schema": 1, "image": "https://is1-ssl.mzstatic.com/x/1290x2796bb.jpg", "text": text}
        if crop is not None:
            f["crop"] = list(crop)
        (self.dir / "frame-01.json").write_text(json.dumps(f, ensure_ascii=False), encoding="utf-8")
        return self.dir / "still-set.json"

    def test_ok(self):
        spec, sha = render.validate_still_set(self.write(), self.repo)
        self.assertEqual(len(spec["frames"]), 1)
        self.assertEqual(spec["sizes"], ["appstore", "carousel"])
        self.assertEqual(len(sha), 64)

    def test_daily_claim_refused(self):
        for text in ("تمارين يومية", "تمارين يوميًا", "كل يوم إنجاز", "Daily exercises", "every day"):
            with self.subTest(text=text), self.assertRaisesRegex(render.StoryboardError, "truth guard"):
                render.validate_still_set(self.write(text=text), self.repo)

    def test_health_claim_refused(self):
        for text in ("صحتك أفضل", "علاج الإدمان", "better health"):
            with self.subTest(text=text), self.assertRaisesRegex(render.StoryboardError, "truth guard"):
                render.validate_still_set(self.write(text=text), self.repo)

    def test_app_word_not_mistaken_for_medical(self):
        render.validate_still_set(self.write(footer="تطبيق يتطلب اشتراكًا"), self.repo)

    def test_footer_needs_subscription_and_never_free(self):
        with self.assertRaisesRegex(render.StoryboardError, "subscription"):
            render.validate_still_set(self.write(footer="على آب ستور"), self.repo)
        with self.assertRaises(render.StoryboardError):
            render.validate_still_set(self.write(footer="تطبيق مجاني باشتراك"), self.repo)

    def test_store_screenshot_needs_crop(self):
        with self.assertRaisesRegex(render.StoryboardError, "crop is required"):
            render.validate_still_set(self.write(crop=None), self.repo)

    def write_fr(self, footer="Appli avec abonnement", text="Un petit chat\nà tes côtés"):
        d = self.repo / "content" / "mishmish" / "mm-test-stills-fr"
        d.mkdir(parents=True, exist_ok=True)
        s = {"schema": 1, "app": "mishmish", "id": "mm-test-stills-fr", "lang": "fr", "footer": footer}
        (d / "still-set.json").write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
        f = {"schema": 1, "image": "https://is1-ssl.mzstatic.com/x/1290x2796bb.jpg", "text": text,
             "crop": [0.06, 0.3875, 0.94, 0.8275]}
        (d / "frame-01.json").write_text(json.dumps(f, ensure_ascii=False), encoding="utf-8")
        return d / "still-set.json"

    def test_french_set(self):
        # The footer guard is per language (END_CARD_SUBSCRIPTION_WORDS): fr needs "abonnement".
        spec, _ = render.validate_still_set(self.write_fr(), self.repo)
        self.assertEqual(spec["lang"], "fr")
        with self.assertRaisesRegex(render.StoryboardError, "subscription"):
            render.validate_still_set(self.write_fr(footer="Sur l'App Store et Google Play"), self.repo)
        with self.assertRaisesRegex(render.StoryboardError, "subscription"):
            # the Arabic word does not satisfy a French set
            render.validate_still_set(self.write_fr(footer="Appli avec اشتراك"), self.repo)
        for footer in ("Appli gratuite avec abonnement", "Gratuit, avec abonnement Pro"):
            with self.subTest(footer=footer), self.assertRaises(render.StoryboardError):
                render.validate_still_set(self.write_fr(footer=footer), self.repo)
        for text in ("Tes prières\nquotidiennes", "Prie chaque jour", "Gratuit pour toujours",
                     "Pour ta santé", "Guérir du stress", "Un traitement doux", "Suivi médical"):
            with self.subTest(text=text), self.assertRaisesRegex(render.StoryboardError, "truth guard|free"):
                render.validate_still_set(self.write_fr(text=text), self.repo)
        render.validate_still_set(self.write_fr(text="Une chambre\napaisante"), self.repo)

    def test_every_repo_still_set_is_valid(self):
        sets = sorted((REPO / "content").rglob(render.STILL_SET_FILE))
        for p in sets:
            with self.subTest(still_set=p.relative_to(REPO).as_posix()):
                render.validate_still_set(p, REPO)


def _pillow():
    try:
        from PIL import Image  # noqa: F401
        return True
    except Exception:
        return False


class Carousel916Test(unittest.TestCase):
    """carousel916: 1080x1920 baseline JPEG TikTok photo-carousel slide, text inside the safe area.
    Geometry tests are stdlib only; the encode test needs Pillow; the full render test needs Pillow
    with raqm and an Arabic font (as on the render-shorts runner) and is skipped without them."""

    SIZE = "carousel916"

    def test_size_and_format(self):
        L = render.STILL_LAYOUTS[self.SIZE]
        self.assertEqual(L["size"], (1080, 1920))
        self.assertEqual(L["format"], "jpeg")
        self.assertEqual(L["jpeg_quality"], 90)
        self.assertEqual(render.still_file("frame-01", self.SIZE), "frame-01-carousel916.jpg")
        self.assertEqual(render.still_file("frame-01", "carousel"), "frame-01-carousel.png")
        self.assertEqual(render.still_file("frame-01", "appstore"), "frame-01-appstore.png")

    def test_carousel_layout_unchanged(self):
        self.assertEqual(render.STILL_LAYOUTS["carousel"],
                         {"size": (1080, 1350), "margin": 80, "band": (40, 360), "caption": (88, 80, 72),
                          "footer_fs": 34, "footer_h": 90, "radius": 32, "sheet_h": 540})
        g = render.still_geometry("carousel")  # the r6 geometry, computed the old way
        self.assertEqual(g["text_x"], (80, 1000))
        self.assertEqual(g["footer"], (1260, 1350))
        self.assertEqual(g["image"], (80, 360 + 30, 920, 1350 - 90 - 30 - 390))
        self.assertEqual(render.STILL_DEFAULT_SIZES, ("appstore", "carousel"))

    def test_safe_area_values(self):
        self.assertEqual(render.STILL_SAFE_916, {"top": 160, "right": 120, "bottom": 400, "left": 40})
        self.assertEqual(render.still_safe_rect(self.SIZE), (40, 160, 960, 1520))

    def test_caption_band_footer_and_image_inside_safe_area(self):
        g = render.still_geometry(self.SIZE)
        tx0, tx1 = g["text_x"]
        self.assertTrue(render.box_in_safe(self.SIZE, (tx0, g["band"][0], tx1, g["band"][1])), g)
        self.assertTrue(render.box_in_safe(self.SIZE, (tx0, g["footer"][0], tx1, g["footer"][1])), g)
        x, y, w, h = g["image"]
        self.assertTrue(render.box_in_safe(self.SIZE, (x, y, x + w, y + h)), g)
        self.assertGreater(y, g["band"][1])            # image below the caption band
        self.assertLess(y + h, g["footer"][0])         # and above the footer
        self.assertLessEqual(g["footer"][1], 1920 - 400)  # footer above the bottom overlay
        # same caption width as "carousel": captions fitted there also fit here
        c0, c1 = render.still_geometry("carousel")["text_x"]
        self.assertEqual(tx1 - tx0, c1 - c0)

    def test_box_outside_safe_area_is_detected(self):
        for box in ((40, 100, 960, 300),     # under the top tabs
                    (40, 200, 1000, 400),    # under the right-hand buttons
                    (40, 1450, 960, 1600),   # under the bottom caption overlay
                    (20, 200, 900, 400)):    # past the left margin
            with self.subTest(box=box):
                self.assertFalse(render.box_in_safe(self.SIZE, box))
        self.assertTrue(render.box_in_safe(self.SIZE, (40, 160, 960, 1520)))
        self.assertTrue(render.box_in_safe("carousel", (0, 0, 1080, 1350)))  # no safe area: whole frame

    def test_still_set_accepts_carousel916(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            d = repo / "content" / "cleanstreak" / "cs-test-916"
            d.mkdir(parents=True)
            s = {"schema": 1, "app": "cleanstreak", "id": "cs-test-916", "lang": "ar",
                 "footer": "يلزم اشتراك للمستخدمين الجدد", "sizes": ["appstore", "carousel916"]}
            (d / "still-set.json").write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
            f = {"schema": 1, "image": "shot.png", "text": "تابع المدة"}
            (d / "frame-01.json").write_text(json.dumps(f, ensure_ascii=False), encoding="utf-8")
            spec, _ = render.validate_still_set(d / "still-set.json", repo)
            self.assertEqual(spec["sizes"], ["appstore", "carousel916"])

    @unittest.skipUnless(_pillow(), "needs Pillow")
    def test_save_is_baseline_rgb_jpeg_1080x1920(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / "frame-01-carousel916.jpg"
            im = Image.new("RGBA", (1080, 1920), (28, 25, 23, 255))
            rec = render.save_still(im, out, self.SIZE)
            with Image.open(out) as got:
                self.assertEqual(got.format, "JPEG")
                self.assertEqual(got.mode, "RGB")
                self.assertEqual(got.size, (1080, 1920))
                self.assertFalse(got.info.get("progressive") or got.info.get("progression"))
            self.assertEqual((rec["format"], rec["width"], rec["height"]), ("JPEG", 1080, 1920))
            self.assertEqual(rec["bytes"], out.stat().st_size)
            self.assertLessEqual(rec["bytes"], 20 * 1024 * 1024)

    def test_full_render_keeps_text_inside_safe_area(self):
        if not _pillow() or not render.pillow_raqm_available():
            self.skipTest("needs Pillow with raqm")
        try:
            font = render.find_font(True, None)
        except Exception:
            self.skipTest("no Arabic font")
        rt = render.make_rtl_text(font, "ar")
        if rt is None:
            self.skipTest("raqm does not shape Arabic here")
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            work = pathlib.Path(tmp)
            src = work / "src.png"
            Image.new("RGB", (1290, 2796), (200, 200, 200)).save(src)
            text = "تابع المدة\nمنذ توقفك"

            def measure(line, fs):
                f, direction = rt.pick(line, fs, "caption")
                l, _, r, _ = rt.ink_box(f, line, direction)
                return r - l
            L = render.STILL_LAYOUTS[self.SIZE]
            tx0, tx1 = render.still_geometry(self.SIZE)["text_x"]
            frame = {"name": "frame-01", "crop": (0.0, 0.065, 1.0, 0.88),
                     "fit": {self.SIZE: render.fit_caption(text, measure, "t", sizes=L["caption"], max_w=tx1 - tx0)}}
            spec = {"brand": dict(render.DEFAULT_BRAND), "footer": "يلزم اشتراك للمستخدمين الجدد"}
            im = render.render_still(frame, src, self.SIZE, spec, rt, work)  # raises if text leaves the safe area
            self.assertEqual(im.size, (1080, 1920))
            self.assertEqual(im.mode, "RGB")
            # Everything outside the safe area is plain brand.bg: no text, no image under the overlays.
            bg = render.hex_rgb(spec["brand"]["bg"])
            for region in ((0, 0, 1080, 160), (960, 0, 1080, 1920), (0, 1520, 1080, 1920), (0, 0, 40, 1920)):
                with self.subTest(region=region):
                    colours = im.crop(region).getcolors(maxcolors=4)
                    self.assertEqual(colours and [c for _, c in colours], [bg])
            rec = render.save_still(im, work / "frame-01-carousel916.jpg", self.SIZE)
            self.assertEqual((rec["format"], rec["width"], rec["height"]), ("JPEG", 1080, 1920))


def _raqm_text():
    """An RtlText as on the render-shorts runner (Pillow + raqm + Noto fonts), or None."""
    if not _pillow() or not render.pillow_raqm_available():
        return None
    try:
        font = render.find_font(True, None)
    except Exception:
        return None
    return render.make_rtl_text(font, "ar")


CAROUSEL_AR = {
    "schema": 1, "app": "cleanstreak", "id": "cs-test-c01", "lang": "ar",
    "brand": {"bg": "#1c1917", "accent": "#c2410c", "text": "#ffffff", "muted": "#a8a29e"},
    "slides": [
        {"image": "shot.png", "crop": [0.0, 0.065, 1.0, 0.88], "text": "تابع المدة\nمنذ توقفك"},
        {"image": "shot.png", "crop": [0.0, 0.065, 1.0, 0.88], "text": "احتفل بإنجازاتك", "caption_band": "bottom"},
        {"text": "خطوة · خطوة"},
    ],
    "end_card": {"app_name": "CleanStreak", "store_line": "يلزم اشتراك للمستخدمين الجدد"},
}


def write_carousel(repo: pathlib.Path, data: dict, folder: str = "carousel-test", app: str = "cleanstreak"):
    d = repo / "content" / app / folder
    d.mkdir(parents=True, exist_ok=True)
    p = d / "carousel.json"
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return p


class CarouselValidateTest(unittest.TestCase):
    """Carousel mode (r9): schema, guards and layout. Stdlib only, no Pillow needed."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, data, **kw):
        return render.validate_carousel(write_carousel(self.repo, data, **kw), self.repo)

    def variant(self, **top):
        c = copy.deepcopy(CAROUSEL_AR)
        c.update(top)
        return c

    def test_ok(self):
        spec, sha = self.check(copy.deepcopy(CAROUSEL_AR))
        self.assertEqual(len(spec["slides"]), 3)
        self.assertEqual(len(sha), 64)
        s1, s2, s3 = spec["slides"]
        self.assertEqual(s1["hook_visual"], "blur")             # slide 1 image blurred by default
        self.assertEqual(s1["band"], (220, 620))                # renderer 2 top band
        self.assertEqual(s1["area"], (60, 650, 880, 790))       # image area below the band, in the safe area
        self.assertEqual(s2["band"], (1000, 1440))              # renderer 2 bottom band
        self.assertEqual(s2["area"], (60, 220, 880, 750))
        self.assertIsNone(s2["hook_visual"])
        self.assertIsNone(s3["area"])                           # text slide: caption centred in the safe area
        self.assertEqual(s3["band"], (220, 1440))
        self.assertEqual(spec["end"]["name"], ["CleanStreak"])

    def test_names_and_safe_area(self):
        self.assertEqual(render.carousel_slide_name(1), "slide-01.jpg")
        self.assertEqual(render.carousel_slide_name(10), "slide-10.jpg")
        self.assertEqual(render.SAFE_RECT, (60, 220, 940, 1440))
        self.assertTrue(render.rect_inside((60, 220, 940, 1440)))
        self.assertFalse(render.rect_inside((59, 300, 900, 400)))
        self.assertFalse(render.rect_inside((100, 300, 941, 400)))   # under the right-hand buttons
        self.assertFalse(render.rect_inside((100, 1300, 900, 1441)))  # under the bottom caption bar

    def test_image_only_slide_uses_whole_safe_area(self):
        c = copy.deepcopy(CAROUSEL_AR)
        c["slides"].append({"image": "shot.png"})
        spec, _ = self.check(c)
        self.assertEqual(spec["slides"][3]["area"], (60, 220, 880, 1220))
        self.assertIsNone(spec["slides"][3]["band"])

    def test_end_card_subscription_guard(self):
        c = self.variant(end_card={"app_name": "CleanStreak", "store_line": "على آب ستور"})
        with self.assertRaisesRegex(render.StoryboardError, "must mention the subscription"):
            self.check(c)
        c = self.variant(end_card={"app_name": "CleanStreak", "store_line": "تطبيق مجاني باشتراك"})
        with self.assertRaisesRegex(render.StoryboardError, "must not say"):
            self.check(c)
        c = self.variant(lang="de", end_card={"app_name": "CleanStreak", "store_line": "Abo-App"})
        with self.assertRaisesRegex(render.StoryboardError, "no subscription word known"):
            self.check(c)
        c = self.variant()
        del c["end_card"]
        with self.assertRaisesRegex(render.StoryboardError, "end_card is required"):
            self.check(c)

    def test_french_carousel(self):
        c = self.variant(app="mishmish", id="mm-test-c01", lang="fr",
                         end_card={"app_name": "MishMish", "store_line": "Appli avec abonnement"})
        c["slides"] = [{"text": "Tu rates Fajr ?"}]
        spec, _ = self.check(c, app="mishmish")
        self.assertEqual(spec["lang"], "fr")

    def test_caption_truth_guard(self):
        for text in ("تطبيق مجاني", "تمارين يومية", "صحتك أفضل"):
            c = copy.deepcopy(CAROUSEL_AR)
            c["slides"][1]["text"] = text
            with self.subTest(text=text), self.assertRaisesRegex(render.StoryboardError, "truth guard"):
                self.check(c)

    def test_slide_count(self):
        c = copy.deepcopy(CAROUSEL_AR)
        c["slides"] = [{"text": f"خطوة {k}"} for k in range(10)]  # 10 + end card = 11
        with self.assertRaisesRegex(render.StoryboardError, "1 to 9 slides"):
            self.check(c)
        c["slides"] = c["slides"][:9]  # 9 + end card = 10
        spec, _ = self.check(c)
        self.assertEqual(len(spec["slides"]), 9)
        c["slides"] = []
        with self.assertRaisesRegex(render.StoryboardError, "1 to 9 slides"):
            self.check(c)

    def test_slide_rules(self):
        cases = [
            ({"image": "shot.png"}, 0, "slide 1 carries the hook"),
            ({"notes": "nothing"}, 1, "needs an image, a text or both"),
            ({"image": "https://is1-ssl.mzstatic.com/x/1290x2796bb.jpg", "text": "تابع"}, 1, "crop is required"),
            ({"image": "shot.png", "text": "تابع", "hook_visual": "sharp"}, 1, "only allowed on slide 1"),
            ({"text": "تابع", "crop": [0, 0, 1, 1]}, 1, "crop needs an image"),
            ({"text": "تابع", "hook_visual": "blur"}, 0, "hook_visual needs an image"),
            ({"image": "shot.png", "text": "تابع", "hook_visual": "soft"}, 0, "blur"),
            ({"image": "shot.png", "text": "تابع", "caption_band": "middle"}, 1, "top or bottom"),
            ({"image": "shot.png", "text": "تابع", "duration": 2.0}, 1, "unknown key"),
            ({"image": "shot.png", "text": "تابع", "crop": [0.5, 0, 0.52, 1]}, 1, "0.05 apart"),
        ]
        for slide, idx, msg in cases:
            c = copy.deepcopy(CAROUSEL_AR)
            c["slides"][idx] = slide
            with self.subTest(slide=slide), self.assertRaisesRegex(render.StoryboardError, msg):
                self.check(c)

    def test_sharp_hook_and_text_hook(self):
        c = copy.deepcopy(CAROUSEL_AR)
        c["slides"][0]["hook_visual"] = "sharp"
        self.assertEqual(self.check(c)[0]["slides"][0]["hook_visual"], "sharp")
        c["slides"][0] = {"text": "تابع المدة"}
        self.assertIsNone(self.check(c)[0]["slides"][0]["hook_visual"])

    def test_folder_id_and_keys(self):
        with self.assertRaisesRegex(render.StoryboardError, "content/<app>/carousel-"):
            self.check(copy.deepcopy(CAROUSEL_AR), folder="cs-test-c01")
        with self.assertRaisesRegex(render.StoryboardError, "does not match its folder"):
            self.check(copy.deepcopy(CAROUSEL_AR), app="mishmish")
        with self.assertRaisesRegex(render.StoryboardError, "reserved"):
            self.check(self.variant(id="stills"))
        with self.assertRaisesRegex(render.StoryboardError, "unknown key"):
            self.check(self.variant(shots=[]))
        with self.assertRaisesRegex(render.StoryboardError, "schema"):
            self.check(self.variant(schema=2))
        self.check(self.variant(_hold="claim check pending", _tracking={"ct": "x"}))  # _ keys ignored

    def test_hold(self):
        c = self.variant(_hold="claim check pending")
        self.assertEqual(render.hold_reason(c), "claim check pending")
        with self.assertRaisesRegex(render.StoryboardError, "_hold"):
            render.hold_reason(self.variant(_hold=""))

    def test_every_repo_carousel_is_valid_or_held(self):
        for p in sorted((REPO / "content").rglob(render.CAROUSEL_FILE)):
            with self.subTest(carousel=p.relative_to(REPO).as_posix()):
                c = json.loads(p.read_text(encoding="utf-8"))
                if render.hold_reason(c):
                    continue
                render.validate_carousel(p, REPO)


class GlyphSubstituteTest(unittest.TestCase):
    """The README's U+00B7 fallback: Arabic lines get a punctuation substitute the Arabic font has."""

    def has_except(self, *missing):
        return lambda ch: ch not in missing

    def test_middle_dot_becomes_bullet(self):
        text, subs = render.substitute_glyphs("خطوة · خطوة", self.has_except("·"))
        self.assertEqual(text, "خطوة • خطوة")
        self.assertEqual(subs, [{"line": 1, "from": "U+00B7", "to": "U+2022"}])

    def test_next_substitute_when_bullet_missing(self):
        text, _ = render.substitute_glyphs("خطوة · خطوة", self.has_except("·", "•"))
        self.assertEqual(text, "خطوة ∙ خطوة")
        text, _ = render.substitute_glyphs("خطوة · خطوة", self.has_except("·", "•", "∙"))
        self.assertEqual(text, "خطوة ، خطوة")

    def test_no_covered_substitute_keeps_text(self):
        text, subs = render.substitute_glyphs("خطوة · خطوة",
                                              self.has_except("·", "•", "∙", "،"))
        self.assertEqual((text, subs), ("خطوة · خطوة", []))

    def test_latin_lines_and_covered_fonts_untouched(self):
        line = "App Store · subscription"
        self.assertEqual(render.substitute_glyphs(line, self.has_except("·")), (line, []))
        self.assertEqual(render.substitute_glyphs("خطوة · خطوة", lambda ch: True), ("خطوة · خطوة", []))

    def test_per_line_and_ellipsis(self):
        text, subs = render.substitute_glyphs("CleanStreak · app\nانتظر…", self.has_except("·", "…"))
        self.assertEqual(text, "CleanStreak · app\nانتظر...")
        self.assertEqual(subs, [{"line": 2, "from": "U+2026", "to": "U+002E U+002E U+002E"}])


class CarouselRenderTest(unittest.TestCase):
    """Full carousel render with Pillow + raqm and the Noto fonts (as on the render-shorts runner).
    Skipped without them. With CAROUSEL_SELFTEST_POSTERS set (the workflow sets it to the report's
    posters/ folder), the contact sheet is also written there as selftest-carousel.contact.png so the
    layout can be looked at on ci-results."""

    def setUp(self):
        self.rt = _raqm_text()
        if self.rt is None:
            self.skipTest("needs Pillow with raqm and an Arabic font")
        from PIL import Image, ImageDraw
        self.Image = Image
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name) / "repo"
        self.work = pathlib.Path(self.tmp.name) / "work"
        self.posters = pathlib.Path(self.tmp.name) / "posters"
        for p in (self.work, self.posters):
            p.mkdir(parents=True)
        self.path = write_carousel(self.repo, copy.deepcopy(CAROUSEL_AR))
        src = Image.new("RGB", (1290, 2796), (226, 232, 240))  # a text-free synthetic "screen"
        d = ImageDraw.Draw(src)
        d.rounded_rectangle((120, 600, 1170, 1400), radius=60, fill=(30, 64, 175))
        d.ellipse((445, 1600, 845, 2000), fill=(194, 65, 12))
        src.save(self.path.parent / "shot.png")

    def tearDown(self):
        self.tmp.cleanup()

    def render_it(self, force=False):
        return render.render_carousel(self.path, self.repo, self.work, force, None, "test", self.posters)

    def test_render_outputs(self):
        r = self.render_it()
        self.assertEqual(r["status"], "rendered")
        self.assertEqual(r["files"], ["slide-01.jpg", "slide-02.jpg", "slide-03.jpg", "slide-04.jpg"])
        out = self.repo / "media" / "cleanstreak" / "cs-test-c01"
        bg = render.hex_rgb(CAROUSEL_AR["brand"]["bg"])
        from PIL import ImageChops
        for n in r["files"]:
            with self.subTest(slide=n), self.Image.open(out / n) as im:
                self.assertEqual((im.format, im.mode, im.size), ("JPEG", "RGB", (1080, 1920)))
                self.assertFalse(im.info.get("progressive") or im.info.get("progression"))
                # Outside the safe area only brand.bg (16 px margin for JPEG blocks, small tolerance).
                solid = self.Image.new("RGB", (1080, 1920), bg)
                for region in ((0, 0, 1080, 204), (956, 0, 1080, 1920), (0, 1456, 1080, 1920), (0, 0, 44, 1920)):
                    diff = ImageChops.difference(im.crop(region), solid.crop(region)).getextrema()
                    self.assertLessEqual(max(hi for _, hi in diff), 10, (n, region))
        rec = json.loads((out / "record.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["renderer_version"], render.CAROUSEL_RENDERER_VERSION)
        self.assertEqual(rec["end_card"]["file"], "slide-04.jpg")
        self.assertEqual(rec["slides"][0]["hook_visual"], "blur")
        self.assertIn(rec["slides"][0]["caption_px"], render.CAPTION_SIZES)
        # U+00B7 handling: replaced by a substitute the Arabic font has, or (if none) left for the
        # whole-line DejaVu fallback; never silently dropped.
        drawn = rec["slides"][2]["text_drawn"]
        if rec["glyph_substitutions"]:
            self.assertNotIn("·", drawn)
            self.assertEqual(rec["glyph_substitutions"][0]["where"], "slides[2].text")
        else:
            self.assertIn("·", drawn)
        sheet = self.posters / "cleanstreak-cs-test-c01.contact.png"
        with self.Image.open(sheet) as im:
            self.assertEqual(im.size, (16 + 4 * (540 + 16), 16 + 44 + 960 + 16))
        for n in r["files"]:
            self.assertTrue((self.posters / f"cleanstreak-cs-test-c01-{n}").is_file())
        target = os.environ.get("CAROUSEL_SELFTEST_POSTERS")
        if target:
            pathlib.Path(target).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(sheet, pathlib.Path(target) / "selftest-carousel.contact.png")

        # Unchanged carousel: not re-encoded, contact sheet still written.
        sheet.unlink()
        before = (out / "slide-01.jpg").stat().st_mtime_ns
        r2 = self.render_it()
        self.assertEqual(r2["status"], "unchanged")
        self.assertTrue(sheet.is_file())
        self.assertEqual((out / "slide-01.jpg").stat().st_mtime_ns, before)

    def test_removed_slide_disappears(self):
        self.render_it()
        c = copy.deepcopy(CAROUSEL_AR)
        c["slides"] = c["slides"][:1]
        self.path.write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
        r = self.render_it()
        out = self.repo / "media" / "cleanstreak" / "cs-test-c01"
        self.assertEqual(sorted(p.name for p in out.glob("slide-*.jpg")), ["slide-01.jpg", "slide-02.jpg"])
        self.assertEqual(r["files"], ["slide-01.jpg", "slide-02.jpg"])

    def test_too_long_caption_is_refused(self):
        c = copy.deepcopy(CAROUSEL_AR)
        c["slides"][1]["text"] = "تابع المدة منذ توقفك واحتفل بإنجازاتك خطوة بخطوة مع تمارين عملية وكتب ومدرب"
        self.path.write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
        with self.assertRaisesRegex(render.StoryboardError, "does not fit"):
            self.render_it()


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg (main() probes drawtext)")
class CarouselMainTest(unittest.TestCase):
    """render.main() picks up carousels, renders them and lists them in body.md / report.json;
    a held carousel is schema-checked only."""

    def test_main(self):
        if _raqm_text() is None:
            self.skipTest("needs Pillow with raqm and an Arabic font")
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            repo, work, report = root / "repo", root / "work", root / "report"
            p = write_carousel(repo, copy.deepcopy(CAROUSEL_AR))
            Image.new("RGB", (1290, 2796), (226, 232, 240)).save(p.parent / "shot.png")
            held = copy.deepcopy(CAROUSEL_AR)
            held.update(id="cs-test-c02", _hold="claim check pending")
            write_carousel(repo, held, folder="carousel-held")
            argv = sys.argv
            sys.argv = ["render.py", "--repo", str(repo), "--work", str(work), "--report", str(report),
                        "--branch", "operator/test"]
            try:
                rc = render.main()
            finally:
                sys.argv = argv
            self.assertEqual(rc, 0)
            rep = json.loads((report / "report.json").read_text(encoding="utf-8"))
            by_id = {r.get("id") or r["storyboard"]: r for r in rep["results"]}
            self.assertEqual(by_id["cs-test-c01"]["status"], "rendered")
            heldr = by_id["content/cleanstreak/carousel-held/carousel.json"]
            self.assertEqual((heldr["status"], heldr["schema_check"]), ("held", "ok"))
            self.assertFalse((repo / "media" / "cleanstreak" / "cs-test-c02").exists())
            self.assertTrue((report / "posters" / "cleanstreak-cs-test-c01.contact.png").is_file())
            self.assertFalse((report / "posters" / "cleanstreak-cs-test-c02.contact.png").exists())
            body = (report / "body.md").read_text(encoding="utf-8")
            self.assertIn("4 slides (end card last)", body)
            self.assertIn("held, not rendered", body)


if __name__ == "__main__":
    unittest.main()
