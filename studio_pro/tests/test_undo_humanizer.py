# -*- coding: utf-8 -*-
import math

import pytest


@pytest.fixture(scope="module")
def window():
    from PySide6.QtWidgets import QApplication
    from studio_pro.ui.theme import apply_theme
    from studio_pro.ui.app import App
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    win = App()
    win.show()
    yield win
    win.close()


def _map_file(tmp_path):
    lines, t = [], 1000
    for i in range(40):
        x = int(256 + 150 * math.cos(i * 0.4))
        y = int(192 + 110 * math.sin(i * 0.4))
        lines.append(f"{x},{y},{t},1,0,0:0:0:0:")
        t += 180
    p = tmp_path / "undo.osu"
    p.write_text("osu file format v14\n\n[General]\nAudioFilename: a.mp3\n\n[Metadata]\nTitle:T\n\n"
                 "[Difficulty]\nCircleSize:4\n\n[HitObjects]\n" + "\n".join(lines) + "\n", encoding="utf-8")
    return str(p)


def test_change_undo_redo_cycle(window, tmp_path):
    page = window.pages["humanize"]
    window.switch_page("humanize")
    page.load_path(_map_file(tmp_path))
    assert not page.history.can_undo() and not page.btn_undo.isEnabled()
    page.action_humanize()
    assert page.history.can_undo() and page.btn_undo.isEnabled()
    changed = len(page.hum_new_objs)
    assert changed > 0
    page.action_undo()
    assert page.hum_new_objs == [] and page.btn_redo.isEnabled()
    page.action_redo()
    assert len(page.hum_new_objs) == changed


def test_loading_new_file_clears_history(window, tmp_path):
    page = window.pages["humanize"]
    page.load_path(_map_file(tmp_path))
    page.action_humanize()
    page.load_path(_map_file(tmp_path))
    assert not page.history.can_undo()


def test_undo_with_no_history_is_safe(window):
    page = window.pages["humanize"]
    page.history.clear()
    page.action_undo()
    page.action_redo()


def test_preset_apply_can_be_undone(window):
    from studio_pro.core import presets as P
    page = window.pages["presets"]
    hum = window.pages["humanize"]
    hum.apply_settings({"strength": 0.2, "jitter": 1.0, "toggles": {}})
    before = round(hum.h_strength.value(), 2)
    page._kind_last = "humanize"
    preset = next(p for p in P.builtin() if p["kind"] == "humanize" and "Сильная" in p["name"])
    page.history.record(page._snapshot("humanize"))
    hum.apply_settings(dict(preset["settings"]))
    assert round(hum.h_strength.value(), 2) == 0.9
    page.action_undo()
    assert round(hum.h_strength.value(), 2) == before
    page.action_redo()
    assert round(hum.h_strength.value(), 2) == 0.9
