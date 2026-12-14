"""Report on validated storyboard3 data using render3's own layout and source probes."""
import render3 as r


def check(spec, assets, engine):
    sizes = {a["name"]: (a["width"], a["height"]) for a in assets}
    mx, my = round(.06 * r.W), round(.06 * r.H)
    right, bottom = round(.88 * r.W), round(.80 * r.H)
    rows = []
    first = {}

    def record(name, ok, at, **details):
        rows.append(dict(check=name, status="PASS" if ok else "FAIL", shot=i,
                         time_s=round(offset + at, 6), **details))

    def text(boxes, at, caption=True):
        if caption:
            record("caption_lines", len(boxes) <= 2, at, lines=len(boxes))
        for line, box in enumerate(boxes, 1):
            x0, y0, x1, y1 = box["bbox"]
            info = dict(line=line, bbox=box["bbox"])
            record("margin", mx <= x0 and my <= y0 and x1 <= r.W-mx and y1 <= r.H-my, at, **info)
            record("right_ui", x1 <= right, at, **info)
            record("bottom_ui", y1 <= bottom, at, **info)
            for key in ("family", "palette"):
                expected = first.setdefault(key, box[key])
                record(key, box[key] == expected, at, value=box[key], expected=expected)

    def static(start, end):
        span = round(end - start, 6)
        record("static", span <= 2, start, duration_s=span)

    video = spec["kind"] == "video"
    items = spec["shots" if video else "slides"]
    offset = 0
    for i, item in enumerate(items):
        source = sizes[item["asset"]]
        w, h = r.crop_pixels(item["crop"], *source)
        push = float(f"{item.get('push_in', 0):.4f}")
        frames = r.frame_count(item["duration"]) if video else 1
        final = (frames - 1) / r.FPS if push else 0
        ratio = max(r.W / w, r.H / h) * (1 + push * (frames - 1) / frames)
        record("upscale", ratio <= 1.25, final, crop_px=[w, h], source_px=source,
               ratio=round(ratio, 6), asset=item["asset"])
        if not video:
            what = f"slides[{i}]"
            blocks, position = r.slide_layout(item, engine, what)
            text(engine.boxes(blocks, what, **position), 0)
            record("caption_layers", True, 0, layers=1)
            continue

        caps = item["captions"]
        duration = frames / r.FPS
        events = {0, duration}
        # Compare different screens, never successive word reveals of one layer.
        previous_end = None
        for cap in caps:
            start = round(cap["at"] * 1000)
            end = round(cap["until"] * 1000)
            gap = None if previous_end is None else start - previous_end
            record("caption_layers", gap is None or gap >= 100, start / 1000, gap_ms=gap)
            previous_end = max(previous_end or 0, end)
        if not caps:
            record("caption_layers", True, 0, layers=0)
        for _, reveal, start, _, blocks, what in r.caption_layouts(caps, engine, str(i)):
            at = round(start, 3)
            events.add(at)
            text(engine.boxes(blocks, what, reveal=reveal), at)
        if push or spec["assets"][item["asset"]]["type"] == "video":
            record("static", True, 0, motion=True)
        else:
            times = sorted(events)
            for start, end in zip(times, times[1:]):
                static(start, end)
        offset += duration

    if video:
        i = len(items)
        end = spec["end"]
        blocks, position = r.end_layout(end, engine)
        text(engine.boxes(blocks, "end card", **position), 0, caption=False)
        static(r.END_FADE, r.frame_count(end["duration"]) / r.FPS)

    summary = {}
    for row in rows:
        key = row["check"]
        if summary.get(key) != "FAIL":
            summary[key] = row["status"]
    return dict(app=spec["app"], id=spec["id"], kind=spec["kind"],
                status="FAIL" if "FAIL" in summary.values() else "PASS",
                checks=summary, observations=rows)
