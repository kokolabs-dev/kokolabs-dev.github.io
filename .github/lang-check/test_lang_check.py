#!/usr/bin/env python3
"""Offline tests for lang_check.py (no network): python3 -I .github/lang-check/test_lang_check.py"""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("lang_check", _HERE / "lang_check.py")
lc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lc)


def write(root, rel, obj):
    p = Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def fake_api(words, calls=None):
    """Flags each (word, category, issueType) at its UTF-16 offset in the request text."""
    def api(text, language):
        if calls is not None:
            calls.append((text, language))
        matches = []
        for word, cat, issue in words:
            i = text.find(word)
            if i < 0:
                continue
            matches.append({
                "offset": lc.u16len(text[:i]), "length": lc.u16len(word),
                "message": f"bad {word}", "shortMessage": "",
                "replacements": [{"value": word.upper()}],
                "rule": {"id": f"R_{cat}", "description": "", "issueType": issue,
                         "category": {"id": cat, "name": cat.title()}},
            })
        return {"matches": matches}
    return api


class Tree(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        write(self.root, "content/mishmish/mm-fr-001/storyboard.json", {
            "lang": "fr", "notes": "toujour in notes must be ignored",
            "_tracking": {"ct": "toujour"},
            "shots": [{"image": "https://x/y.jpg", "text": "Tes horaires\nsont toujour là"}],
            "end_card": {"app_name": "MishMish", "store_line": "Appli avec abonnement"},
        })
        write(self.root, "content/cleanstreak/cs-ar-r3-x/storyboard3.json", {
            "lang": "ar", "assets": {"a": {"title": "English title"}},
            "slides": [{"text": "😀 مرحبا خطأ", "sub": "سطر"}],
            "post_caption": "تعليق",
        })
        write(self.root, "content/mishmish/mm-fr-stills-009/still-set.json",
              {"lang": "fr", "footer": "Appli avec abonnement"})
        write(self.root, "content/mishmish/mm-fr-stills-009/frame-02.json", {"text": "Deux"})
        write(self.root, "content/mishmish/mm-fr-stills-009/frame-01.json", {"text": "Un"})
        write(self.root, "content/c16/strings-nl.json",
              {"_comment": "x", "home": {"title": "Altijd korrekt", "url": "https://a.be"},
               "list": ["Eén", "Twee"]})
        write(self.root, "content/c16/strings-xx.json", {"a": "Bonjour"})
        write(self.root, "content/cleanstreak/cs-ar-001/post.json", {"lang": "ar", "caption": "x y"})
        write(self.root, "content/other/strings-fr.json", {"a": "pas dans c16"})

    def tearDown(self):
        self.tmp.cleanup()

    def entries(self):
        return {e["file"]: e for e in lc.discover(self.root, "content")}

    def test_discovery_and_language(self):
        e = self.entries()
        self.assertEqual(sorted(e), sorted([
            "content/c16/strings-nl.json", "content/c16/strings-xx.json",
            "content/cleanstreak/cs-ar-r3-x/storyboard3.json",
            "content/mishmish/mm-fr-001/storyboard.json",
            "content/mishmish/mm-fr-stills-009/still-set.json"]))
        self.assertEqual(e["content/mishmish/mm-fr-001/storyboard.json"]["language"], "fr-BE")
        self.assertEqual(e["content/c16/strings-nl.json"]["language"], "nl-BE")
        self.assertEqual(e["content/c16/strings-nl.json"]["language_source"], "path")
        self.assertEqual(e["content/cleanstreak/cs-ar-r3-x/storyboard3.json"]["language"], "ar")
        self.assertIsNone(e["content/c16/strings-xx.json"]["language"])

    def test_extraction(self):
        e = self.entries()
        sb = [i["text"] for i in e["content/mishmish/mm-fr-001/storyboard.json"]["items"]]
        self.assertEqual(sb, ["Tes horaires\nsont toujour là", "Appli avec abonnement"])
        s3 = [i["where"] for i in e["content/cleanstreak/cs-ar-r3-x/storyboard3.json"]["items"]]
        self.assertEqual(s3, ["slides[0].text", "slides[0].sub", "post_caption"])
        ss = [(i["where"], i["text"]) for i in e["content/mishmish/mm-fr-stills-009/still-set.json"]["items"]]
        self.assertEqual(ss, [("footer", "Appli avec abonnement"),
                              ("frame-01.json:text", "Un"), ("frame-02.json:text", "Deux")])
        st = [(i["where"], i["text"]) for i in e["content/c16/strings-nl.json"]["items"]]
        self.assertEqual(st, [("home.title", "Altijd korrekt"), ("list[0]", "Eén"), ("list[1]", "Twee")])

    def test_run_severity_offsets_allowlist(self):
        write(self.root, "content/lang-check-allow.json", {"entries": [
            {"match": "Twee", "lang": "nl", "reason": "test"},
            {"match": "Nooit", "reason": "unused"}]})
        calls = []
        api = fake_api([("toujour", "TYPOS", "misspelling"), ("korrekt", "TYPOS", "misspelling"),
                        ("Twee", "GRAMMAR", "grammar"), ("خطأ", "TYPOS", "misspelling"),
                        ("abonnement", "STYLE", "style")], calls)
        rep = lc.run(self.root, "content", str(Path(self.root) / "content/lang-check-allow.json"), api)
        by = {(m["file"].split("/")[-1], m["match"]): m for m in rep["matches"]}
        self.assertEqual(by[("storyboard.json", "toujour")]["severity"], "blocking")
        self.assertEqual(by[("storyboard.json", "toujour")]["where"], "shots[0].text")
        self.assertEqual(by[("storyboard.json", "toujour")]["replacements"], ["TOUJOUR"])
        # emoji before the word: UTF-16 offsets must still map to the right characters
        self.assertEqual(by[("storyboard3.json", "خطأ")]["where"], "slides[0].text")
        self.assertEqual(by[("strings-nl.json", "korrekt")]["severity"], "blocking")
        self.assertEqual(by[("strings-nl.json", "Twee")]["severity"], "justified")
        self.assertEqual(by[("storyboard.json", "abonnement")]["severity"], "style")
        self.assertEqual(rep["totals"]["blocking"], 3)
        self.assertEqual(rep["totals"]["files_skipped"], 1)
        self.assertEqual(rep["result"], "fail")
        self.assertEqual(lc.exit_code(rep), 1)
        self.assertEqual([a["match"] for a in rep["unused_allow_entries"]], ["Nooit"])
        # one request per file, caption line breaks flattened, strings joined by paragraph breaks
        self.assertEqual(len(calls), 4)
        fr = [c for c in calls if "toujour" in c[0]][0]
        self.assertEqual(fr, ("Tes horaires sont toujour là\n\nAppli avec abonnement", "fr-BE"))
        md = lc.render_md(rep, "operator/x", "abc")
        self.assertIn("FAIL (red)", md)
        self.assertIn("toujour", md)

    def test_style_only_is_green(self):
        rep = lc.run(self.root, "content", None, fake_api([("abonnement", "STYLE", "style"),
                                                           ("Deux", "TYPOGRAPHY", "typographical")]))
        self.assertEqual(rep["result"], "pass")
        self.assertEqual(lc.exit_code(rep), 0)

    def test_api_error_is_red(self):
        def broken(text, language):
            raise lc.CheckError("HTTP 503")
        rep = lc.run(self.root, "content", None, broken)
        self.assertEqual(rep["result"], "error")
        self.assertEqual(lc.exit_code(rep), 2)

    def test_allowlist_without_reason_is_error(self):
        write(self.root, "content/lang-check-allow.json", {"entries": [{"match": "x"}]})
        rep = lc.run(self.root, "content", str(Path(self.root) / "content/lang-check-allow.json"),
                     fake_api([]))
        self.assertEqual(rep["result"], "error")

    def test_expectations(self):
        rep = lc.run(self.root, "content", None, fake_api([("korrekt", "TYPOS", "misspelling")]))
        exp = Path(self.root) / "expected.json"
        exp.write_text(json.dumps({"expect": [{"file": "c16/strings-nl.json", "match": "korrekt"}]}))
        ok, _ = lc.check_expectations(rep, exp)
        self.assertTrue(ok)
        exp.write_text(json.dumps({"expect": [{"file": "mm-fr-001/storyboard.json", "match": "toujour"}]}))
        ok, lines = lc.check_expectations(rep, exp)
        self.assertFalse(ok)
        self.assertIn("MISSING", lines[0])


class Units(unittest.TestCase):
    def test_normalize_lang(self):
        self.assertEqual(lc.normalize_lang("fr"), "fr-BE")
        self.assertEqual(lc.normalize_lang("nl_BE"), "nl-BE")
        self.assertEqual(lc.normalize_lang("ar-SA"), "ar")
        self.assertEqual(lc.normalize_lang("fr-FR"), "fr-FR")
        self.assertIsNone(lc.normalize_lang("klingon"))

    def test_u16(self):
        s = "a😀b"
        self.assertEqual(lc.u16len(s), 4)
        self.assertEqual(lc.u16_to_index(s, 3), 2)
        self.assertEqual(lc.u16_to_index(s, 99), 3)

    def test_chunks_split_under_limit(self):
        items = [{"where": str(i), "text": "x" * 100} for i in range(10)]
        chunks = lc.build_chunks(items, max_bytes=350)
        self.assertEqual([len(c) for c in chunks], [3, 3, 3, 1])

    def test_limiter(self):
        t = [0.0]
        slept = []

        def sleep(d):
            slept.append(round(d, 2))
            t[0] += d
        lim = lc.Limiter(min_interval=3.5, bytes_per_minute=100, sleep=sleep, clock=lambda: t[0])
        lim.wait(60)
        lim.wait(10)            # min interval only
        self.assertEqual(slept, [3.5])
        lim.wait(60)            # 130 > 100 bytes in the window: waits for the first call to age out
        self.assertGreaterEqual(t[0], 60.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
