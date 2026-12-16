#!/usr/bin/env python3
"""Unit tests for render.py storyboard validation (stdlib only, no ffmpeg needed).

Run:  python3 -I -m unittest discover -s .github/render-shorts -p "test_*.py" -v
"""
from __future__ import annotations

import copy
import json
import pathlib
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

    def test_text_only_carousel916(self):
        path = self.write()
        frame = self.dir / "frame-01.json"
        hook = {"text": "٦٠٠ سيجارة\nفي ٣٠ يوم"}
        frame.write_text(json.dumps(hook), encoding="utf-8")
        with self.assertRaisesRegex(render.StoryboardError, "image is required"):
            render.validate_still_set(path, self.repo)
        settings = json.loads(path.read_text(encoding="utf-8"))
        settings["sizes"] = ["carousel916"]
        path.write_text(json.dumps(settings), encoding="utf-8")
        spec, _ = render.validate_still_set(path, self.repo)
        self.assertIsNone(spec["frames"][0]["image"])
        self.assertIsNone(spec["frames"][0]["crop"])
        self.assertEqual(render.STILL_TEXT_ONLY_SIZES, (96, 88, 80))
        with self.assertRaises(render.StoryboardError):
            render.fit_caption("word", lambda line, fs: 12 * fs, "hook",
                               sizes=render.STILL_TEXT_ONLY_SIZES, max_w=920)
        for extra, error in [({"text": "تمارين يومية"}, "truth guard"),
                             ({"crop": [0, 0, 1, 1]}, "requires an image"),
                             ({"image": ""}, "image is required")]:
            frame.write_text(json.dumps({**hook, **extra}), encoding="utf-8")
            with self.subTest(extra=extra), self.assertRaisesRegex(render.StoryboardError, error):
                render.validate_still_set(path, self.repo)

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

    def test_text_only_layout_and_footer(self):
        if not _pillow():
            self.skipTest("needs Pillow")
        from PIL import Image, ImageChops, ImageDraw
        from unittest.mock import Mock

        # Fixed ink metrics isolate placement from system fonts and shaping support.
        rt = Mock(Image=Image, ImageDraw=ImageDraw)
        rt.pick.return_value = (None, "rtl")
        rt.ink_box.return_value = (0, -72, 300, 16)

        def write_png(path, line, font, direction, size, pos, color, **kwargs):
            layer = Image.new("RGBA", size)
            layer.paste(color + (255,), (render.END_PAD, render.END_PAD,
                                         render.END_PAD + 300, render.END_PAD + 88))
            layer.save(path)

        rt.write_png.side_effect = write_png
        frame = {"name": "frame-01", "fit": {self.SIZE: (96, ["٦٠٠ سيجارة", "في ٣٠ يوم"])}}
        spec = {"brand": dict(render.DEFAULT_BRAND), "footer": "يلزم اشتراك للمستخدمين الجدد"}
        with tempfile.TemporaryDirectory() as tmp:
            im = render.render_still(frame, None, self.SIZE, spec, rt, pathlib.Path(tmp))
        bg = Image.new("RGB", im.size, render.hex_rgb(spec["brand"]["bg"]))
        diff = ImageChops.difference(im, bg)
        top, bottom = render.still_geometry(self.SIZE)["footer"]
        self.assertIsNotNone(diff.crop((0, top, 1080, bottom)).getbbox())
        x0, y0, x1, y1 = diff.crop((0, 0, 1080, top)).getbbox()
        self.assertEqual((x0 + x1) // 2, 500)
        self.assertAlmostEqual((y0 + y1) // 2, 840, delta=24)
        self.assertTrue(render.box_in_safe(self.SIZE, diff.getbbox()))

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
            hook = {"name": "frame-02", "fit": {self.SIZE: render.fit_caption(
                "٦٠٠ سيجارة\nفي ٣٠ يوم", measure, "hook", sizes=render.STILL_TEXT_ONLY_SIZES, max_w=tx1 - tx0)}}
            slide = render.render_still(hook, None, self.SIZE, spec, rt, work)
            self.assertEqual(slide.crop((0, 0, 1080, 500)).getcolors(), [(1080 * 500, bg)])
            self.assertNotEqual(slide.crop((40, 650, 960, 1030)).getcolors(), [(920 * 380, bg)])


if __name__ == "__main__":
    unittest.main()
