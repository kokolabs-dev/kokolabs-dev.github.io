#!/usr/bin/env python3
"""Unit tests for render.py and render3.py storyboard validation (stdlib only, no ffmpeg needed).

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
import render3  # noqa: E402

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


QUIZ_PHOTO = {
    "type": "image",
    "source": "pexels",
    "url": "https://images.pexels.com/photos/25037492/pexels-photo-25037492.jpeg",
    "page_url": "https://www.pexels.com/photo/brick-building-by-the-street-25037492/",
    "licence_url": "https://www.pexels.com/license/",
    "declared": ["no-identifiable-faces", "no-logos", "not-ai-generated"],
}
QUIZ_APP_SCREEN = {
    "type": "image",
    "source": "app",
    "url": "https://is1-ssl.mzstatic.com/image/thumb/test/1290x2796bb.jpg",
    "page_url": "https://apps.apple.com/be/app/id6700000000",
}
QUIZ = {
    "schema": 3,
    "kind": "carousel",
    "variant": "quiz",
    "prelaunch": True,
    "app": "anglemort",
    "id": "am-fr-q-test",
    "lang": "fr-BE",
    "assets": {"photo": QUIZ_PHOTO},
    "slides": [
        {"asset": "photo", "text": "Camionnette à droite. Ta rue est plus large.",
         "sub": "Pas de panneau, pas de marquage. Qui passe ?"},
        {"asset": "photo", "crop": [0.1, 0.1, 0.9, 0.9], "caption_style": "band", "text": "A, B ou C ?",
         "answers": ["A. Je passe, ma rue est plus large.", "B. Je la laisse passer.",
                     "C. Je passe si j'arrive avant elle."]},
        {"asset": "photo", "text": "B : tu la laisses passer.",
         "sub": "Sans panneau ni marquage : priorité de droite.", "cite": "Code de la route, art. 12.3.1"},
        {"type": "brand", "bg": "#1B1F2A", "text": "Angle Mort",
         "sub": "Bientôt sur l'App Store.\n12,99 €, une seule fois.\nPas d'abonnement."},
    ],
    "post_caption": "Réponse B : priorité de droite. Angle Mort arrive bientôt. 12,99 €, une seule fois. "
                    "Pas d'abonnement.",
}
APP_END_SLIDE = {"asset": "screen", "crop": [0.06, 0.26, 0.94, 0.96], "text": "Angle Mort",
                 "sub": "Sur l'App Store. 12,99 €, sans abonnement."}


class Render3QuizCarouselTest(unittest.TestCase):
    """render3 'quiz' carousel variant (3-4 slides) and its prelaunch brand end slide."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name)
        self.sb_path = self.repo / "content" / "anglemort" / "am-fr-q-test" / "storyboard3.json"
        self.sb_path.parent.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def validate(self, sb: dict) -> dict:
        return render3.validate(sb, self.sb_path, self.repo)

    def quiz(self) -> dict:
        return copy.deepcopy(QUIZ)

    def test_valid_prelaunch_quiz_with_4_slides_passes(self):
        spec = self.validate(self.quiz())
        self.assertEqual(spec["variant"], "quiz")
        self.assertTrue(spec["prelaunch"])
        self.assertEqual(len(spec["slides"]), 4)
        self.assertEqual(spec["slides"][1]["answers"][1], "B. Je la laisse passer.")
        self.assertEqual(spec["slides"][2]["cite"], "Code de la route, art. 12.3.1")
        self.assertEqual(spec["slides"][3]["type"], "brand")
        self.assertIsNone(spec["slides"][3]["asset"])

    def test_quiz_without_prelaunch_still_needs_an_app_last_slide(self):
        no_flag = self.quiz()
        del no_flag["prelaunch"]
        with self.subTest(last="brand slide"):
            with self.assertRaisesRegex(render3.StoryboardError, "brand slide is only allowed"):
                self.validate(no_flag)
        stock_end = copy.deepcopy(no_flag)
        stock_end["slides"][3] = {"asset": "photo", "text": "Angle Mort", "sub": "Bientôt. Pas d'abonnement."}
        with self.subTest(last="stock photo"):
            with self.assertRaisesRegex(render3.StoryboardError, "last slide must show the app"):
                self.validate(stock_end)
        three = copy.deepcopy(no_flag)
        del three["slides"][3]
        with self.subTest(last="3-slide quiz ending on stock"):
            with self.assertRaisesRegex(render3.StoryboardError, "last slide must show the app"):
                self.validate(three)
        app_end = copy.deepcopy(no_flag)
        app_end["assets"]["screen"] = copy.deepcopy(QUIZ_APP_SCREEN)
        app_end["slides"][3] = copy.deepcopy(APP_END_SLIDE)
        with self.subTest(last="real app screen"):
            self.validate(app_end)

    def test_prelaunch_quiz_shows_no_app_screens(self):
        sb = self.quiz()
        sb["assets"]["screen"] = copy.deepcopy(QUIZ_APP_SCREEN)
        sb["slides"][3] = copy.deepcopy(APP_END_SLIDE)
        with self.assertRaisesRegex(render3.StoryboardError, "prelaunch carousel shows no app screens"):
            self.validate(sb)

    def test_quiz_with_5_slides_is_refused(self):
        sb = self.quiz()
        sb["slides"].insert(3, copy.deepcopy(sb["slides"][2]))
        with self.assertRaisesRegex(render3.StoryboardError, "3 or 4 slides"):
            self.validate(sb)
        sb = self.quiz()
        sb["slides"] = sb["slides"][:2]
        with self.assertRaisesRegex(render3.StoryboardError, "3 or 4 slides"):
            self.validate(sb)

    def test_quiz_with_free_or_gratuit_is_refused(self):
        cases = {
            "hook": lambda sb: sb["slides"][0].__setitem__("text", "Permis gratuit ? Qui passe ?"),
            "answer": lambda sb: sb["slides"][1]["answers"].__setitem__(2, "C. Je passe, c'est free."),
            "cite": lambda sb: sb["slides"][2].__setitem__("cite", "Code gratuit, art. 12.3.1"),
            "brand slide": lambda sb: sb["slides"][3].__setitem__("sub", "Appli gratuite. Pas d'abonnement."),
            "post caption": lambda sb: sb.__setitem__("post_caption", "Essai gratuit. Pas d'abonnement."),
        }
        for where, change in cases.items():
            with self.subTest(where=where):
                sb = self.quiz()
                change(sb)
                with self.assertRaisesRegex(render3.StoryboardError, "must not say"):
                    self.validate(sb)

    def test_quiz_end_slide_and_post_caption_name_the_subscription(self):
        sb = self.quiz()
        sb["slides"][3]["sub"] = "Bientôt sur l'App Store. 12,99 €, une seule fois."
        with self.assertRaisesRegex(render3.StoryboardError, "the last slide must name the subscription"):
            self.validate(sb)
        sb = self.quiz()
        sb["post_caption"] = "Réponse B : priorité de droite."
        with self.assertRaisesRegex(render3.StoryboardError, "post_caption must name the subscription"):
            self.validate(sb)

    def test_quiz_answer_lines(self):
        sb = self.quiz()
        sb["slides"][1]["answers"][0] = "A. Je passe parce que ma rue est bien plus large."
        with self.assertRaisesRegex(render3.StoryboardError, r"answers\[0\] has 11 words"):
            self.validate(sb)
        sb = self.quiz()
        sb["slides"][1]["answers"].append("D. Je klaxonne.")
        with self.assertRaisesRegex(render3.StoryboardError, "2 or 3 short answer lines"):
            self.validate(sb)
        sb = self.quiz()
        sb["slides"][1]["sub"] = "Une seule bonne réponse."
        with self.assertRaisesRegex(render3.StoryboardError, "answers instead of sub"):
            self.validate(sb)
        sb = self.quiz()
        sb["slides"][0]["answers"] = ["A. Oui.", "B. Non."]
        with self.assertRaisesRegex(render3.StoryboardError, "only allowed on slide 2"):
            self.validate(sb)

    def test_quiz_hook_must_be_a_stock_photo_and_brand_colour_readable(self):
        sb = self.quiz()
        del sb["prelaunch"]
        sb["assets"]["screen"] = copy.deepcopy(QUIZ_APP_SCREEN)
        sb["slides"][0]["asset"] = "screen"
        sb["slides"][0]["crop"] = [0.06, 0.26, 0.94, 0.96]
        with self.assertRaisesRegex(render3.StoryboardError, "hook slide must be a full-bleed stock photo"):
            self.validate(sb)
        sb = self.quiz()
        sb["slides"][3]["bg"] = "#F5F0E6"
        with self.assertRaisesRegex(render3.StoryboardError, "too light for white text"):
            self.validate(sb)

    def test_other_variants_keep_their_rules(self):
        sb = self.quiz()
        sb["variant"] = "before-after"
        with self.assertRaisesRegex(render3.StoryboardError, "only allowed on a quiz carousel"):
            self.validate(sb)
        del sb["prelaunch"]
        sb["slides"] = [copy.deepcopy(QUIZ["slides"][0]), copy.deepcopy(QUIZ["slides"][0])]
        with self.assertRaisesRegex(render3.StoryboardError, "last slide must show the app"):
            self.validate(sb)
        sb["slides"].append(copy.deepcopy(QUIZ["slides"][0]))
        with self.assertRaisesRegex(render3.StoryboardError, "exactly 2 slides"):
            self.validate(sb)
        sb["slides"] = [copy.deepcopy(QUIZ["slides"][0]), copy.deepcopy(QUIZ["slides"][3])]
        with self.assertRaisesRegex(render3.StoryboardError, "brand slide is only allowed"):
            self.validate(sb)

    def test_example_anglemort_quiz_storyboard_is_valid(self):
        p = REPO / "content" / "anglemort" / "am-fr-q-001c-priorite-droite" / "storyboard3.json"
        sb = json.loads(p.read_text(encoding="utf-8"))
        spec = render3.validate(sb, p, REPO)
        self.assertEqual((spec["variant"], len(spec["slides"]), spec["prelaunch"]), ("quiz", 4, True))


if __name__ == "__main__":
    unittest.main()
