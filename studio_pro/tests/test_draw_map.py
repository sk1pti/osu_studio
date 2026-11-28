# -*- coding: utf-8 -*-
import math

import pytest

from studio_pro.core.draw_map import MARGIN, MIN_TIME_GAP_MS, PF_H, PF_W, build_notes, build_osu, profile
from studio_pro.core.parser import parse_osu
from studio_pro.core.snap import snap_report


def _circle_stroke(seconds=40, bpm=120.0, offset=0.0, step_ms=20):
    """Рисунок: окружность, которая делает полный круг за 2 такта. Точки каждые 20 мс."""
    out, t = [], 0.0
    period_ms = 60000.0 / bpm * 8
    while t <= seconds * 1000:
        a = 2 * math.pi * ((t - offset) / period_ms)
        out.append((t, 256 + 150 * math.cos(a), 192 + 120 * math.sin(a)))
        t += step_ms
    return out


STROKE = _circle_stroke()


def test_profile_is_monotonic_in_difficulty():
    ps = [profile(d) for d in range(-5, 6)]
    gaps = [p["min_gap_px"] for p in ps]
    sl = [p["slider_prob"] for p in ps]
    assert gaps == sorted(gaps, reverse=True)
    assert sl == sorted(sl)
    assert len(profile(5)["divisors"]) > len(profile(-5)["divisors"])


def test_harder_gives_more_notes():
    counts = [len(build_notes(STROKE, 120.0, 0.0, diff=d)) for d in (-5, 0, 5)]
    assert counts[0] < counts[1] < counts[2], counts


def test_notes_stay_on_field_and_in_time_order():
    notes = build_notes(STROKE, 120.0, 0.0, diff=3)
    assert notes, "должны быть ноты"
    for n in notes:
        assert MARGIN <= n["x"] <= PF_W - MARGIN and MARGIN <= n["y"] <= PF_H - MARGIN
    ts = [n["t"] for n in notes]
    assert ts == sorted(ts)
    assert all(b - a >= MIN_TIME_GAP_MS for a, b in zip(ts, ts[1:]))


def test_sliders_appear_on_hard_and_end_before_next_note():
    notes = build_notes(STROKE, 120.0, 0.0, diff=5, seed=7)
    sliders = [n for n in notes if n["kind"] == "slider"]
    assert sliders, "на высокой сложности должны быть слайдеры"
    for i, n in enumerate(notes[:-1]):
        if n["kind"] == "slider":
            assert notes[i + 1]["t"] > n["end_t"]


def test_output_parses_back_with_same_note_count():
    text, stats = build_osu(STROKE, 120.0, 0.0, "audio.mp3", diff=2, seed=3)
    info = parse_osu(text)
    assert len(info["objs"]) == stats["notes"]
    assert "[Metadata]" in text and "Drawn +2" in text


def test_notes_are_on_the_beat_grid():
    text, _ = build_osu(STROKE, 120.0, 0.0, "a.mp3", diff=0)
    rep = snap_report(text, threshold_ms=3.0)
    assert rep["snapped_ratio"] >= 0.99, rep


def test_too_short_stroke_is_clear_error():
    with pytest.raises(ValueError):
        build_notes([(0, 10, 10)], 120.0, 0.0)


def test_bad_bpm_is_clear_error():
    with pytest.raises(ValueError):
        build_notes(STROKE, 5.0, 0.0)


def test_note_fields_are_consistent():
    """Круг не несёт слайдерных полей; слайдер — ровно 3 контрольные точки и длину не меньше порога."""
    from studio_pro.core.draw_map import SLIDER_MIN_PX
    for diff in (-5, 0, 5):
        for n in build_notes(STROKE, 120.0, 0.0, diff=diff, seed=11):
            if n["kind"] == "circle":
                assert "ctrl" not in n
            else:
                assert len(n["ctrl"]) == 3
                assert n["length"] >= SLIDER_MIN_PX


def test_bezier_sliders_in_output():
    text, stats = build_osu(STROKE, 120.0, 0.0, "a.mp3", diff=5, seed=7)
    b_lines = [l for l in text.splitlines() if "|" in l and ",B|" in l]
    assert stats["sliders"] > 0 and len(b_lines) == stats["sliders"]
    objs = parse_osu(text)["objs"]
    assert all(len(o["pts"]) == 4 for o in objs if o["kind"] == "slider")
