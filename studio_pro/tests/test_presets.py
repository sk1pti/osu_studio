# -*- coding: utf-8 -*-
import json

import pytest

from studio_pro.core import presets as P


def test_builtin_presets_are_valid():
    items = P.builtin()
    assert len(items) >= 6
    assert {p["kind"] for p in items} == {"cube", "humanize"}
    for p in items:
        assert P.validate(p) == p


def test_round_trip_file(tmp_path):
    p = P.builtin()[0]
    path = tmp_path / "x.osupreset"
    P.save_file(p, path)
    assert P.load_file(path) == p


def test_unknown_fields_are_dropped():
    data = json.loads(P.dumps(P.builtin()[0]))
    data["evil"] = "payload"
    data["settings"]["__import__"] = "os"
    out = P.validate(data)
    assert "evil" not in out and "__import__" not in out["settings"]


def test_numbers_out_of_range_rejected():
    data = json.loads(P.dumps(P.builtin()[0]))
    data["settings"]["strength"] = 99
    with pytest.raises(P.PresetError):
        P.validate(data)


def test_bad_challenge_rejected():
    data = json.loads(P.dumps(P.builtin()[0]))
    data["settings"]["challenge"] = "rm -rf"
    with pytest.raises(P.PresetError):
        P.validate(data)


def test_wrong_format_and_version_rejected():
    with pytest.raises(P.PresetError):
        P.validate({"format": "other", "version": 1})
    with pytest.raises(P.PresetError):
        P.validate({"format": "osupreset", "version": 2})
    with pytest.raises(P.PresetError):
        P.validate([1, 2, 3])


def test_broken_json_file(tmp_path):
    f = tmp_path / "b.osupreset"
    f.write_text("{not json", encoding="utf-8")
    with pytest.raises(P.PresetError):
        P.load_file(f)


def test_empty_name_rejected():
    with pytest.raises(P.PresetError):
        P.make("cube", "   ", "", {})


def test_unknown_kind_rejected():
    with pytest.raises(P.PresetError):
        P.make("exec", "x", "", {})


def test_builtin_cube_preset_changes_cube_page(window):
    cube = window.pages["cube"]
    preset = next(p for p in P.builtin() if p["kind"] == "cube" and "Заполнить" in p["name"])
    cube.apply_settings(dict(preset["settings"]))
    assert cube.v_fill_mode.isChecked() is True
    assert cube.v_step_hum.isChecked() is False


def test_builtin_humanize_preset_changes_humanize_page(window):
    hum = window.pages["humanize"]
    preset = next(p for p in P.builtin() if p["kind"] == "humanize" and "Сильная" in p["name"])
    hum.apply_settings(dict(preset["settings"]))
    assert abs(hum.h_strength.value() - 0.9) < 1e-6


def test_export_current_settings_is_valid_preset(window):
    cube = window.pages["cube"]
    cube.v_pad.set_value(20)
    settings = cube.prefs()["cube_prefs"]
    preset = P.make("cube", "Мой", "тест", settings)
    assert preset["settings"]["pad"] == 20.0
    assert P.validate(preset) == preset
    assert "seed" not in preset["settings"]
