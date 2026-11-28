# -*- coding: utf-8 -*-
import pytest

from studio_pro.ui.splash import TOTAL_MS, Splash, frame_state


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    from studio_pro.ui.theme import apply_theme
    qapp = QApplication.instance() or QApplication([])
    apply_theme(qapp)
    return qapp


def test_frame_state_grows_then_fades():
    start = frame_state(0)
    mid = frame_state(400)
    end = frame_state(TOTAL_MS)
    assert start["circle"] == 0.0
    assert mid["circle"] > 0.8
    assert end["window_alpha"] == 0.0


def test_ring_expands_and_fades():
    a, b = frame_state(200), frame_state(800)
    assert b["ring_scale"] > a["ring_scale"]
    assert b["ring_alpha"] < a["ring_alpha"]


def test_splash_emits_finished_once(app):
    s = Splash()
    done = []
    s.finished.connect(lambda: done.append(1))
    for ms in range(0, TOTAL_MS + 200, 50):
        s.set_time(ms)
    s.set_time(TOTAL_MS + 500)
    assert done == [1]


def test_splash_renders_without_error(app):
    s = Splash()
    s.set_time(300)
    s.grab()
    s.set_time(1000)
    s.grab()
