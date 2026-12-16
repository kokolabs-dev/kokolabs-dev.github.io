#!/usr/bin/env python3
"""Tests for render3 sound design (sound_design.py, sfx_library.json). No network.

Pure-python tests need nothing else. Audio tests make synthetic audio with ffmpeg lavfi and need ffmpeg +
numpy (+ librosa for the beat grid); they are SKIPPED, with the reason printed, when those are missing.
A check counts as passed only with 0 skipped (pip install numpy librosa; ffmpeg on PATH).

Run:  python3 -I -m unittest discover -s .github/render-shorts -p "test_*.py" -v
"""
from __future__ import annotations

import copy
import json
import math
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:  # `python3 -I` does not put the script's folder on sys.path
    sys.path.insert(0, str(HERE))

import render3  # noqa: E402
import sound_design as sd  # noqa: E402

REPO = HERE.parents[1]
LIB = sd.load_library()
HAVE_FFMPEG = shutil.which("ffmpeg") is not None
try:
    import numpy as np  # noqa: F401
    HAVE_NUMPY = True
except Exception:  # noqa: BLE001
    HAVE_NUMPY = False
try:
    import librosa  # noqa: F401
    HAVE_LIBROSA = True
except Exception:  # noqa: BLE001
    HAVE_LIBROSA = False

VIDEO = {
    "schema": 3, "kind": "video", "app": "cleanstreak", "id": "cs-test-sd-001", "lang": "en",
    "assets": {"city": {"type": "video", "source": "pixabay", "title": "t", "author": "a",
                        "url": "https://cdn.pixabay.com/video/2016/05/12/1-1_large.mp4",
                        "page_url": "https://pixabay.com/videos/city-1/",
                        "licence_url": "https://pixabay.com/service/license-summary/",
                        "declared": ["no-identifiable-faces", "no-logos", "not-ai-generated"]}},
    "shots": [
        {"asset": "city", "duration": 2.0, "captions": [{"text": "Weekends are hard", "at": 0.0, "pop": "words"}]},
        {"asset": "city", "start": 3.0, "duration": 2.0, "captions": [{"text": "Second screen", "at": 0.0}]},
        {"asset": "city", "start": 6.0, "duration": 2.0, "captions": [{"text": "Third screen", "at": 0.0}]},
    ],
    "end_card": {"app_name": "CleanStreak", "store_line": "Subscription on the App Store", "duration": 2.0},
    "sound": {"source": "wikimedia-cc0", "title": "bed", "author": "x",
              "url": "https://upload.wikimedia.org/wikipedia/commons/b/b8/x.ogg",
              "page_url": "https://commons.wikimedia.org/wiki/File:x.ogg",
              "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/", "start": 10.0},
    "post_caption": "CleanStreak needs a subscription on the App Store.",
}


def shot(dur, caps=()):
    return {"duration": dur, "captions": [dict(c) for c in caps]}


def cap(text, at, until, pop="none"):
    return {"text": text, "at": at, "until": until, "pop": pop}


def gaps_ok(events) -> bool:
    for a in events:
        for b in events:
            if a is b:
                continue
            same = a.get("group") is not None and a.get("group") == b.get("group")
            if abs(a["t"] - b["t"]) < (sd.TRAIN_GAP if same else sd.MIN_GAP) - 1e-9:
                return False
    return True


def lavfi(spec: str, out: pathlib.Path, sr: int = 44100) -> pathlib.Path:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", spec,
                    "-ar", str(sr), "-ac", "2", str(out)], check=True)
    return out


# --------------------------------------------------------------------------- library

class LibraryTest(unittest.TestCase):
    def test_library_has_15_effects_with_files(self):
        with_file = [e for e in LIB["effects"].values() if e.get("url")]
        self.assertGreaterEqual(len(with_file), 15)

    def test_every_entry_has_page_and_licence(self):
        for e in LIB["effects"].values():
            with self.subTest(id=e["id"]):
                self.assertEqual(e["licence_url"], "https://mixkit.co/license/#sfxFree")
                self.assertTrue(e["page_url"].startswith("https://mixkit.co/"))
                self.assertTrue(e["title"] and e["author"])
                if e.get("url"):
                    self.assertTrue(e["url"].startswith("https://assets.mixkit.co/active_storage/sfx/"))
                self.assertTrue(sd.REL_MIN <= e["default_gain_db"] <= sd.REL_MAX)

    def test_required_kinds_present(self):
        ids = set(LIB["effects"])
        for need in ("hit-subtle", "riser-synth", "whoosh-quick", "whoosh-air", "pop-long", "pop-message",
                     "counter-tick", "milestone-ding", "error-buzz", "lock-click", "notification-ping",
                     "turn-signal-tick", "soft-chime", "camera-shutter", "page-swipe", "quiz-correct"):
            self.assertIn(need, ids)

    def test_signature_sets(self):
        s = LIB["signatures"]
        self.assertEqual(s["mishmish"], {"end": "soft-chime", "payoff": "lock-click"})
        self.assertEqual(s["cleanstreak"], {"end": "milestone-ding", "tick": "counter-tick"})
        self.assertEqual(s["anglemort"], {"end": "quiz-correct", "tick": "turn-signal-tick"})

    def test_entry_without_file_uses_its_fallback_and_says_so(self):
        used, note = sd.resolve(LIB, "lock-click")
        self.assertEqual(used["id"], "ui-click")
        self.assertIn("no file URL", note)
        used, note = sd.resolve(LIB, "milestone-ding")
        self.assertEqual((used["id"], note), ("milestone-ding", None))

    def test_bad_library_entries_are_refused(self):
        raw = json.loads(sd.LIBRARY_PATH.read_text(encoding="utf-8"))
        bad_cases = {
            "gain above cap": ("default_gain_db", 9.0),
            "wrong licence": ("licence_url", "https://example.com/licence"),
            "foreign file host": ("url", "https://example.com/a.mp3"),
            "ai labelled": ("url", "https://assets.mixkit.co/active_storage/sfx/ai-generated-1/1.mp3"),
        }
        for name, (k, v) in bad_cases.items():
            with self.subTest(case=name), tempfile.TemporaryDirectory() as d:
                data = copy.deepcopy(raw)
                data["effects"][0][k] = v
                p = pathlib.Path(d) / "lib.json"
                p.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(sd.SoundDesignError):
                    sd.load_library(p)


# --------------------------------------------------------------------------- storyboard keys

class ValidationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name)
        self.sb_path = self.repo / "content" / "cleanstreak" / "cs-test-sd-001" / "storyboard3.json"
        self.sb_path.parent.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def validate(self, sb):
        return render3.validate(sb, self.sb_path, self.repo)

    def test_without_keys_the_legacy_path_is_used_and_sound_design_is_never_loaded(self):
        with mock.patch.object(render3, "sound_design_module", side_effect=AssertionError("imported")):
            spec = self.validate(copy.deepcopy(VIDEO))
        self.assertIsNone(spec["sound_design"])
        self.assertEqual(spec["sound"]["start"], 10.0)
        self.assertEqual(render3.RENDERER3_VERSION, "3.0")  # a bump would re-render every app's media

    def test_repo_storyboards_without_keys_stay_legacy(self):
        n = 0
        with mock.patch.object(render3, "sound_design_module", side_effect=AssertionError("imported")):
            for p in sorted((REPO / "content").rglob("storyboard3.json")):
                sb = json.loads(p.read_text(encoding="utf-8"))
                if sb.get("kind") != "video" or sd.wanted(sb) or "_hold" in sb:
                    continue
                with self.subTest(storyboard=p.relative_to(REPO).as_posix()):
                    try:
                        spec = render3.validate(sb, p, REPO)
                    except render3.StoryboardError as exc:  # unrelated content problems are not ours
                        self.assertNotRegex(str(exc), "sfx|sound design|payoff|counter")
                        continue
                    self.assertIsNone(spec["sound_design"])
                    n += 1
        self.assertGreater(n, 0)

    def test_keys_switch_sound_design_on(self):
        sb = copy.deepcopy(VIDEO)
        sb.update(auto_sfx=True, snap_cuts_to_beats=True)
        sb["shots"][1]["payoff"] = True
        sb["shots"][2]["counter"] = {"at": 0.5, "steps": 4, "every": 0.2}
        spec = self.validate(sb)
        s = spec["sound_design"]
        self.assertTrue(s["auto"] and s["snap"] and s["loop"])
        self.assertEqual(s["payoff_shot"], 1)
        self.assertEqual(s["counters"], {2: {"at": 0.5, "steps": 4, "every": 0.2}})

    def test_unknown_sfx_id_is_refused(self):
        sb = copy.deepcopy(VIDEO)
        sb["sfx"] = [{"at": 1.0, "id": "airhorn"}]
        with self.assertRaisesRegex(render3.StoryboardError, "not in sfx_library.json"):
            self.validate(sb)

    def test_manual_gain_outside_caps_is_refused(self):
        for g in (2.0, 6.5, 12):
            with self.subTest(gain=g):
                sb = copy.deepcopy(VIDEO)
                sb["sfx"] = [{"at": 1.0, "id": "camera-shutter", "gain_db": g}]
                with self.assertRaisesRegex(render3.StoryboardError, "gain_db"):
                    self.validate(sb)

    def test_manual_stacking_is_refused(self):
        sb = copy.deepcopy(VIDEO)
        sb["sfx"] = [{"at": 1.0, "id": "camera-shutter"}, {"at": 1.3, "id": "pop-long"}]
        with self.assertRaisesRegex(render3.StoryboardError, "no stacking"):
            self.validate(sb)

    def test_manual_sfx_after_the_end_is_refused(self):
        sb = copy.deepcopy(VIDEO)
        sb["sfx"] = [{"at": 30.0, "id": "camera-shutter"}]
        with self.assertRaisesRegex(render3.StoryboardError, "after the end"):
            self.validate(sb)

    def test_shot_keys_need_sound_design(self):
        sb = copy.deepcopy(VIDEO)
        sb["shots"][2]["payoff"] = True
        with self.assertRaisesRegex(render3.StoryboardError, "only works with sound design"):
            self.validate(sb)

    def test_auto_start_needs_sound_design(self):
        sb = copy.deepcopy(VIDEO)
        sb["sound"]["start"] = "auto"
        with self.assertRaisesRegex(render3.StoryboardError, "needs sound design"):
            self.validate(sb)
        sb["auto_sfx"] = True
        self.assertEqual(self.validate(sb)["sound"]["start"], "auto")

    def test_bad_flag_values_are_refused(self):
        for k in ("auto_sfx", "snap_cuts_to_beats", "loop"):
            with self.subTest(key=k):
                sb = copy.deepcopy(VIDEO)
                sb[k] = "yes"
                with self.assertRaisesRegex(render3.StoryboardError, "true or false"):
                    self.validate(sb)

    def test_demo_pair_differs_only_by_sound_keys(self):
        a_path = REPO / "content" / "cleanstreak" / "cs-ar-r3-014" / "storyboard3.json"
        b_path = REPO / "content" / "cleanstreak" / "cs-ar-r3-014-sfx" / "storyboard3.json"
        a = json.loads(a_path.read_text(encoding="utf-8"))
        b = json.loads(b_path.read_text(encoding="utf-8"))
        for d in (a, b):
            for k in ("id", "notes", "_strategy", "_tracking", "_claims", "auto_sfx", "snap_cuts_to_beats"):
                d.pop(k, None)
            for s in d["shots"]:
                s.pop("payoff", None)
        self.assertEqual(a, b)
        spec = render3.validate(json.loads(b_path.read_text(encoding="utf-8")), b_path, REPO)
        self.assertTrue(spec["sound_design"]["auto"] and spec["sound_design"]["snap"])
        self.assertEqual(spec["sound_design"]["payoff_shot"], 4)


# --------------------------------------------------------------------------- auto_sfx placement

class AutoPlacementTest(unittest.TestCase):
    def plan(self, app, shots, end=2.0, payoff=None, counters=None):
        frames = [round(s["duration"] * 30) for s in shots]
        bounds = sd.bounds_of(frames, 30)
        total = bounds[-1] + end
        cands = sd.plan_auto(app, shots, bounds, end, payoff, counters or {}, LIB)
        kept, dropped = sd.thin(cands, total)
        return kept, dropped, bounds

    def test_hook_cut_payoff_end_and_caption_pops(self):
        shots = [shot(3.0, [cap("Weekends are hard", 0.0, 3.0)]),
                 shot(3.0, [cap("one", 0.0, 0.7), cap("two three", 0.8, 3.0)]),
                 shot(3.0)]
        kept, dropped, b = self.plan("cleanstreak", shots)
        by_role = {}
        for e in kept:
            by_role.setdefault(e["role"], []).append(e)
        hook = by_role["hook"][0]
        self.assertLessEqual(hook["t"], sd.HOOK_MAX_PEAK)
        self.assertEqual(hook["id"], "hit-subtle")
        self.assertEqual([(e["t"], e["id"]) for e in by_role["cut"]], [(3.0, "whoosh-quick")])
        self.assertEqual([(e["t"], e["id"]) for e in by_role["payoff"]], [(6.0, "impact-deep")])
        self.assertEqual([(round(e["t"], 2), e["id"]) for e in by_role["end"]], [(9.35, "milestone-ding")])
        # one pop per caption screen; the ones that coincide with the hook / a cut are dropped
        self.assertEqual([round(e["t"], 2) for e in by_role["caption"]], [3.8])
        self.assertEqual({d["t"] for d in dropped if d["role"] == "caption"}, {0.0, 3.0})
        self.assertTrue(gaps_ok(kept))

    def test_word_pops_are_a_train(self):
        shots = [shot(3.0, [cap("Hook", 0.0, 3.0)]), shot(3.0, [cap("one two three", 1.0, 3.0, "words")]), shot(3.0)]
        kept, _, _ = self.plan("cleanstreak", shots)
        pops = [round(e["t"], 2) for e in kept if e["role"] == "caption"]
        self.assertEqual(pops, [4.0, 4.15, 4.3])
        self.assertTrue(all(e["rel_db"] == sd.REL_MIN for e in kept if e.get("group")))
        self.assertTrue(gaps_ok(kept))

    def test_counter_ticks_one_per_step(self):
        shots = [shot(3.0, [cap("Hook", 0.0, 3.0)]), shot(3.0), shot(3.0)]
        kept, _, _ = self.plan("cleanstreak", shots, counters={2: {"at": 0.8, "steps": 5, "every": 0.15}})
        ticks = [e for e in kept if e["role"] == "tick"]
        self.assertEqual([round(e["t"], 2) for e in ticks], [6.8, 6.95, 7.1, 7.25, 7.4])
        self.assertTrue(all(e["id"] == "counter-tick" for e in ticks))

    def test_no_two_effects_closer_than_the_gap(self):
        shots = [shot(1.0, [cap("a", 0.0, 1.0, "words")]), shot(1.0, [cap("b c", 0.2, 1.0)]),
                 shot(1.2, [cap("d", 0.1, 1.2)]), shot(1.0)]
        kept, dropped, _ = self.plan("cleanstreak", shots, payoff=2)
        self.assertTrue(gaps_ok(kept))
        self.assertTrue(dropped)
        self.assertTrue(all("reason" in d for d in dropped))

    def test_app_signatures(self):
        shots = [shot(3.0, [cap("Hook", 0.0, 3.0)]), shot(3.0), shot(3.0)]
        kept, _, _ = self.plan("mishmish", shots)
        roles = {e["role"]: e["id"] for e in kept}
        self.assertEqual(roles["end"], "soft-chime")
        self.assertEqual(roles["payoff"], "lock-click")
        kept, _, _ = self.plan("anglemort", shots, counters={1: {"at": 1.0, "steps": 2, "every": 0.3}})
        roles = {e["role"]: e["id"] for e in kept}
        self.assertEqual((roles["end"], roles["tick"]), ("quiz-correct", "turn-signal-tick"))


# --------------------------------------------------------------------------- gains

class GainTest(unittest.TestCase):
    def test_effect_lands_the_requested_db_above_the_bed(self):
        g = sd.gain_for(bed_db=-20.0, sfx_peak_db=-10.0, rel_db=4.5)
        self.assertAlmostEqual(-10.0 + g, -20.0 + 4.5)

    def test_gain_is_capped_3_to_6_db_above_the_bed(self):
        self.assertAlmostEqual(-10.0 + sd.gain_for(-20.0, -10.0, 12.0), -14.0)
        self.assertAlmostEqual(-10.0 + sd.gain_for(-20.0, -10.0, 0.0), -17.0)


# --------------------------------------------------------------------------- beat snapping

class SnapTest(unittest.TestCase):
    BEATS = [round(0.1 + 0.5 * k, 3) for k in range(30)]
    DOWN = [round(0.1 + 2.0 * k, 3) for k in range(8)]

    def test_cuts_move_to_the_nearest_beat_and_payoff_to_a_downbeat(self):
        bounds = [0.0, 2.4, 4.6, 7.4, 10.0, 12.4]
        new, recs = sd.snap_cuts(bounds, self.BEATS, self.DOWN, 4, [1.0] * 5, [6.0] * 5, 30)
        self.assertEqual([round(t, 3) for t in new], [0.0, 2.6, 4.6, 7.6, 10.1, 12.6])
        self.assertEqual(recs[3]["grid"], "downbeat")
        for r in recs:
            self.assertLessEqual(abs(r["offset_s"]), sd.SNAP_TOL + 1e-9)
        for t in new[1:]:
            self.assertAlmostEqual(t * 30, round(t * 30), places=6)  # frame-exact

    def test_no_beat_in_reach_keeps_the_cut(self):
        new, recs = sd.snap_cuts([0.0, 2.4, 4.8], [3.5], [3.5], None, [1.0, 1.0], [6.0, 6.0], 30)
        self.assertEqual(new, [0.0, 2.4, 4.8])
        self.assertIn("kept", recs[0])

    def test_shot_limits_are_respected(self):
        new, recs = sd.snap_cuts([0.0, 2.4, 4.8], [2.2, 4.8], [], None, [2.4, 1.0], [6.0, 6.0], 30)
        self.assertEqual(new[1], 2.4)
        self.assertIn("limits", recs[0]["kept"])

    def test_min_duration_covers_captions_and_counter(self):
        s = shot(3.0, [cap("one two three four", 0.5, 3.0, "words"), ])
        self.assertAlmostEqual(sd.shot_min_duration(s, None), 0.5 + 4 * sd.POP_STEP)
        s = shot(3.0, [cap("x", 0.0, 2.6)])
        self.assertAlmostEqual(sd.shot_min_duration(s, None), 2.6)
        self.assertAlmostEqual(sd.shot_min_duration(shot(3.0), {"at": 1.0, "steps": 6, "every": 0.2}), 2.1)

    def test_captions_follow_the_new_shot_end(self):
        caps = [cap("a", 0.0, 1.0), cap("b", 1.0, 2.4)]
        sd.adjust_captions(caps, 2.4, 2.6)
        self.assertEqual([c["until"] for c in caps], [1.0, 2.6])
        sd.adjust_captions(caps, 2.6, 2.2)
        self.assertEqual([c["until"] for c in caps], [1.0, 2.2])


# --------------------------------------------------------------------------- refusal rules

EBUR128_OK = """[Parsed_ebur128_0 @ 0x5] t: 0.1       TARGET:-23 LUFS    M:-120.7 S:-120.7     I: -70.0 LUFS       LRA:   0.0 LU  FTPK: -inf -inf dBFS  TPK: -inf -inf dBFS
[Parsed_ebur128_0 @ 0x5] t: 0.2       TARGET:-23 LUFS    M: -40.1 S:-120.7     I: -40.1 LUFS       LRA:   0.0 LU
[Parsed_ebur128_0 @ 0x5] t: 0.399977  TARGET:-23 LUFS    M: -18.2 S:-120.7     I: -18.2 LUFS       LRA:   0.0 LU
[Parsed_ebur128_0 @ 0x5] t: 0.5       TARGET:-23 LUFS    M: -15.0 S:-120.7     I: -16.0 LUFS       LRA:   0.0 LU
[Parsed_ebur128_0 @ 0x5] Summary:

  Integrated loudness:
    I:         -14.3 LUFS
    Threshold: -24.5 LUFS

  Loudness range:
    LRA:         3.1 LU
    Threshold: -34.6 LUFS
    LRA low:   -16.2 LUFS
    LRA high:  -13.1 LUFS

  True peak:
    Peak:       -1.6 dBFS
"""


class RefusalTest(unittest.TestCase):
    def test_parse_and_pass(self):
        m = sd.parse_ebur128(EBUR128_OK)
        self.assertEqual(m, {"integrated_lufs": -14.3, "true_peak_dbtp": -1.6, "first_0_4s_lufs": -18.2})
        self.assertEqual(sd.refusals(m), [])

    def test_each_rule_refuses(self):
        base = {"integrated_lufs": -14.0, "true_peak_dbtp": -1.5, "first_0_4s_lufs": -20.0}
        for k, v, word in (("first_0_4s_lufs", -31.0, "first"), ("first_0_4s_lufs", -math.inf, "first"),
                           ("true_peak_dbtp", -0.8, "true peak"), ("integrated_lufs", -16.5, "integrated"),
                           ("integrated_lufs", -11.5, "integrated")):
            with self.subTest(rule=k, value=v):
                bad = sd.refusals({**base, k: v})
                self.assertEqual(len(bad), 1)
                self.assertIn(word, bad[0])
        self.assertEqual(sd.refusals({**base, "true_peak_dbtp": -1.0}), [])


# --------------------------------------------------------------------------- audio (ffmpeg lavfi + numpy)

@unittest.skipUnless(HAVE_FFMPEG and HAVE_NUMPY, "needs ffmpeg on PATH and numpy")
class AudioTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_ducking_present(self):
        import numpy as np
        fx = sd.decode(lavfi("sine=frequency=1000:duration=0.2", self.d / "fx.wav"), sd.SR, 2)
        key = np.zeros((3 * sd.SR, 2))
        key[sd.SR:sd.SR + len(fx)] = fx * 0.5
        g = sd.duck_curve(key)
        db = lambda t: 20 * math.log10(g[int(t * sd.SR)])  # noqa: E731
        self.assertGreater(db(0.5), -0.1)                  # untouched before the effect
        self.assertAlmostEqual(db(1.15), sd.DUCK_DB, delta=0.5)  # ~-6 dB under it (30 ms attack)
        self.assertLess(db(1.25), db(1.6))                 # releasing after it (250 ms)
        self.assertGreater(db(2.9), -0.3)                  # back up

    def test_mix_meets_every_check(self):
        bed = lavfi("anoisesrc=color=pink:amplitude=0.25:duration=14", self.d / "bed.wav")
        fx = lavfi("sine=frequency=880:duration=0.3", self.d / "fx.wav")
        events = [{"t": 0.05, "role": "hook", "id": "hit-subtle", "rel_db": 5.0},
                  {"t": 3.0, "role": "cut", "id": "whoosh-quick", "rel_db": 3.5},
                  {"t": 6.0, "role": "manual", "id": "lock-click", "rel_db": 4.0}]
        paths = {"hit-subtle": fx, "whoosh-quick": fx, "ui-click": fx}
        wav, rec = sd.mix(bed, 2.0, 8.0, events, paths, LIB, True, self.d)
        m = sd.measure(wav)
        self.assertEqual(sd.refusals(m), [], m)
        self.assertEqual([e["t_s"] for e in rec["events"]], [0.05, 3.0, 6.0])
        self.assertEqual(rec["events"][2]["file_id"], "ui-click")     # fallback recorded
        self.assertIn("note", rec["events"][2])
        self.assertAlmostEqual(rec["ducking"]["min_bed_gain_db"], sd.DUCK_DB, delta=0.6)
        self.assertEqual(rec["loop"]["into"], "music before sound.start")

    def test_loop_tail_leads_into_the_start(self):
        import numpy as np
        x = np.ones((1000, 2))
        pre = np.zeros((100, 2))
        y = sd.loop_bed(x, pre, 100)
        self.assertAlmostEqual(float(y[-1, 0]), 0.0, places=6)   # ends on the music before the start
        self.assertTrue(np.allclose(y[:-100], 1.0))

    def test_silent_opening_is_refused(self):
        bed = self.d / "bed.wav"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo:d=1.5",
                        "-f", "lavfi", "-i", "anoisesrc=color=pink:amplitude=0.25:duration=10",
                        "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1[a]", "-map", "[a]",
                        "-ar", "44100", "-ac", "2", str(bed)], check=True)
        wav, _ = sd.mix(bed, 0.0, 8.0, [], {}, LIB, False, self.d)
        bad = sd.refusals(sd.measure(wav))
        self.assertTrue(any("first" in r for r in bad), bad)


@unittest.skipUnless(HAVE_FFMPEG and HAVE_NUMPY and HAVE_LIBROSA, "needs ffmpeg, numpy and librosa")
class BeatGridTest(unittest.TestCase):
    def test_click_track_at_120_bpm(self):
        with tempfile.TemporaryDirectory() as d:
            src = lavfi("aevalsrc=exprs='0.9*sin(2*PI*1500*t)*lt(mod(t,0.5),0.03)':s=44100:d=30",
                        pathlib.Path(d) / "clicks.wav")
            a = sd.analyze_bed(src, 2.0, 10.0)
        self.assertTrue(any(abs(a["tempo_bpm"] - x) < 3 for x in (60, 120, 240)), a["tempo_bpm"])
        gaps = [b2 - b1 for b1, b2 in zip(a["beats_s"], a["beats_s"][1:])]
        self.assertTrue(gaps)
        med = sorted(gaps)[len(gaps) // 2]
        self.assertTrue(any(abs(med - x) < 0.05 for x in (0.25, 0.5, 1.0)), med)
        self.assertEqual((a["start_s"], a["start_mode"]), (2.0, "storyboard"))
        self.assertEqual(len(a["energy_db_per_s"]), 10)
        self.assertTrue(set(a["downbeats_s"]) <= set(a["beats_s"]))


if __name__ == "__main__":
    unittest.main()
