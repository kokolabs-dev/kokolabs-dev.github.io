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


if __name__ == "__main__":
    unittest.main()
