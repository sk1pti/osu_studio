# -*- coding: utf-8 -*-
"""Логика виджетов без отрисовки: значения, границы, шаг, сигналы."""
import pytest


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    from studio_pro.ui.theme import apply_theme
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    return app


def test_slider_clamps_to_range(qapp):
    from studio_pro.ui.widgets import Slider
    s = Slider("x", 0, 10, 0, value=5)
    s.set_value(42)
    assert s.value() == 10
    s.set_value(-3)
    assert s.value() == 0


def test_slider_emits_changed_on_every_set(qapp):
    from studio_pro.ui.widgets import Slider
    s = Slider("x", 0, 1, 0)
    seen = []
    s.changed.connect(seen.append)
    s.set_value(0.25)
    s.set_value(0.25)
    assert seen == [0.25, 0.25]   # программная установка всегда сообщает, как и раньше


def test_slider_drag_snaps_to_step(qapp):
    from studio_pro.ui.widgets import Slider
    s = Slider("x", 0, 10, 1)
    s._drag(s._track.width() * 0.44)   # примерно 4.4 при шаге 1
    assert s.value() == 4.0


def test_toggle_state_and_signal(qapp):
    from studio_pro.ui.widgets import Toggle
    t = Toggle("x", False)
    got = []
    t.changed.connect(got.append)
    t.setChecked(True)
    assert t.isChecked() and got == [True]


def test_fit_playfield_bounds():
    from studio_pro.ui.widgets import fit_playfield
    assert fit_playfield(10, 10) is None          # слишком мало места
    scale, ox, oy = fit_playfield(600, 400)
    assert scale > 0 and ox >= 0 and oy >= 0


def test_playfield_transform_maps_corners(qapp):
    from studio_pro.ui.widgets import playfield_transform
    scale, to_scr = playfield_transform(600, 400)
    x0, y0 = to_scr(0, 0)
    x1, y1 = to_scr(512, 384)
    assert (x1 - x0) / 512 == pytest.approx(scale) and (y1 - y0) / 384 == pytest.approx(scale)


def test_button_command_runs_once(qapp):
    from studio_pro.ui.widgets import Button
    calls = []
    b = Button("ok", lambda: calls.append(1))
    b.click()
    assert calls == [1]


def test_button_without_command_is_safe(qapp):
    from studio_pro.ui.widgets import Button
    Button("ok").click()   # не должно падать
