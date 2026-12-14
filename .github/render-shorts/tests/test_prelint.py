"""Offline regression checks. No fonts, media, network or Pillow required."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import render3 as r
import prelint

FIX = HERE / "fixtures"
CS = "cs-en-r3-ba-001"
CAT = "mm-ar-r10-f3-which-cat-001"
FIVE = "mm-ar-r9-f3-5adhans-002"
FR = "mm-fr-r16-f1-calme-priere-001"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Layout:
    """Replay recorded carousel wraps. Synthetic boxes isolate the rule boundaries."""
    bbox = (65, 115, 950, 1536)

    def __init__(self, wrap):
        self.wrap = wrap

    def fit(self, text, sizes, limit, what):
        if what not in self.wrap:
            return sizes[0], text.splitlines()
        words = text.split()
        lines = []
        for n in self.wrap[what]:
            lines.append(" ".join(words[:n]))
            words = words[n:]
        assert not words
        return sizes[0], lines

    def boxes(self, blocks, what, **position):
        return [dict(bbox=self.bbox, family="A", palette="mono")
                for lines, _ in blocks for line in lines]


def inputs(sid):
    sb = read(FIX / (sid + ".json"))
    repo = HERE.parent
    path = repo / "content" / sb["app"] / sid / "storyboard3.json"
    rec = read(FIX / "measurements.json")[sid]
    return r.validate(sb, path, repo), rec["assets"], Layout(rec["wrap"])


def failures(report, name):
    return [row["shot"] for row in report["observations"]
            if row["check"] == name and row["status"] == "FAIL"]


class PrelintTests(unittest.TestCase):
    def test_carousels(self):
        for sid, crops, lines in [(CAT, list(range(10)), [0, 1, 9]),
                                  (FIVE, list(range(10)), [9]), (CS, [0], [0, 1])]:
            with self.subTest(sid=sid):
                args = inputs(sid)
                out = prelint.check(*args)
                self.assertEqual(out, prelint.check(*args))
                self.assertEqual(failures(out, "upscale"), crops)
                self.assertEqual(failures(out, "caption_lines"), lines)
                self.assertNotIn("static", out["checks"])
                self.assertEqual(out["checks"]["caption_layers"], "PASS")
                self.assertTrue(all(x["time_s"] == 0 for x in out["observations"]))

    def test_french_timing(self):
        out = prelint.check(*inputs(FR))
        self.assertEqual(failures(out, "upscale"), list(range(5)))
        self.assertEqual(failures(out, "caption_layers"), [0, 2, 3])
        self.assertEqual(failures(out, "static"), [5])
        self.assertEqual(out["observations"][-1]["time_s"], 11.35)
        self.assertEqual(out["observations"][-1]["duration_s"], 2.05)
        self.assertEqual(out["checks"]["caption_lines"], "PASS")

    def test_box_edges_and_style_changes(self):
        spec, assets, engine = inputs(CS)
        out = prelint.check(spec, assets, engine)
        for key in ("margin", "right_ui", "bottom_ui", "palette", "family"):
            self.assertEqual(out["checks"][key], "PASS")
        original = engine.boxes

        def changed(blocks, what, **kw):
            boxes = original(blocks, what, **kw)
            if what == "slides[1]":
                boxes[0].update(bbox=(64, 114, 951, 1537), family="B", palette="red")
            return boxes

        engine.boxes = changed
        out = prelint.check(spec, assets, engine)
        for key in ("margin", "right_ui", "bottom_ui", "palette", "family"):
            self.assertEqual(failures(out, key), [1])

    def test_scale_boundary_and_motion(self):
        spec, assets, engine = inputs(FR)
        shot = spec["shots"][0]
        shot.update(crop=(0, 0, 1, 1), duration=2, push_in=0, captions=[])
        asset = next(a for a in assets if a["name"] == shot["asset"])
        asset.update(width=864, height=1536)
        out = prelint.check(spec, assets, engine)
        self.assertNotIn(0, failures(out, "upscale"))
        self.assertNotIn(0, failures(out, "static"))
        shot["duration"] = 2.4
        self.assertIn(0, failures(prelint.check(spec, assets, engine), "static"))
        shot["captions"] = [dict(text="one two three four", at=0, until=2.4, pop="words")]
        out = prelint.check(spec, assets, engine)
        self.assertNotIn(0, failures(out, "static"))
        self.assertNotIn(0, failures(out, "caption_layers"))
        shot["push_in"] = .01
        self.assertIn(0, failures(prelint.check(spec, assets, engine), "upscale"))

    def test_layer_boundary(self):
        spec, assets, engine = inputs(FR)
        caps = spec["shots"][0]["captions"]
        for at, fail in [(1.199, True), (1.299, True), (1.3, False)]:
            caps[1]["at"] = at
            out = prelint.check(spec, assets, engine)
            self.assertEqual(0 in failures(out, "caption_layers"), fail)

    def test_main_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "content" / "cleanstreak" / CS / "storyboard3.json"
            path.parent.mkdir(parents=True)
            path.write_bytes((FIX / (CS + ".json")).read_bytes())
            argv = ["render3.py", "--repo", tmp, "--work", tmp, "--report", tmp]
            # Windows temp paths cannot be used in real ffmpeg filters.
            with patch.object(r, "SAFE_PATH"), patch.object(r, "render_storyboard") as render:
                for status in ("unchanged", "rendered"):
                    for flags, code in [([], 0), (["--lint", "report"], 0), (["--lint", "enforce"], 1)]:
                        render.return_value = dict(app="cleanstreak", id=CS, kind="carousel",
                                                   status=status, slides=["slide.jpg"], poster="slide.jpg",
                                                   storyboard="board", contact_sheet="sheet")
                        # Missing media record forces a lint error.
                        with patch.object(sys, "argv", argv + flags):
                            self.assertEqual(r.main(), code)
                render.side_effect = r.StoryboardError("invalid input")
                with patch.object(sys, "argv", argv):
                    self.assertEqual(r.main(), 1)

    def test_hook_modes_and_errors(self):
        sb = read(FIX / (CS + ".json"))
        spec, assets, engine = inputs(CS)
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            path = repo / "content" / sb["app"] / CS / "storyboard3.json"
            meta = repo / "media" / sb["app"] / (CS + ".json")
            meta.parent.mkdir(parents=True)
            meta.write_text(json.dumps(dict(assets=assets)), encoding="utf-8")
            result = dict(app=spec["app"], id=CS)
            with patch.object(r, "TextEngine", return_value=engine):
                for mode in ("report", "enforce"):
                    self.assertEqual(r.lint_report(sb, path, repo, repo, result, mode), mode == "report")
                    self.assertEqual(read(repo / ("cleanstreak-" + CS + ".lint.json"))["status"], "FAIL")
                meta.unlink()
                for mode in ("report", "enforce"):
                    self.assertEqual(r.lint_report(sb, path, repo, repo, result, mode), mode == "report")
                    self.assertEqual(result["lint"], "ERROR")
