# -*- coding: utf-8 -*-
import pytest

from studio_pro.core import playability as PL

HEAD = ("osu file format v14\n\n[General]\nAudioFilename: a.mp3\nMode: 0\n\n[Difficulty]\n"
        "CircleSize:4\nSliderMultiplier:1.4\n\n[TimingPoints]\n0,500,4,2,1,60,1,0\n\n[HitObjects]\n")


def _map(objs, timing=None, cs=4):
    text = HEAD.replace("CircleSize:4", f"CircleSize:{cs}")
    if timing:
        text = text.replace("0,500,4,2,1,60,1,0", "\n".join(timing))
    return text + "\n".join(objs) + "\n"


def _codes(res):
    return {i["code"]: i["level"] for i in res["issues"]}


def test_short_gap_detected_far_objects():
    res = PL.check(_map(["100,100,1000,1,0,0:0:0:0:", "200,100,1040,1,0,0:0:0:0:"]))
    assert _codes(res) == {"short_gap": "warn"}


def test_short_gap_ignored_when_objects_are_on_top_of_each_other():
    res = PL.check(_map(["100,100,1000,1,0,0:0:0:0:", "110,100,1040,1,0,0:0:0:0:"]))
    assert "short_gap" not in _codes(res)


def test_gap_just_above_threshold_is_fine():
    res = PL.check(_map(["100,100,1000,1,0,0:0:0:0:", "200,100,1060,1,0,0:0:0:0:"]))
    assert "short_gap" not in _codes(res)


def test_simultaneous_objects_are_errors():
    res = PL.check(_map(["100,100,1000,1,0,0:0:0:0:", "300,100,1000,1,0,0:0:0:0:"]))
    assert _codes(res)["overlap"] == "err" and res["level"] == "err"


def test_big_jump_is_error():
    res = PL.check(_map(["50,50,1000,1,0,0:0:0:0:", "450,300,1100,1,0,0:0:0:0:"]))
    assert _codes(res)["jump"] == "err"
    assert res["max_speed"] > 2800


def test_moderate_jump_is_warning():
    res = PL.check(_map(["50,50,1000,1,0,0:0:0:0:", "250,50,1100,1,0,0:0:0:0:"]))
    assert _codes(res)["jump"] == "warn"


def test_slow_long_move_is_not_a_jump():
    res = PL.check(_map(["50,50,1000,1,0,0:0:0:0:", "250,50,1400,1,0,0:0:0:0:"]))
    assert "jump" not in _codes(res)


def test_short_small_move_below_jump_minimum_is_not_jump():
    res = PL.check(_map(["50,50,1000,1,0,0:0:0:0:", "100,50,1050,1,0,0:0:0:0:"]))
    assert "jump" not in _codes(res)


def test_cluster_detected_for_stacked_notes():
    objs = [f"200,200,{t},1,0,0:0:0:0:" for t in (1000, 1100, 1200, 1300)]
    res = PL.check(_map(objs))
    assert _codes(res)["cluster"] == "warn"


def test_no_cluster_when_notes_spread_out():
    objs = [f"{x},{y},{t},1,0,0:0:0:0:" for (x, y), t in zip([(50, 50), (450, 50), (50, 330), (450, 330)],
                                                              (1000, 1100, 1200, 1300))]
    res = PL.check(_map(objs))
    assert "cluster" not in _codes(res)


def test_slider_end_drives_next_gap():
    # Слайдер 280 px при SV 1.4 и 500 мс на бит: длится 1000 мс, заканчивается в 2000 мс.
    # Следующая нота в 2010 мс далеко от конца — это и прыжок, и короткий интервал.
    res = PL.check(_map(["100,100,1000,2,0,L|380:100,1,280", "450,300,2010,1,0,0:0:0:0:"]))
    assert _codes(res).get("jump") == "err"


def test_slider_duration_formula():
    tp = [(0.0, 500.0, True)]
    obj = {"t": 1000, "len": 280.0, "slides": 1}
    assert PL.slider_end_ms(obj, tp, 1.4) == pytest.approx(2000.0)


def test_inherited_point_speeds_slider_up():
    tp = [(0.0, 500.0, True), (1000.0, -50.0, False)]   # SV x2
    obj = {"t": 1000, "len": 280.0, "slides": 1}
    assert PL.slider_end_ms(obj, tp, 1.4) == pytest.approx(1500.0)


def test_spinners_are_ignored():
    res = PL.check(_map(["256,192,1000,8,0,2000", "50,50,1100,1,0,0:0:0:0:"]))
    assert res["issues"] == []


def test_empty_and_single_object_do_not_crash():
    assert PL.check(_map([]))["level"] == "ok"
    assert PL.check(_map(["100,100,1000,1,0,0:0:0:0:"]))["level"] == "ok"


def test_level_and_counts_summary():
    res = PL.check(_map(["50,50,1000,1,0,0:0:0:0:", "450,300,1100,1,0,0:0:0:0:"]))
    assert res["level"] == "err" and res["counts"] == {"jump": 1}


def test_circle_radius_matches_osu_formula():
    assert PL.circle_radius(4) == pytest.approx(36.48)


def test_out_of_bounds_detected():
    res = PL.check(_map(["600,100,1000,1,0,0:0:0:0:"]))
    assert _codes(res) == {"bounds": "err"}


def test_slider_path_out_of_bounds_detected():
    res = PL.check(_map(["100,100,1000,2,0,L|600:100,1,400"]))
    assert "bounds" in _codes(res)


def test_pipeline_and_linter_agree_on_the_same_map():
    """Одна карта — одна оценка во всех инструментах: регрессия на дубли логики."""
    from studio_pro.core import pipeline
    text = _map(["50,50,1000,1,0,0:0:0:0:", "450,300,1100,1,0,0:0:0:0:"])
    from studio_pro.core.parser import parse_osu
    objs = parse_osu(text)["objs"]
    pipe = pipeline.playable_checklist(objs, text)
    from studio_pro.core.checklist import ranking_checklist
    lint = [i for i in ranking_checklist(text) if i.get("code") == "jump"]
    assert any(c["level"] == "err" for c in pipe)
    assert any(i["level"] == "err" for i in lint)


def test_thresholds_scale_with_level():
    """Высокий уровень допускает больше: быстрые прыжки, короткие интервалы, плотные скопления."""
    order = ["easy", "normal", "hard", "insane", "expert"]
    crits = [PL.LEVELS[k] for k in order]
    assert [c["jump_warn"] for c in crits] == sorted(c["jump_warn"] for c in crits)
    assert [c["short_gap_ms"] for c in crits] == sorted((c["short_gap_ms"] for c in crits), reverse=True)
    assert [c["cluster_min"] for c in crits] == sorted(c["cluster_min"] for c in crits)


def test_same_jump_is_flagged_on_low_level_only():
    # Прыжок 250 px за 150 мс = 1.67 px/мс: резкий на «лёгком» и «обычном», нормален на «экспертном» (порог 2.8)
    text = _map(["50,50,1000,1,0,0:0:0:0:", "300,50,1150,1,0,0:0:0:0:"])
    assert PL.check(text, "easy")["counts"].get("jump") == 1
    assert PL.check(text, "normal")["counts"].get("jump") == 1
    assert "jump" not in PL.check(text, "expert")["counts"]


def test_short_gap_threshold_depends_on_level():
    # Интервал 70 мс: короткий на «лёгком» (порог 90), нормальный на «обычном» (порог 60)
    text = _map(["100,100,1000,1,0,0:0:0:0:", "300,100,1070,1,0,0:0:0:0:"])
    assert PL.check(text, "easy")["counts"].get("short_gap") == 1
    assert "short_gap" not in PL.check(text, "normal")["counts"]


def test_messages_state_the_level_threshold():
    text = _map(["100,100,1000,1,0,0:0:0:0:", "300,100,1070,1,0,0:0:0:0:"])
    msgs = [i["msg"] for i in PL.check(text, "easy")["issues"]]
    assert any("порог уровня" in m and "90" in m for m in msgs), msgs


def test_result_carries_criteria_hint():
    res = PL.check(_map(["100,100,1000,1,0,0:0:0:0:"]), "hard")
    assert res["criteria"].startswith("Сложный")


def test_unknown_level_is_clear_error():
    import pytest as _pt
    with _pt.raises(ValueError, match="неизвестный уровень"):
        PL.check(_map(["100,100,1000,1,0,0:0:0:0:"]), "godlike")
