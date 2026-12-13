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


EVENT_CARD = {"asset": "screen", "canvas": "landscape", "crop": [0.1, 0.275, 0.9, 0.8],
              "backdrop": "#0f2f2a", "inset": [0.25, 0.13, 0.75, 0.74], "label": "Demo data", "text": ""}
EVENT_DETAILS = {"asset": "screen", "crop": [0.085, 0.245, 0.915, 0.915],
                 "backdrop": "#0f2f2a", "inset": [0.07, 0.10, 0.93, 0.76], "label": "Demo data", "text": ""}


class Render3CanvasTest(unittest.TestCase):
    """Optional per-slide canvas / backdrop / inset / label (13 Dec 2026, App Store In-App Event media:
    card 1920x1080, details 1080x1920). Without the keys a slide is the 1080x1920 full-bleed slide as before."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name)
        self.sb_path = self.repo / "content" / "mishmish" / "mm-test-r3-001" / "storyboard3.json"
        self.sb_path.parent.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def slides(self, sb: dict) -> list[dict]:
        return render3.validate(sb, self.sb_path, self.repo)["slides"]

    def event(self) -> dict:
        sb = copy.deepcopy(R3_BASE)
        sb["slides"] = [copy.deepcopy(EVENT_CARD), copy.deepcopy(EVENT_DETAILS)]
        return sb

    def refused(self, sb: dict, pattern: str) -> None:
        with self.assertRaisesRegex(render3.StoryboardError, pattern):
            render3.validate(sb, self.sb_path, self.repo)

    def test_default_slide_is_unchanged(self):
        self.assertEqual(render3.CANVAS["portrait"], (1080, 1920))
        for s in self.slides(copy.deepcopy(R3_BASE)):
            self.assertEqual((s["canvas"], s["size"], s["backdrop"], s["inset"], s["label"]),
                             ("portrait", (1080, 1920), None, None, ""))

    def test_event_card_is_1920x1080_and_details_1080x1920(self):
        card, details = self.slides(self.event())
        self.assertEqual(card["size"], (1920, 1080))
        self.assertEqual(details["size"], (1080, 1920))
        self.assertEqual(card["inset"], (0.25, 0.13, 0.75, 0.74))
        self.assertEqual((card["label"], card["text"]), ("Demo data", ""))

    def test_backdrop_without_inset_uses_whole_canvas(self):
        sb = self.event()
        del sb["slides"][1]["inset"]
        self.assertEqual(self.slides(sb)[1]["inset"], (0.0, 0.0, 1.0, 1.0))

    def test_landscape_slide_refuses_caption_text(self):
        sb = self.event()
        sb["slides"][0]["text"] = "New Year"
        self.refused(sb, "landscape slide carries no caption")

    def test_text_still_required_without_label(self):
        sb = copy.deepcopy(R3_BASE)
        sb["slides"][0]["text"] = ""
        self.refused(sb, r"slides\[0\]\.text is required")

    def test_bad_layout_values_are_refused(self):
        cases = [("canvas", "square", "canvas must be"), ("backdrop", "green", "backdrop must be"),
                 ("backdrop", None, "backdrop must be"), ("inset", [0, 0, 1], "inset must be"),
                 ("inset", [0.5, 0, 0.55, 1], "at least 0.1 apart"),
                 ("label", "one two three four five", "at most 4"), ("label", "Free data", "must not say")]
        for key, value, pattern in cases:
            with self.subTest(key=key, value=value):
                sb = self.event()
                sb["slides"][0][key] = value
                self.refused(sb, pattern)

    def test_inset_and_label_need_a_backdrop(self):
        for key in ("inset", "label"):
            with self.subTest(key=key):
                sb = self.event()
                del sb["slides"][1]["backdrop"]
                if key == "inset":
                    del sb["slides"][1]["label"]
                    sb["slides"][1]["text"] = "After"
                else:
                    del sb["slides"][1]["inset"]
                self.refused(sb, "needs a backdrop")

    def test_full_bleed_base_command_is_byte_identical(self):
        """slide_base without the new keys builds exactly the ffmpeg filter it built before."""
        calls = []
        orig = render3.run
        render3.run = lambda cmd: calls.append(cmd)
        try:
            out = render3.slide_base({"type": "image", "name": "screen"}, pathlib.Path("in.jpg"), 0.0,
                                     (0.2, 0.4, 0.8, 0.85), pathlib.Path("base.png"))
        finally:
            render3.run = orig
        self.assertIsNone(out)
        vf = calls[0][calls[0].index("-vf") + 1]
        self.assertEqual(vf, "crop=w=trunc(iw*0.60000/2)*2:h=trunc(ih*0.45000/2)*2:x=iw*0.20000:y=ih*0.40000,"
                             "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,"
                             "setsar=1,format=rgb24")

    def test_repo_event_storyboards_validate(self):
        """The CleanStreak New Year event media (content/cleanstreak/cs-ny27-event-*): card + details."""
        boards = sorted((REPO / "content" / "cleanstreak").glob("cs-ny27-event-*/storyboard3.json"))
        self.assertEqual(len(boards), 3)
        for p in boards:
            with self.subTest(storyboard=p.relative_to(REPO).as_posix()):
                spec = render3.validate(json.loads(p.read_text(encoding="utf-8")), p, REPO)
                self.assertEqual([s["size"] for s in spec["slides"]], [(1920, 1080), (1080, 1920)])
                self.assertTrue(all(s["label"] and not s["text"] for s in spec["slides"]))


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
