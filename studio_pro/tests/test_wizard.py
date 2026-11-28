# -*- coding: utf-8 -*-
"""Мастер: шаги идут по порядку, первый шаг требует существующую карту, остальные вызывают существующие действия."""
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


def _osu(path):
    path.write_text("osu file format v14\n[Metadata]\nTitle:T\nArtist:A\nVersion:V\n"
                    "[HitObjects]\n256,192,1000,1,0,0:0:0:0:\n", encoding="utf-8")
    return str(path)


def test_wizard_steps_move_and_stop_at_edges(window):
    w = window.pages["wizard"]
    w._show(0)
    assert not w.btn_back.isEnabled() and w.btn_next.isEnabled()
    w._show(3)   # последний шаг: «Итог»
    assert w.btn_next.isEnabled() is False
    w.back()
    assert w.step == 2


def test_first_step_needs_existing_map(window, tmp_path):
    w = window.pages["wizard"]
    w._show(0)
    window.pages["lazer"].f_map.setText("/нет/такого.osu")
    w.next()
    assert w.step == 0
    window.pages["lazer"].f_map.setText(_osu(tmp_path / "w.osu"))
    w.next()
    assert w.step == 1


def test_setup_step_hands_the_map_to_linter(window, tmp_path):
    w = window.pages["wizard"]
    path = _osu(tmp_path / "wz.osu")
    window.pages["lazer"].f_map.setText(path)
    w._show(1)
    window.pages["lazer"].send("lint")
    assert window.current_key() == "lint"
    assert window.pages["lint"].l_path.text() == path


def test_wizard_is_in_music_group_and_has_guide(window):
    from studio_pro.ui.app import GROUPS
    from studio_pro.ui.guides import GUIDES
    assert "wizard" in GROUPS["music"]
    assert "wizard" in GUIDES


def _reset_state():
    from studio_pro.config import load_settings, save_settings
    data = load_settings()
    data.pop("wizard_state", None)
    save_settings(data)


def test_step_and_map_are_saved_and_restored(window, tmp_path):
    from studio_pro.config import load_settings
    from studio_pro.ui.pages.wizard import Page
    path = _osu(tmp_path / "saved.osu")
    window.pages["lazer"].f_map.setText(path)
    w = window.pages["wizard"]
    w._show(2)
    assert load_settings()["wizard_state"] == {"step": 2, "map": path}
    window.pages["lazer"].f_map.setText("")
    fresh = Page(window)
    fresh.restore_after_build()
    assert fresh.step == 2
    assert window.pages["lazer"].f_map.text() == path
    _reset_state()
    w._show(0)


def test_restore_falls_back_to_first_step_when_map_is_gone(window, tmp_path):
    from studio_pro.config import update_setting
    from studio_pro.ui.pages.wizard import Page
    update_setting("wizard_state", {"step": 3, "map": str(tmp_path / "нет.osu")})
    fresh = Page(window)
    fresh.restore_after_build()
    assert fresh.step == 0
    _reset_state()
