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
from unittest import mock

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


class Render3TitleFadeTest(unittest.TestCase):
    def setUp(self):
        self.path = REPO / "content" / "mishmish" / "mm-test-r3-001" / "storyboard3.json"
        self.sb = copy.deepcopy(R3_BASE)
        shots = self.sb.pop("slides")
        for shot in shots:
            shot["captions"] = [{"text": shot.pop("text")}]
        del self.sb["variant"]
        self.sb.update(kind="video", shots=shots, end_card=BASE["end_card"].copy(),
                       sound={"source": "pixabay", "title": "Test",
                              "url": "https://cdn.pixabay.com/test.mp3",
                              "page_url": "https://pixabay.com/music/test/",
                              "licence_url": "https://pixabay.com/service/license-summary/"})

    def test_title_fade_range(self):
        for value in (-0.01, 0.51, False, "0", None):
            with self.subTest(value=value), self.assertRaisesRegex(render3.StoryboardError, r"end_card\.title_fade"):
                self.sb["end_card"]["title_fade"] = value
                render3.validate(self.sb, self.path, REPO)

    def test_title_fade_filter(self):
        te = mock.Mock()
        te.fit.return_value = (52, ["Text"])
        for options, expected in [({}, ",fade=t=in:st=0:d=0.35:alpha=1"),
                                  ({"title_fade": 0}, ""),
                                  ({"title_fade": 0.00001}, ",fade=t=in:st=0:d=0.00001:alpha=1"),
                                  ({"title_fade": 0.5}, ",fade=t=in:st=0:d=0.5:alpha=1")]:
            with self.subTest(options=options), mock.patch.object(render3, "run") as run:
                self.sb["end_card"].update(options)
                end = render3.validate(self.sb, self.path, REPO)["end"]
                self.assertEqual(end.get("title_fade"), options.get("title_fade"))
                render3.render_end_card(end, pathlib.Path("last.mp4"), te, self.path.parent)
                cmd = run.call_args.args[0]
                self.assertEqual(cmd[cmd.index("-filter_complex") + 1],
                                 "[0:v]gblur=sigma=30,eq=brightness=-0.2:saturation=0.75[bg];"
                                 f"[1:v]format=rgba{expected}[t];[bg][t]overlay=0:0,format=yuv420p[out]")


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
