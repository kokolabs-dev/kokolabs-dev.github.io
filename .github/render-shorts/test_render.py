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
import render3  # noqa: E402  (stdlib-only at import time; Pillow is imported lazily)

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


R3_BASE = {
    "schema": 3,
    "kind": "carousel",
    "variant": "before-after",
    "app": "mishmish",
    "id": "mm-test-r3-001",
    "lang": "en",
    "assets": {"screen": {"type": "image", "source": "app",
                          "url": "https://is1-ssl.mzstatic.com/image/thumb/x/1290x2796bb.jpg",
                          "page_url": "https://apps.apple.com/us/app/id6788795610"}},
    "slides": [{"asset": "screen", "crop": [0.2, 0.4, 0.8, 0.85], "text": "Before"},
               {"asset": "screen", "crop": [0.2, 0.4, 0.8, 0.85], "text": "After"}],
    "post_caption": "MishMish Pro is an auto-renewing subscription.",
}


class Render3BandTest(unittest.TestCase):
    """Optional "band": "solid" (13 Dec 2026). Without it the band alpha stays BAND_ALPHA (224)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name)
        self.sb_path = self.repo / "content" / "mishmish" / "mm-test-r3-001" / "storyboard3.json"
        self.sb_path.parent.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def alphas(self, sb: dict) -> list[int]:
        return [s["band_alpha"] for s in render3.validate(sb, self.sb_path, self.repo)["slides"]]

    def test_default_band_is_unchanged(self):
        self.assertEqual(render3.BAND_ALPHA, 224)
        self.assertEqual(render3.RENDERER3_VERSION, "3.0")  # a bump would re-render every app's media
        self.assertEqual(self.alphas(copy.deepcopy(R3_BASE)), [224, 224])

    def test_top_level_solid_band(self):
        sb = copy.deepcopy(R3_BASE)
        sb["band"] = "solid"
        self.assertEqual(self.alphas(sb), [255, 255])

    def test_per_slide_solid_band(self):
        sb = copy.deepcopy(R3_BASE)
        sb["slides"][1]["band"] = "solid"
        self.assertEqual(self.alphas(sb), [224, 255])

    def test_other_band_values_are_refused(self):
        for value in ("opaque", "SOLID", 255, None, ""):
            with self.subTest(value=value):
                sb = copy.deepcopy(R3_BASE)
                sb["band"] = value
                with self.assertRaisesRegex(render3.StoryboardError, "band must be \"solid\""):
                    render3.validate(sb, self.sb_path, self.repo)
                sb = copy.deepcopy(R3_BASE)
                sb["slides"][0]["band"] = value
                with self.assertRaisesRegex(render3.StoryboardError, r"slides\[0\]\.band must be"):
                    render3.validate(sb, self.sb_path, self.repo)

    def test_repo_storyboards_with_solid_band_validate(self):
        """Every storyboard3.json in the checkout that uses "band" passes schema-3 validation."""
        for p in sorted((REPO / "content").rglob("storyboard3.json")):
            sb = json.loads(p.read_text(encoding="utf-8"))
            parts = [sb] + list(sb.get("shots") or []) + list(sb.get("slides") or [])
            if not any(isinstance(d, dict) and "band" in d for d in parts):
                continue
            with self.subTest(storyboard=p.relative_to(REPO).as_posix()):
                render3.validate(sb, p, REPO)


class Render3PadTest(unittest.TestCase):
    """Optional slide "fit": "pad" (15 Dec 2026), the one exception to full-bleed. Default stays "cover"."""

    STOCK = {"type": "image", "source": "pexels",
             "url": "https://images.pexels.com/photos/1/pexels-photo-1.jpeg",
             "page_url": "https://www.pexels.com/photo/x-1/",
             "licence_url": "https://www.pexels.com/license/",
             "declared": ["no-identifiable-faces", "no-logos", "not-ai-generated"]}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name)
        self.sb_path = self.repo / "content" / "mishmish" / "mm-test-r3-001" / "storyboard3.json"
        self.sb_path.parent.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def slides(self, sb: dict) -> list[dict]:
        return render3.validate(sb, self.sb_path, self.repo)["slides"]

    def test_default_is_cover_and_version_unchanged(self):
        self.assertEqual(render3.RENDERER3_VERSION, "3.0")
        self.assertEqual([(s["fit"], s["pad_colour"]) for s in self.slides(copy.deepcopy(R3_BASE))],
                         [("cover", None), ("cover", None)])

    def test_pad_on_one_app_slide(self):
        sb = copy.deepcopy(R3_BASE)
        sb["slides"][1]["fit"] = "pad"
        self.assertEqual([s["fit"] for s in self.slides(sb)], ["cover", "pad"])
        sb["slides"][1]["pad_colour"] = "#12AB34"
        self.assertEqual(self.slides(sb)[1]["pad_colour"], "#12ab34")

    def test_bad_values_are_refused(self):
        for key, value, msg in (("fit", "contain", r"slides\[1\]\.fit must be"),
                                ("fit", None, r"slides\[1\]\.fit must be"),
                                ("fit", "PAD", r"slides\[1\]\.fit must be")):
            with self.subTest(value=value):
                sb = copy.deepcopy(R3_BASE)
                sb["slides"][1][key] = value
                with self.assertRaisesRegex(render3.StoryboardError, msg):
                    render3.validate(sb, self.sb_path, self.repo)
        for colour in ("red", "#12345", "#gggggg", 0x121212):
            with self.subTest(colour=colour):
                sb = copy.deepcopy(R3_BASE)
                sb["slides"][1].update(fit="pad", pad_colour=colour)
                with self.assertRaisesRegex(render3.StoryboardError, "pad_colour must be"):
                    render3.validate(sb, self.sb_path, self.repo)
        sb = copy.deepcopy(R3_BASE)
        sb["slides"][1]["pad_colour"] = "#121212"
        with self.assertRaisesRegex(render3.StoryboardError, "only applies with"):
            render3.validate(sb, self.sb_path, self.repo)

    def test_pad_is_refused_on_stock(self):
        sb = copy.deepcopy(R3_BASE)
        sb["assets"]["photo"] = copy.deepcopy(self.STOCK)
        sb["slides"][0] = {"asset": "photo", "text": "Before", "fit": "pad"}
        with self.assertRaisesRegex(render3.StoryboardError, "only for app screens"):
            render3.validate(sb, self.sb_path, self.repo)

    def test_geometry_contains_inside_safe_zone_without_upscale(self):
        self.assertEqual(render3.PAD_H, 1440)
        # cs-en-r3-ba-001 slide 2: crop [0.105, 0.28, 0.895, 0.785] of 1290x2796 -> ffmpeg 1018x1410
        self.assertEqual(render3.pad_geometry(1018, 1410), (1.0, 1018, 1410, 31, 15))
        # small crop: never upscaled, centred in the 1080x1440 box
        self.assertEqual(render3.pad_geometry(500, 700), (1.0, 500, 700, 290, 370))
        # large crop: scaled down to fit the height
        s, w, h, x, y = render3.pad_geometry(1290, 2796)
        self.assertAlmostEqual(s, 1440 / 2796)
        self.assertEqual((h, y), (1440, 0))
        self.assertLessEqual(x + w, render3.W)
        # wide crop: limited by the width
        s, w, h, x, y = render3.pad_geometry(2160, 1000)
        self.assertEqual((s, w, h, x, y), (0.5, 1080, 500, 0, 470))
        for cw, ch in ((1018, 1410), (500, 700), (1290, 2796), (2160, 1000), (3000, 3000)):
            s, w, h, x, y = render3.pad_geometry(cw, ch)
            self.assertLessEqual(s, 1.0)
            self.assertGreaterEqual(min(x, y), 0)
            self.assertLessEqual(y + h, render3.PAD_H)
            self.assertLessEqual(x + w, render3.W)

    def test_edge_colour_is_bottom_median(self):
        try:
            from PIL import Image, ImageDraw
        except ImportError:
            self.skipTest("Pillow not installed")
        im = Image.new("RGB", (100, 50), (200, 0, 0))
        ImageDraw.Draw(im).rectangle((0, 46, 99, 49), fill=(18, 18, 18))
        ImageDraw.Draw(im).rectangle((0, 46, 9, 49), fill=(255, 255, 255))  # a glyph foot: minority
        self.assertEqual(render3.edge_colour(im), "#121212")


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


if __name__ == "__main__":
    unittest.main()
