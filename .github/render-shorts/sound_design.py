#!/usr/bin/env python3
"""Sound design for render3.py (opt-in, 15 Dec 2026).

Sound design
============
A storyboard3.json video that has none of the keys below renders exactly as before: one music bed, trimmed,
two-pass loudnorm to -14 LUFS, no effects. This module is not even imported for it.

Top-level keys (any one of them switches sound design on for that storyboard):
  "sfx": [{"at": 1.2, "id": "camera-shutter", "gain_db": 4}]   effects placed by hand. "at" = the moment the
        effect's LOUDEST point lands (video time, s). "id" must be in sfx_library.json. "gain_db" (optional,
        3..6, default = the library's default_gain_db) = how many dB the effect's loudest 50 ms sits ABOVE
        the music bed at that moment. Two hand-placed effects closer than 0.6 s are refused (no stacking).
  "auto_sfx": true          the renderer adds, by itself: a hit that peaks at 0.05 s (hook); a soft whoosh
        on every cut; a light pop on each caption screen (one per caption; one per word only for
        "pop": "words"); a tick per step of a declared counter; an impact on the payoff shot; the app's
        signature sound on the end card. Priority when two would be closer than 0.6 s: hand-placed > hook
        > payoff > end card > cut > tick > caption pop; the lower one is dropped (recorded). Word pops and
        counter ticks of one caption/counter are a "train" (0.1 s apart among themselves).
  "snap_cuts_to_beats": true  each cut (also the cut into the end card) moves to the nearest beat of the bed
        within +/-0.25 s (frame-exact), the payoff cut to the nearest downbeat when one is that close.
        A move that would break a shot's limits (1-6 s, its captions, the stock clip length) is skipped.
  "loop": false             (default true in sound-design mode) the last 0.5 s of the bed crossfades into
        the 0.5 s of music just before the bed's start point (or into the opening if the bed starts at 0),
        so a replay continues seamlessly. The 1.2 s fade-out of the legacy bed is not used.
Shot keys (only with sound design): "payoff": true (at most one shot; default payoff = the last shot),
  "counter": {"at": 0.4, "steps": 6, "every": 0.15} (a number counting up in the footage: one tick per step).
sound.start may be "auto" (only with sound design): the first downbeat from which the bed's 1-second energy
  stays at or above its 60th percentile, so the video never opens on a slow intro.

Per-app signature sets (sfx_library.json "signatures"): MishMish end card = soft chime, payoff = phone-lock
click; CleanStreak end card = milestone ding, counter tick; Angle Mort end card = quiz correct, ticks =
turn-signal tick (error-buzz for a wrong answer, placed by hand). A library entry without a file URL yet
uses its "fallback" and the render record says so.

Mix: effects are placed at the planned times with their gain set from the measured bed level; the bed is
ducked by 6 dB under any effect (volume automation, 30 ms attack, 250 ms release; render3 has no voice track
yet, a future voice track feeds the same key); then the mix gets two-pass loudnorm to -14 LUFS / -2 dBTP.

Refusals (on the final MP4, in addition to the existing -14 +/- 2 LU check): loudness of the first 0.4 s
below -30 LUFS (ebur128 momentary value at t = 0.4 s, i.e. exactly the 0.0-0.4 s window); true peak above
-1.0 dBTP; an sfx id not in the library; a bed start on a quiet intro (first second > 10 dB under the track
median). numpy + librosa are required for any storyboard that uses sound design (the workflow installs them);
without them that storyboard fails with a clear error, never a silent fallback.

report3.json / the render record get "sound_design": bed tempo (BPM), beat grid and downbeats (video time),
energy per second, the strongest energy rise ("drop") in source and video time, every snap with its offset,
every effect placed or dropped, the checks.

Status when written (15 Dec 2026): written, not yet run (the authoring session had no shell).
"""
from __future__ import annotations

import json
import math
import pathlib
import re
import subprocess
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
LIBRARY_PATH = HERE / "sfx_library.json"

SR = 44100
MIN_GAP = 0.6                       # at most ~1 effect per 0.6 s (trains excepted)
TRAIN_GAP = 0.1                     # word pops / counter ticks of one train
REL_MIN, REL_MAX = 3.0, 6.0         # effect peak above the bed, dB
DUCK_DB, DUCK_ATTACK, DUCK_RELEASE = -6.0, 0.030, 0.250
DUCK_KEY_DBFS = -50.0               # effect level that counts as "playing" for the ducker
SNAP_TOL = 0.25
HOOK_PEAK = 0.05                    # the hook hit lands here (must be <= 0.3 s)
HOOK_MAX_PEAK = 0.3
END_SIG_DELAY = 0.35                # end-card text fades in over 0.35 s
LOOP_XFADE = 0.5
FIRST_WINDOW, FIRST_MIN_LUFS = 0.4, -30.0
MAX_TP = -1.0
MIX_I, MIX_TP, MIX_LRA = -14.0, -2.0, 11.0
LUFS_TOL = 2.0
QUIET_INTRO_DB = 10.0
POP_STEP = 0.15                     # = render3.POP_STEP
MAX_MANUAL = 24
MAX_ANALYSIS_S = 600.0

TOP_KEYS = ("sfx", "auto_sfx", "snap_cuts_to_beats", "loop")
SHOT_KEYS = ("payoff", "counter")
PRIORITY = {"manual": 0, "hook": 1, "payoff": 2, "end": 3, "cut": 4, "tick": 5, "caption": 6}
SFX_SOURCES = {
    "mixkit": {"file_hosts": {"assets.mixkit.co"}, "page_hosts": {"mixkit.co"},
               "licence": "https://mixkit.co/license/#sfxFree", "name": "Mixkit Sound Effects Free License"},
    "pixabay": {"file_hosts": {"cdn.pixabay.com"}, "page_hosts": {"pixabay.com"},
                "licence": "https://pixabay.com/service/license-summary/", "name": "Pixabay Content License"},
}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
AI_SLUG = re.compile(r"(^|[-/_])ai[-_](generated|created|art|image|video|generative|music|sound)", re.IGNORECASE)


class SoundDesignError(ValueError):
    """The storyboard's sound-design keys are invalid (render3 turns this into a StoryboardError)."""


# --------------------------------------------------------------------------- library

def _host(url: str) -> str:
    return (urllib.parse.urlparse(url).hostname or "").lower()


def load_library(path: pathlib.Path | None = None) -> dict:
    """Load and check sfx_library.json. Every entry: id, source, title, author, page_url, licence_url (the
    source's licence), default_gain_db (3..6), window [pre, post], tags; url (https on the source's file host)
    or null with a fallback that has a url; optional sha256 pin."""
    path = path or LIBRARY_PATH
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SoundDesignError(f"sfx library {path} cannot be read: {exc}")
    effects = {}
    for e in data.get("effects", []):
        eid = e.get("id")
        where = f"sfx_library.json {eid!r}"
        if not (isinstance(eid, str) and ID_RE.match(eid)) or eid in effects:
            raise SoundDesignError(f"{where}: id must be a unique lowercase slug")
        src = SFX_SOURCES.get(e.get("source"))
        if src is None:
            raise SoundDesignError(f"{where}: source must be one of {sorted(SFX_SOURCES)}")
        for k in ("title", "author", "page_url", "licence_url"):
            if not (isinstance(e.get(k), str) and e[k]):
                raise SoundDesignError(f"{where}: {k} is required")
        if _host(e["page_url"]) not in src["page_hosts"] or not e["page_url"].startswith("https://"):
            raise SoundDesignError(f"{where}: page_url must be https on {sorted(src['page_hosts'])}")
        if e["licence_url"] != src["licence"]:
            raise SoundDesignError(f"{where}: licence_url must be {src['licence']}")
        url = e.get("url")
        if url is not None:
            if not (isinstance(url, str) and url.startswith("https://") and _host(url) in src["file_hosts"]):
                raise SoundDesignError(f"{where}: url must be https on {sorted(src['file_hosts'])} or null")
            if AI_SLUG.search(urllib.parse.urlparse(url).path):
                raise SoundDesignError(f"{where}: the file is labelled AI-generated")
        if AI_SLUG.search(urllib.parse.urlparse(e["page_url"]).path):
            raise SoundDesignError(f"{where}: the page is labelled AI-generated")
        g = e.get("default_gain_db")
        if isinstance(g, bool) or not isinstance(g, (int, float)) or not REL_MIN <= g <= REL_MAX:
            raise SoundDesignError(f"{where}: default_gain_db must be {REL_MIN}..{REL_MAX} dB above the bed")
        w = e.get("window")
        if not (isinstance(w, list) and len(w) == 2 and all(isinstance(v, (int, float)) for v in w)
                and 0 <= w[0] <= 3 and 0 < w[1] <= 3):
            raise SoundDesignError(f"{where}: window must be [pre 0..3, post 0..3] seconds")
        if not isinstance(e.get("tags"), list):
            raise SoundDesignError(f"{where}: tags must be a list")
        sha = e.get("sha256")
        if sha is not None and not (isinstance(sha, str) and HEX64.match(sha)):
            raise SoundDesignError(f"{where}: sha256 must be 64 lowercase hex characters or null")
        effects[eid] = dict(e)
    for eid, e in effects.items():
        if e.get("url") is None:
            fb = effects.get(e.get("fallback"))
            if fb is None or fb.get("url") is None:
                raise SoundDesignError(f"sfx_library.json {eid!r}: no url yet, so it needs a fallback id that has one")
    roles = data.get("roles", {})
    for role in ("hook", "cut", "caption", "tick", "payoff", "end"):
        ids = roles.get(role)
        if not (isinstance(ids, list) and ids and all(i in effects for i in ids)):
            raise SoundDesignError(f"sfx_library.json roles.{role} must list library ids")
    sigs = data.get("signatures", {})
    for app, sig in sigs.items():
        for role, eid in sig.items():
            if role not in PRIORITY or eid not in effects:
                raise SoundDesignError(f"sfx_library.json signatures.{app}.{role}: unknown role or id {eid!r}")
    return {"effects": effects, "roles": roles, "signatures": sigs, "path": str(path)}


def resolve(lib: dict, eid: str) -> tuple[dict, str | None]:
    """The entry actually used for eid, and a note when its fallback stands in."""
    e = lib["effects"][eid]
    if e.get("url"):
        return e, None
    fb = lib["effects"][e["fallback"]]
    return fb, f"{eid} has no file URL yet; used {fb['id']} ({fb['title']})"


def role_id(lib: dict, app: str, role: str, k: int = 0) -> str:
    sig = lib["signatures"].get(app, {})
    if role in sig:
        return sig[role]
    ids = lib["roles"][role]
    return ids[k % len(ids)]


# --------------------------------------------------------------------------- storyboard keys

def wanted(sb: dict) -> bool:
    return isinstance(sb, dict) and any(k in sb for k in TOP_KEYS)


def _num(v, name, lo, hi) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise SoundDesignError(f"{name} must be a number")
    if not lo <= v <= hi:
        raise SoundDesignError(f"{name} must be between {lo} and {hi} (got {v})")
    return float(v)


def parse(sb: dict, shots: list[dict], lib_loader=load_library) -> dict | None:
    """Validate the sound-design keys of a video storyboard. shots = render3's validated shots (durations,
    captions). Returns None when the storyboard has none of the top-level keys (legacy path, unchanged).
    The library is only loaded when a key is present."""
    shots_in = sb.get("shots") or []
    if not wanted(sb):
        for i, s in enumerate(shots_in):
            for k in SHOT_KEYS:
                if isinstance(s, dict) and k in s:
                    raise SoundDesignError(f"shots[{i}].{k} only works with sound design "
                                           f'("auto_sfx", "snap_cuts_to_beats" or "sfx")')
        return None
    lib = lib_loader()
    flags = {}
    for k, default in (("auto_sfx", False), ("snap_cuts_to_beats", False), ("loop", True)):
        v = sb.get(k, default)
        if not isinstance(v, bool):
            raise SoundDesignError(f"{k} must be true or false")
        flags[k] = v
    manual = []
    sfx = sb.get("sfx", [])
    if not isinstance(sfx, list) or len(sfx) > MAX_MANUAL:
        raise SoundDesignError(f"sfx must be a list of at most {MAX_MANUAL} effects")
    for k, item in enumerate(sfx):
        where = f"sfx[{k}]"
        if not isinstance(item, dict):
            raise SoundDesignError(f"{where} must be an object")
        unknown = [x for x in item if x not in ("at", "id", "gain_db") and not x.startswith("_")]
        if unknown:
            raise SoundDesignError(f"{where}: unknown key(s) {unknown}")
        eid = item.get("id")
        if eid not in lib["effects"]:
            raise SoundDesignError(f"{where}.id {eid!r} is not in sfx_library.json")
        at = _num(item.get("at"), f"{where}.at", 0, 60)
        rel = item.get("gain_db", lib["effects"][eid]["default_gain_db"])
        rel = _num(rel, f"{where}.gain_db (dB above the bed)", REL_MIN, REL_MAX)
        manual.append({"t": at, "id": eid, "rel_db": rel, "role": "manual"})
    manual.sort(key=lambda e: e["t"])
    for a, b in zip(manual, manual[1:]):
        if b["t"] - a["t"] < MIN_GAP - 1e-9:
            raise SoundDesignError(f"sfx: {a['id']} at {a['t']} s and {b['id']} at {b['t']} s are closer than "
                                   f"{MIN_GAP} s (no stacking)")
    payoff, counters = None, {}
    for i, s in enumerate(shots_in):
        if not isinstance(s, dict):
            continue
        if "payoff" in s:
            if s["payoff"] is not True:
                raise SoundDesignError(f"shots[{i}].payoff must be true or left out")
            if payoff is not None:
                raise SoundDesignError("only one shot can be the payoff")
            payoff = i
        if "counter" in s:
            c = s["counter"]
            if not isinstance(c, dict) or set(c) - {"at", "steps", "every"}:
                raise SoundDesignError(f'shots[{i}].counter must be {{"at", "steps", "every"}}')
            dur = shots[i]["duration"]
            at = _num(c.get("at", 0.0), f"shots[{i}].counter.at", 0, dur)
            steps = c.get("steps")
            if isinstance(steps, bool) or not isinstance(steps, int) or not 1 <= steps <= 40:
                raise SoundDesignError(f"shots[{i}].counter.steps must be a whole number 1..40")
            every = _num(c.get("every", 0.15), f"shots[{i}].counter.every", TRAIN_GAP, 1.0)
            if at + (steps - 1) * every > dur + 1e-9:
                raise SoundDesignError(f"shots[{i}].counter: {steps} ticks every {every}s from {at}s run past the "
                                       f"shot ({dur}s)")
            counters[i] = {"at": at, "steps": steps, "every": every}
    return {"auto": flags["auto_sfx"], "snap": flags["snap_cuts_to_beats"], "loop": flags["loop"],
            "manual": manual, "payoff_shot": payoff, "counters": counters, "library": lib}


# --------------------------------------------------------------------------- planning (pure python)

def bounds_of(frames: list[int], fps: int) -> list[float]:
    """[0, end of shot 1, ..., end of last shot = start of the end card] in seconds."""
    out, acc = [0.0], 0
    for n in frames:
        acc += n
        out.append(acc / fps)
    return out


def plan_auto(app: str, shots: list[dict], bounds: list[float], end_duration: float, payoff_shot: int | None,
              counters: dict, lib: dict) -> list[dict]:
    """Candidate effects of "auto_sfx" (before thinning). bounds = bounds_of(shot frames)."""
    cands = []
    n = len(shots)
    cands.append({"t": HOOK_PEAK, "role": "hook", "id": role_id(lib, app, "hook")})
    for i in range(1, n):
        cands.append({"t": bounds[i], "role": "cut", "id": role_id(lib, app, "cut", i - 1)})
    k = payoff_shot if payoff_shot is not None else n - 1
    if k > 0:
        cands.append({"t": bounds[k], "role": "payoff", "id": role_id(lib, app, "payoff")})
    end_start = bounds[n]
    if end_duration > END_SIG_DELAY + 0.3:
        cands.append({"t": end_start + END_SIG_DELAY, "role": "end", "id": role_id(lib, app, "end")})
    for i, c in sorted(counters.items()):
        for j in range(c["steps"]):
            cands.append({"t": bounds[i] + c["at"] + j * c["every"], "role": "tick",
                          "id": role_id(lib, app, "tick"), "group": f"counter-{i}"})
    pk = 0
    for i, s in enumerate(shots):
        for ci, cap in enumerate(s.get("captions", [])):
            eid = role_id(lib, app, "caption", pk)
            pk += 1
            if cap.get("pop") == "words":
                for w in range(len(cap["text"].split())):
                    cands.append({"t": bounds[i] + cap["at"] + w * POP_STEP, "role": "caption", "id": eid,
                                  "group": f"caption-{i}-{ci}"})
            else:
                cands.append({"t": bounds[i] + cap["at"], "role": "caption", "id": eid})
    for c in cands:
        c["rel_db"] = lib["effects"][c["id"]]["default_gain_db"]
        if c["role"] in ("tick", "caption") and c.get("group"):
            c["rel_db"] = REL_MIN  # trains sit at the bottom of the band
    return cands


def thin(events: list[dict], total: float) -> tuple[list[dict], list[dict]]:
    """Keep at most one effect per MIN_GAP (trains: TRAIN_GAP inside their own group), by priority.
    Returns (kept sorted by time, dropped with a reason)."""
    kept, dropped = [], []
    for e in sorted(events, key=lambda e: (PRIORITY[e["role"]], e["t"])):
        if not 0 <= e["t"] < total:
            dropped.append({**e, "reason": "outside the video"})
            continue
        clash = None
        for a in kept:
            same = e.get("group") is not None and e.get("group") == a.get("group")
            if abs(a["t"] - e["t"]) < (TRAIN_GAP if same else MIN_GAP) - 1e-9:
                clash = a
                break
        if clash is None:
            kept.append(e)
        else:
            dropped.append({**e, "reason": f"within {MIN_GAP}s of {clash['role']} {clash['id']} at "
                                           f"{clash['t']:.2f}s"})
    kept.sort(key=lambda e: e["t"])
    return kept, dropped


def gain_for(bed_db: float, sfx_peak_db: float, rel_db: float) -> float:
    """Gain (dB) that puts the effect's loudest 50 ms exactly rel_db above the bed; rel_db capped 3..6."""
    rel = min(REL_MAX, max(REL_MIN, rel_db))
    return bed_db + rel - sfx_peak_db


def shot_min_duration(shot: dict, counter: dict | None) -> float:
    """Shortest a shot may become when a cut snaps: 1 s, its captions (an explicit early 'until', 0.3 s
    after the last 'at', all word pops) and its counter ticks."""
    m = 1.0
    old = shot["duration"]
    for c in shot.get("captions", []):
        m = max(m, c["at"] + 0.3)
        if c["until"] < old - 1e-6:
            m = max(m, c["until"])
        if c.get("pop") == "words":
            m = max(m, c["at"] + len(c["text"].split()) * POP_STEP)
    if counter:
        m = max(m, counter["at"] + (counter["steps"] - 1) * counter["every"] + 0.1)
    return m


def snap_cuts(bounds: list[float], beats: list[float], downbeats: list[float], payoff_cut: int | None,
              min_durs: list[float], max_durs: list[float], fps: int, tol: float = SNAP_TOL):
    """Move each cut bounds[1..n] (n = start of the end card) to the nearest beat within tol, frame-exact;
    the payoff cut to the nearest downbeat if one is within tol. Shot i spans [bounds[i], bounds[i+1]] and
    must stay within [min_durs[i], max_durs[i]]. Returns (new_bounds, records)."""
    n = len(bounds) - 1
    new = [bounds[0]]
    recs = []
    for j in range(1, n + 1):
        old = bounds[j]
        grid, name = beats, "beat"
        if j == payoff_cut and any(abs(d - old) <= tol + 1e-9 for d in downbeats):
            grid, name = downbeats, "downbeat"
        rec = {"cut": j, "into": "end card" if j == n else f"shot {j + 1}", "from_s": round(old, 3),
               "to_s": round(old, 3), "offset_s": 0.0, "grid": None}
        chosen = old
        cand = min(grid, key=lambda b: abs(b - old)) if grid else None
        if cand is None or abs(cand - old) > tol + 1e-9:
            rec["kept"] = f"no {name} within {tol}s"
        else:
            t = round(cand * fps) / fps
            prev_dur = t - new[-1]
            ok = min_durs[j - 1] - 1e-9 <= prev_dur <= max_durs[j - 1] + 1e-9
            if ok and j < n:
                nd = bounds[j + 1] - t
                ok = min_durs[j] - 1e-9 <= nd <= max_durs[j] + 1e-9
            if ok:
                chosen = t
                rec.update(to_s=round(t, 3), offset_s=round(t - old, 3), grid=name)
            else:
                rec["kept"] = "the move would break a shot's length limits"
        # a kept cut must still respect the previous shot (the previous move pre-checked this)
        new.append(chosen)
        recs.append(rec)
    return new, recs


def adjust_captions(caps: list[dict], old: float, new: float) -> None:
    """After a snap: captions that ran to the end of the shot keep running to its (new) end."""
    for c in caps:
        if abs(c["until"] - old) < 1e-6 or c["until"] > new:
            c["until"] = new


# --------------------------------------------------------------------------- loudness checks (pure)

def parse_ebur128(stderr: str) -> dict:
    """From `ffmpeg -af ebur128=peak=true:framelog=info` output (one line per 100 ms, then the summary): integrated LUFS (summary), true peak
    dBTP (summary) and the momentary loudness at t = 0.4 s (= the 0.0-0.4 s window)."""
    first = None
    for m in re.finditer(r"t:\s*([0-9.]+)\s+TARGET:.*?M:\s*(-?inf|-?[0-9.]+)", stderr):
        t = float(m.group(1))
        if t >= FIRST_WINDOW - 0.05:
            first = -math.inf if m.group(2).endswith("inf") else float(m.group(2))
            break
    ints = re.findall(r"I:\s+(-?inf|-?[0-9.]+)\s+LUFS", stderr)
    tp = re.search(r"True peak:\s*Peak:\s*(-?inf|-?[0-9.]+)\s*dBFS", stderr)
    f = lambda s: -math.inf if s.endswith("inf") else float(s)  # noqa: E731
    return {"integrated_lufs": f(ints[-1]) if ints else None,
            "true_peak_dbtp": f(tp.group(1)) if tp else None,
            "first_0_4s_lufs": first}


def refusals(m: dict) -> list[str]:
    """Reasons to refuse a render (empty = pass)."""
    out = []
    i, tp, first = m.get("integrated_lufs"), m.get("true_peak_dbtp"), m.get("first_0_4s_lufs")
    if first is None or first < FIRST_MIN_LUFS:
        out.append(f"the first {FIRST_WINDOW}s measure {first} LUFS, quieter than {FIRST_MIN_LUFS} LUFS "
                   "(no hook sound)")
    if tp is None or tp > MAX_TP:
        out.append(f"true peak {tp} dBTP is above {MAX_TP} dBTP")
    if i is None or abs(i - MIX_I) > LUFS_TOL:
        out.append(f"integrated {i} LUFS is outside {MIX_I} +/- {LUFS_TOL} LU")
    return out


# --------------------------------------------------------------------------- audio (numpy + librosa + ffmpeg)

def require_libs():
    try:
        import numpy  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"sound design needs numpy on the runner ({exc}); render-shorts.yml installs it. "
                           "Refused, no fallback.")
    try:
        import librosa  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"sound design needs librosa for the beat grid ({exc}); render-shorts.yml installs it. "
                           "Refused, no fallback.")


def _run(cmd: list[str], binary: bool = False) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, capture_output=True, text=not binary)
    if p.returncode != 0:
        err = p.stderr if not binary else p.stderr.decode("utf-8", "replace")
        raise RuntimeError(f"{cmd[0]} failed ({p.returncode}): {err[-2000:]}")
    return p


def decode(path, sr: int, channels: int, start: float = 0.0, dur: float | None = None):
    import numpy as np
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin"]
    if start > 0:
        cmd += ["-ss", f"{start:.4f}"]
    cmd += ["-i", str(path)]
    if dur is not None:
        cmd += ["-t", f"{dur:.4f}"]
    cmd += ["-vn", "-ac", str(channels), "-ar", str(sr), "-f", "f32le", "-"]
    x = np.frombuffer(_run(cmd, binary=True).stdout, dtype="<f4").astype(np.float64)
    return x.reshape(-1, channels) if channels > 1 else x


def write_wav(x, path: pathlib.Path, sr: int = SR) -> None:
    import numpy as np
    raw = path.with_suffix(".f32")
    np.ascontiguousarray(x, dtype="<f4").tofile(raw)
    ch = 1 if x.ndim == 1 else x.shape[1]
    _run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", str(ch),
          "-i", str(raw), "-c:a", "pcm_f32le", str(path)])
    raw.unlink(missing_ok=True)


def rms_db(x) -> float:
    import numpy as np
    if x.size == 0:
        return -120.0
    v = float(np.sqrt(np.mean(np.square(x))))
    return 20 * math.log10(v) if v > 1e-9 else -120.0


def peak_window_db(x, sr: int = SR, win: float = 0.05) -> tuple[float, int]:
    """Loudest win-second RMS (dBFS) of x (mono or stereo) and the sample index of its centre."""
    import numpy as np
    m = x if x.ndim == 1 else x.mean(axis=1)
    n = max(1, int(win * sr))
    if len(m) <= n:
        return rms_db(m), len(m) // 2
    c = np.concatenate([[0.0], np.cumsum(np.square(m))])
    ms = (c[n:] - c[:-n]) / n
    k = int(np.argmax(ms))
    v = math.sqrt(max(float(ms[k]), 0.0))
    return (20 * math.log10(v) if v > 1e-9 else -120.0), k + n // 2


def sfx_segment(path, window) -> tuple[object, float]:
    """Decode an effect (stereo 44.1 kHz), keep [peak - pre, peak + post], short fades. Returns
    (segment, seconds from segment start to its loudest point)."""
    import numpy as np
    x = decode(path, SR, 2, 0.0, 20.0)
    if len(x) == 0:
        raise RuntimeError(f"{path}: decoded to silence")
    _, p = peak_window_db(x, SR, 0.01)
    a = max(0, p - int(window[0] * SR))
    b = min(len(x), p + int(window[1] * SR))
    seg = x[a:b].copy()
    fi = min(len(seg), int(0.003 * SR))
    if a > 0 and fi:
        seg[:fi] *= np.linspace(0, 1, fi)[:, None]
    fo = min(len(seg), int(0.03 * SR))
    if fo:
        seg[-fo:] *= np.linspace(1, 0, fo)[:, None]
    return seg, (p - a) / SR


def duck_curve(key, sr: int = SR, depth_db: float = DUCK_DB, attack: float = DUCK_ATTACK,
               release: float = DUCK_RELEASE, key_dbfs: float = DUCK_KEY_DBFS):
    """Per-sample bed gain (linear): depth_db while the key (effects, later voice) plays, with a one-pole
    attack/release computed at a 1 ms control rate."""
    import numpy as np
    m = key if key.ndim == 1 else np.abs(key).max(axis=1)
    hop = max(1, sr // 1000)
    nblk = int(math.ceil(len(m) / hop))
    pad = np.zeros(nblk * hop)
    pad[:len(m)] = np.abs(m)
    active = pad.reshape(nblk, hop).max(axis=1) > 10 ** (key_dbfs / 20)
    low = 10 ** (depth_db / 20)
    a_att = 1 - math.exp(-1.0 / (attack * 1000))
    a_rel = 1 - math.exp(-1.0 / (release * 1000))
    g = np.empty(nblk)
    cur = 1.0
    for i in range(nblk):
        tgt = low if active[i] else 1.0
        cur += (tgt - cur) * (a_att if tgt < cur else a_rel)
        g[i] = cur
    out = np.interp(np.arange(len(m)) / hop, np.arange(nblk), g)
    return out


def loop_bed(x, pre, n_xfade: int):
    """Equal-power crossfade of the last n_xfade samples of x into `pre` (the audio that, on replay, leads
    into x[0]); pre has n_xfade samples."""
    import numpy as np
    if n_xfade <= 0 or len(x) < 2 * n_xfade:
        return x
    w = np.linspace(0, 1, n_xfade)
    a, b = np.cos(w * math.pi / 2), np.sin(w * math.pi / 2)
    y = x.copy()
    shape = (-1, 1) if x.ndim == 2 else (-1,)
    y[-n_xfade:] = x[-n_xfade:] * a.reshape(shape) + pre * b.reshape(shape)
    return y


def analyze_bed(src, start, total: float) -> dict:
    """Beat grid, downbeats, energy per second and the strongest energy rise of the bed; resolves
    start = "auto"; refuses a start on a quiet intro."""
    require_libs()
    import numpy as np
    import librosa
    sr = 22050
    y = decode(src, sr, 1, 0.0, MAX_ANALYSIS_S)
    dur = len(y) / sr
    if dur < total:
        raise RuntimeError(f"the bed is {dur:.1f}s, shorter than the video ({total:.1f}s)")
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, units="time")
    tempo = float(np.atleast_1d(tempo)[0])
    beats = [float(b) for b in np.atleast_1d(beats)]
    onset = librosa.onset.onset_strength(y=y, sr=sr)
    ot = librosa.times_like(onset, sr=sr)
    phase = 0
    if len(beats) >= 8:
        scores = [float(np.sum(np.interp(beats[p::4], ot, onset))) / max(1, len(beats[p::4])) for p in range(4)]
        phase = int(np.argmax(scores))
    downbeats = beats[phase::4]
    secs = int(dur)
    energy = [rms_db(y[k * sr:(k + 1) * sr]) for k in range(secs)]
    audible = [e for e in energy if e > -60]
    median = float(np.median(audible)) if audible else -120.0
    rises = [(energy[k + 1] - energy[k], k + 1) for k in range(secs - 1) if energy[k + 1] > -60]
    drop_delta, drop_t = max(rises) if rises else (0.0, 0)
    mode = "storyboard"
    if start == "auto":
        mode = "auto"
        p60 = float(np.percentile(audible, 60)) if audible else -120.0
        start = None
        for d in downbeats:
            k = int(d)
            if d + total > dur:
                break
            if k < secs and energy[k] >= p60 and all(e >= p60 - 6 for e in energy[k:k + 3]):
                start = d
                break
        if start is None:
            start = float(min(max(0.0, drop_t), dur - total))
            mode = "auto (strongest rise)"
    start = float(start)
    if start + total > dur + 0.05:
        raise RuntimeError(f"sound.start {start:.2f}s + {total:.2f}s runs past the end of the bed ({dur:.1f}s)")
    first = rms_db(y[int(start * sr):int((start + 1.0) * sr)])
    if first < median - QUIET_INTRO_DB:
        raise RuntimeError(f"sound.start {start:.2f}s lands on a quiet part ({first:.1f} dBFS in the first second, "
                           f"track median {median:.1f}); pick a stronger start or use \"start\": \"auto\"")
    vb = [round(b - start, 3) for b in beats if 0 <= b - start <= total]
    vd = [round(b - start, 3) for b in downbeats if 0 <= b - start <= total]
    k0 = int(start)
    ve = [round(e, 1) for e in energy[k0:k0 + int(math.ceil(total))]]
    return {"tempo_bpm": round(tempo, 1), "start_s": round(start, 3), "start_mode": mode,
            "beats_s": vb, "downbeats_s": vd, "energy_db_per_s": ve,
            "strongest_change": {"source_s": drop_t, "delta_db": round(drop_delta, 1),
                                 "video_s": (drop_t - start) if 0 <= drop_t - start <= total else None},
            "bed_duration_s": round(dur, 2), "track_median_db": round(median, 1)}


def loudnorm(src: pathlib.Path, out: pathlib.Path, i: float = MIX_I, tp: float = MIX_TP) -> dict:
    ln = f"loudnorm=I={i}:TP={tp}:LRA={MIX_LRA}"
    p = _run(["ffmpeg", "-hide_banner", "-nostats", "-y", "-i", str(src), "-af", ln + ":print_format=json",
              "-f", "null", "-"])
    m = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", p.stderr, re.DOTALL)
    if not m:
        raise RuntimeError("loudnorm pass 1 printed no measurement")
    meas = json.loads(m[-1])
    _run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-af",
          f"{ln}:measured_I={meas['input_i']}:measured_TP={meas['input_tp']}:measured_LRA={meas['input_lra']}"
          f":measured_thresh={meas['input_thresh']}:offset={meas['target_offset']}:linear=true,aresample={SR}",
          "-ar", str(SR), "-ac", "2", "-c:a", "pcm_f32le", str(out)])
    return {"input_i": float(meas["input_i"]), "input_tp": float(meas["input_tp"])}


def mix(bed_src, start: float, total: float, events: list[dict], sfx_paths: dict, lib: dict, loop: bool,
        work: pathlib.Path) -> tuple[pathlib.Path, dict]:
    """Bed (trimmed, -14 LUFS, loop crossfade) + effects at their planned peaks with gains set from the bed
    level, bed ducked under the effects, final two-pass loudnorm. Returns (wav, record)."""
    import numpy as np
    n = int(round(total * SR))
    pre_len = int(LOOP_XFADE * SR)
    lead = min(start, LOOP_XFADE) if loop else 0.0
    x = decode(bed_src, SR, 2, max(0.0, start - lead), total + lead)
    lead_n = int(round(lead * SR))
    pre = x[:lead_n]
    x = x[lead_n:lead_n + n]
    if len(x) < n:
        x = np.vstack([x, np.zeros((n - len(x), 2))])
    fi = int(0.005 * SR)
    x[:fi] *= np.linspace(0, 1, fi)[:, None]
    if loop:
        tail_src = pre if len(pre) == pre_len else x[:pre_len]
        x = loop_bed(x, tail_src, pre_len)
        loop_rec = {"crossfade_s": LOOP_XFADE, "into": "music before sound.start" if len(pre) == pre_len
                    else "the opening of the bed"}
    else:
        fo = int(1.2 * SR)
        x[-fo:] *= np.linspace(1, 0, fo)[:, None]
        loop_rec = None
    raw = work / "bed-sd-raw.wav"
    write_wav(x, raw)
    bed_wav = work / "bed-sd.wav"
    bed_meas = loudnorm(raw, bed_wav, MIX_I, -1.5)
    bed = decode(bed_wav, SR, 2)[:n]
    if len(bed) < n:
        bed = np.vstack([bed, np.zeros((n - len(bed), 2))])
    bed_all_db = rms_db(bed)
    fx = np.zeros_like(bed)
    placed = []
    seg_cache = {}
    for e in events:
        used, note = resolve(lib, e["id"])
        if used["id"] not in seg_cache:
            seg_cache[used["id"]] = sfx_segment(sfx_paths[used["id"]], used["window"])
        seg, peak_off = seg_cache[used["id"]]
        st = int(round((e["t"] - peak_off) * SR))
        s = seg
        if st < 0:
            s, st = seg[-st:], 0
        s = s[:max(0, n - st)]
        if len(s) == 0:
            continue
        c = int(e["t"] * SR)
        bed_db = rms_db(bed[max(0, c - int(0.2 * SR)):c + int(0.2 * SR)])
        if bed_db < -45:
            bed_db = bed_all_db
        sfx_db, _ = peak_window_db(seg)
        g_db = gain_for(bed_db, sfx_db, e["rel_db"])
        fx[st:st + len(s)] += s * 10 ** (g_db / 20)
        placed.append({"t_s": round(e["t"], 3), "role": e["role"], "id": e["id"], "file_id": used["id"],
                       "rel_db": round(min(REL_MAX, max(REL_MIN, e["rel_db"])), 1), "gain_db": round(g_db, 1),
                       "bed_db": round(bed_db, 1), **({"note": note} if note else {})})
    duck = duck_curve(fx)
    out = bed * duck[:, None] + fx
    pre_wav = work / "mix-sd-raw.wav"
    write_wav(out, pre_wav)
    final = work / "mix-sd.wav"
    meas = loudnorm(pre_wav, final, MIX_I, MIX_TP)
    rec = {"bed_loudnorm": bed_meas, "mix_loudnorm": meas, "events": placed, "loop": loop_rec,
           "ducking": {"depth_db": DUCK_DB, "attack_ms": DUCK_ATTACK * 1000, "release_ms": DUCK_RELEASE * 1000,
                       "key": "sound effects (no voice track in render3 yet)",
                       "min_bed_gain_db": round(20 * math.log10(max(float(duck.min()), 1e-6)), 1)}}
    return final, rec


def measure(path: pathlib.Path) -> dict:
    p = _run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-map", "0:a",
              "-af", "ebur128=peak=true:framelog=info", "-f", "null", "-"])
    return parse_ebur128(p.stderr)
