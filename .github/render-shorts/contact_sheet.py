#!/usr/bin/env python3
"""Contact sheet for one rendered short, so every review LOOKS at every shot.

Writes a PNG grid with:
  * the frame at 0.3 s (what a viewer sees while deciding to scroll on),
  * one frame from the middle of every shot,
  * one frame from the middle of the end card (if any).

Each cell is a half-size frame (540x960) so UI text in the source screenshot is
still readable on the sheet: the review rule in content/REVIEW-RULE.md is judged
on this sheet, and it can only be judged if competing text is visible here.

Use from render.py (after the poster is written):

    from contact_sheet import write_contact_sheet
    write_contact_sheet(mp4, [s["duration"] for s in sb["shots"]],
                        report_dir / "posters" / f"{app}-{id}.contact.png",
                        xfade=XFADE, end_card=sb.get("end_card", {}).get("duration"))

or stand-alone:

    python contact_sheet.py --storyboard content/x/y/storyboard.json \
        --mp4 media/x/y.mp4 --out y.contact.png [--xfade 0.3]

Needs only the Python standard library plus ffmpeg/ffprobe on PATH
(fc-match optional, for the timestamp labels; labels are skipped if no font).
Status: written, not yet run (the authoring session had no command line).
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HOOK_T = 0.3          # first frame the review must see
CELL_W, CELL_H = 540, 960
COLS_MAX = 4
PAD = 16
BG = "0x111111"


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def probe_duration(mp4: Path, ffprobe: str = "ffprobe") -> float:
    out = _run([ffprobe, "-v", "error", "-show_entries", "format=duration",
                "-of", "default=nw=1:nk=1", str(mp4)]).stdout.strip()
    return float(out)


def sample_times(durations: list[float], xfade: float,
                 end_card: float | None = None,
                 total: float | None = None) -> list[tuple[str, float]]:
    """(label, t) pairs: hook frame, middle of each shot, middle of end card.

    With crossfades of `xfade` seconds, shot i starts at
    sum(d_j for j < i) - i * xfade; its middle is start + d_i / 2.
    """
    times: list[tuple[str, float]] = [(f"hook {HOOK_T:.1f}s", HOOK_T)]
    segs = [float(d) for d in durations]
    if end_card:
        segs.append(float(end_card))
    start = 0.0
    for i, d in enumerate(segs):
        label = f"shot {i + 1}" if i < len(durations) else "end card"
        times.append((label, start + d / 2.0))
        start += d - xfade
    if total:
        times = [(lab, min(t, max(total - 0.05, 0.0))) for lab, t in times]
    return times


def _font() -> str | None:
    if not shutil.which("fc-match"):
        return None
    try:
        path = _run(["fc-match", "-f", "%{file}", "Noto Sans:bold"]).stdout.strip()
    except (subprocess.CalledProcessError, OSError):
        return None
    return path if path and Path(path).is_file() else None


def _esc(s: str) -> str:
    # drawtext value escaping (inside a single-quoted filter argument)
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _grab(mp4: Path, t: float, out: Path, label: str, font: str | None,
          ffmpeg: str) -> None:
    vf = f"scale={CELL_W}:{CELL_H}:flags=lanczos"
    if font:
        lab = f"{label}  t={t:.2f}s"
        vf_l = (vf + f",drawbox=x=0:y=0:w=iw:h=44:color=black@0.75:t=fill,"
                f"drawtext=fontfile='{_esc(font)}':text='{_esc(lab)}':"
                "fontcolor=yellow:fontsize=28:x=12:y=8")
        try:
            _run([ffmpeg, "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(mp4),
                  "-frames:v", "1", "-vf", vf_l, str(out)])
            return
        except subprocess.CalledProcessError:
            pass  # fall back to an unlabelled cell; labels are in the sidecar
    _run([ffmpeg, "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(mp4),
          "-frames:v", "1", "-vf", vf, str(out)])


def write_contact_sheet(mp4: Path | str, durations: list[float],
                        out_png: Path | str, xfade: float = 0.3,
                        end_card: float | None = None,
                        ffmpeg: str = "ffmpeg",
                        ffprobe: str = "ffprobe") -> dict:
    """Render the sheet to out_png and a sidecar out_png.json; return the record."""
    mp4, out_png = Path(mp4), Path(out_png)
    total = probe_duration(mp4, ffprobe)
    times = sample_times(durations, xfade, end_card, total)
    n = len(times)
    cols = min(n, COLS_MAX)
    rows = (n + cols - 1) // cols
    font = _font()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmpd = Path(tmp)
        for i, (label, t) in enumerate(times):
            _grab(mp4, t, tmpd / f"f_{i:02d}.png", label, font, ffmpeg)
        # pad the grid with blank cells so `tile` always gets a full page
        for i in range(n, cols * rows):
            _run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i",
                  f"color=c={BG}:s={CELL_W}x{CELL_H}", "-frames:v", "1",
                  str(tmpd / f"f_{i:02d}.png")])
        _run([ffmpeg, "-v", "error", "-y", "-framerate", "1",
              "-i", str(tmpd / "f_%02d.png"),
              "-vf", f"tile={cols}x{rows}:padding={PAD}:margin={PAD}:color={BG}",
              "-frames:v", "1", str(out_png)])
    record = {
        "mp4": mp4.name,
        "duration_s": round(total, 3),
        "xfade_s": xfade,
        "grid": f"{cols}x{rows}",
        "cell": f"{CELL_W}x{CELL_H}",
        "cells": [{"label": lab, "t": round(t, 3)} for lab, t in times],
        "labels_drawn": bool(font),
    }
    Path(str(out_png) + ".json").write_text(json.dumps(record, indent=2),
                                            encoding="utf-8")
    return record


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--storyboard", required=True, type=Path)
    ap.add_argument("--mp4", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--xfade", type=float, default=0.3,
                    help="crossfade length used by the renderer (0 for hard cuts)")
    a = ap.parse_args(argv)
    sb = json.loads(a.storyboard.read_text(encoding="utf-8"))
    durations = [float(s["duration"]) for s in sb["shots"]]
    end_card = (sb.get("end_card") or {}).get("duration")
    rec = write_contact_sheet(a.mp4, durations, a.out, a.xfade, end_card)
    print(json.dumps(rec, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
