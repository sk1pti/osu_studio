# -*- coding: utf-8 -*-
"""Прямые тесты модулей, которые раньше проверялись только косвенно: хуманизатор, пайплайн, сборщик."""
import math
import zipfile

import pytest

from studio_pro import config
from studio_pro.core import pipeline as PP
from studio_pro.core.builder import build_osz
from studio_pro.core.humanizer import ai_likeness_score, humanize_osu_text
from studio_pro.core.parser import parse_osu


def _map(n=40, title="T"):
    lines, t = [], 1000
    for i in range(n):
        x = int(256 + 150 * math.cos(i * 0.4))
        y = int(192 + 110 * math.sin(i * 0.4))
        lines.append(f"{x},{y},{t},1,0,0:0:0:0:")
        t += 180
    return ("osu file format v14\n\n[General]\nAudioFilename: audio.mp3\nMode: 0\n\n"
            f"[Metadata]\nTitle:{title}\nArtist:A\nCreator:C\nVersion:V\n\n"
            "[Difficulty]\nCircleSize:4\nApproachRate:9\nOverallDifficulty:8\nHPDrainRate:5\nSliderMultiplier:1.4\n\n"
            "[TimingPoints]\n0,500,4,2,1,60,1,0\n\n[HitObjects]\n" + "\n".join(lines) + "\n")


def _map_from_objs(objs):
    """Карта из готовых строк [HitObjects] с той же шапкой, что и у _map."""
    head = _map(0)
    return head + "\n".join(objs) + "\n"


OPTS = {"fix_micro_sliders": True, "smooth_streams": True, "break_collinear": True, "break_spirals": True,
        "break_repeats": True, "fix_overlaps": True, "fix_edges": True, "smart_nc": True,
        "strength": 0.75, "organic_jitter": 2.0, "seed": 42}


# ── Хуманизатор ───────────────────────────────────────────────────────
def test_humanizer_keeps_object_count_and_field_bounds():
    new_text, stats, orig, new = humanize_osu_text(_map(), dict(OPTS))
    assert len(new) == len(orig)
    assert all(4 <= o["x"] <= 508 and 4 <= o["y"] <= 380 for o in new)
    assert len(parse_osu(new_text)["objs"]) == len(orig)


def test_humanizer_is_deterministic_per_seed():
    a = humanize_osu_text(_map(), dict(OPTS, seed=7))[0]
    b = humanize_osu_text(_map(), dict(OPTS, seed=7))[0]
    c = humanize_osu_text(_map(), dict(OPTS, seed=8))[0]
    assert a == b and a != c


def test_humanizer_with_everything_off_only_keeps_positions():
    off = dict(OPTS, fix_micro_sliders=False, smooth_streams=False, break_collinear=False, break_spirals=False,
               break_repeats=False, fix_overlaps=False, fix_edges=False, smart_nc=False, organic_jitter=0.0)
    _, _, orig, new = humanize_osu_text(_map(), off)
    assert [(o["x"], o["y"]) for o in orig] == [(o["x"], o["y"]) for o in new]


def test_humanizer_reports_stats_keys():
    _, stats, _, _ = humanize_osu_text(_map(), dict(OPTS))
    for key in ("spirals", "repeats", "overlaps", "stream_spacing", "orig_ai", "new_ai"):
        assert key in stats


def test_ai_score_is_bounded_percentage():
    objs = parse_osu(_map())["objs"]
    assert 0 <= ai_likeness_score(objs) <= 100


# ── Пайплайн ──────────────────────────────────────────────────────────
def test_pipeline_records_which_steps_ran():
    text, stats, orig, new = PP.run_pipeline_on_osu(_map(), ["lint_check"], {}, seed=1)
    assert stats["steps_run"] == ["lint_check"]
    assert len(new) == len(orig)


def test_pipeline_cube_step_adds_tag_to_version():
    text, stats, _, _ = PP.run_pipeline_on_osu(
        _map(), ["cube", "tags"], {"scale_mode": "comfortable", "padding_px": 14.0, "humanize_strength": 0.5,
                           "adjust_cs": True, "adaptive_density": True, "challenge_mode": "none"},
        seed=3, tag_suffix="[1:1 Cube]")
    assert "cube" in stats["steps_run"]
    assert "[1:1 Cube]" in text


def test_corrupt_recipes_file_falls_back_to_defaults(tmp_path, caplog):
    bad = tmp_path / "r.json"
    bad.write_text("{not json", encoding="utf-8")
    recipes = PP.load_recipes(str(bad))
    assert recipes and "Cube + Anti-AI + Tag" in recipes


def test_recipes_roundtrip(tmp_path):
    p = str(tmp_path / "r.json")
    base = PP.load_recipes(p)
    base["Мой рецепт"] = {"steps": ["cube"], "cube_preset": "Custom", "tag_suffix": "[x]"}
    PP.save_recipes(p, base)
    again = PP.load_recipes(p)
    assert again["Мой рецепт"]["steps"] == ["cube"]


def test_diff_summary_empty_is_safe():
    s = PP.compare_diffs_summary([])
    assert s["count"] == 0


# ── Сборщик .osz ──────────────────────────────────────────────────────
@pytest.fixture
def maps(tmp_path):
    files = []
    for i, ver in enumerate(("Easy", "Hard")):
        p = tmp_path / f"d{i}.osu"
        p.write_text(_map(title="Song").replace("Version:V", f"Version:{ver}"), encoding="utf-8")
        files.append(str(p))
    audio = tmp_path / "audio.mp3"
    audio.write_bytes(b"ID3" + b"\x00" * 32)
    return files, str(audio), tmp_path


def test_build_osz_contains_audio_and_one_entry_per_diff(maps):
    files, audio, out = maps
    path = build_osz(files, audio, "", "My Set", False, config.DIFF_PARAMS, config.LADDERS, str(out))
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
    assert "audio.mp3" in names
    assert sum(n.endswith(".osu") for n in names) == 2


def test_build_osz_needs_audio(maps):
    files, _, out = maps
    with pytest.raises(ValueError):
        build_osz(files, str(out / "missing.mp3"), "", "x", False, config.DIFF_PARAMS, config.LADDERS, str(out))


def test_build_osz_auto_ladder_rejects_unsupported_count(maps):
    files, audio, out = maps
    with pytest.raises(ValueError, match="лестниц"):
        build_osz(files * 20, audio, "", "x", True, config.DIFF_PARAMS, config.LADDERS, str(out))


def test_build_osz_auto_ladder_sets_versions(maps):
    files, audio, out = maps
    ladder = config.LADDERS[2]
    path = build_osz(files, audio, "", "Laddered", True, config.DIFF_PARAMS, config.LADDERS, str(out))
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.endswith(".osu")]
    for ver in ladder:
        assert any(f"[{ver}]" in n for n in names), (ver, names)


def test_slider_shape_stays_inside_field_after_moves():
    """Регрессия: сдвиг слайдера к краю не выносит его контрольные точки за поле."""
    objs = ["10,20,1000,2,0,L|40:20,1,80", "300,200,1500,1,0,0:0:0:0:"] + \
           [f"{300 + i * 4},{200 + i * 3},{2000 + i * 180},1,0,0:0:0:0:" for i in range(20)]
    text = _map_from_objs(objs)
    for seed in range(1, 6):
        _, _, _, new = humanize_osu_text(text, dict(OPTS, seed=seed, strength=1.0, organic_jitter=5.0))
        for o in new:
            if o["kind"] == "slider":
                assert all(4 <= px <= 508 and 4 <= py <= 380 for px, py in o["pts"]), (seed, o["pts"])


def test_jitter_counter_matches_real_moves_when_off():
    _, stats, _, _ = humanize_osu_text(_map(), dict(OPTS, organic_jitter=0.0))
    assert stats["jittered"] == 0


def test_out_of_range_options_are_clamped():
    a, _, _, _ = humanize_osu_text(_map(), dict(OPTS, strength=5.0))
    b, _, _, _ = humanize_osu_text(_map(), dict(OPTS, strength=1.0))
    assert a == b


def test_seed_as_string_is_accepted():
    a, _, _, _ = humanize_osu_text(_map(), dict(OPTS, seed="7"))
    b, _, _, _ = humanize_osu_text(_map(), dict(OPTS, seed=7))
    assert a == b


def test_bad_seed_falls_back_to_default():
    a, _, _, _ = humanize_osu_text(_map(), dict(OPTS, seed="абв"))
    b, _, _, _ = humanize_osu_text(_map(), dict(OPTS, seed=42))
    assert a == b


def test_move_keeps_whole_slider_curve_inside_field():
    """Прямая проверка _move: сдвиг, который иначе вынес бы хвост слайдера за край поля."""
    from studio_pro.core import humanizer as H
    o = {"kind": "slider", "x": 480, "y": 200, "pts": [(480, 200), (505, 200)], "slides": 1,
         "len": 25.0, "ex": 505, "ey": 200, "t": 1000, "end": 1100, "ty": 2, "reasons": [], "modified": False}
    H._move(o, 500, 200)
    for px, py in o["pts"]:
        assert H.FIELD_MARGIN_PX <= px <= 512 - H.FIELD_MARGIN_PX, o["pts"]
        assert H.FIELD_MARGIN_PX <= py <= 384 - H.FIELD_MARGIN_PX
    assert (o["x"], o["y"]) == o["pts"][0]
    assert (o["ex"], o["ey"]) == o["pts"][-1]
