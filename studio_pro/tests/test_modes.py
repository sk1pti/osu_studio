# -*- coding: utf-8 -*-
"""Режимы работы: наборы разделов, сохранение выбора, автономная работа без сервера, бейдж на карточке."""
import pytest

from studio_pro.config import load_settings, save_settings
from studio_pro.core import modes as M
from studio_pro.core.session_card import build_card


def _reset():
    data = load_settings()
    data.pop("studio_mode", None)
    data.pop("hidden_pages", None)
    save_settings(data)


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


def test_all_leaf_keys_match_the_real_menu():
    from studio_pro.ui.app import GROUPS, NAV
    real = {k for kids in GROUPS.values() for k in kids} | {k for k in NAV if k not in GROUPS}
    assert set(M.ALL_LEAF) == real


def test_four_modes_exist_with_titles_and_steps():
    assert set(M.MODES) == {"player", "mapper", "challenge", "pro"}
    for key, m in M.MODES.items():
        assert m["title_key"].startswith("mode.") and m["steps"], key


def test_unknown_mode_falls_back_to_full():
    assert M.normalize_mode("нет такого") == "pro"
    assert M.normalize_mode(None) == "pro"


def test_each_mode_hides_what_it_should():
    assert "humanize" in M.mode_hidden("player") and "lint" in M.mode_hidden("player")
    assert "humanize" not in M.mode_hidden("mapper") and "lint" not in M.mode_hidden("mapper")
    assert "cube" not in M.mode_hidden("challenge") and "draw" not in M.mode_hidden("challenge")
    assert M.mode_hidden("pro") == set()


def test_settings_never_hidden_in_any_mode():
    for mode in M.MODES:
        assert "settings" not in M.mode_hidden(mode), mode


def test_pages_are_not_deleted_by_a_mode(window):
    _reset()
    for mode in M.MODES:
        window.apply_nav_visibility()
        assert set(M.ALL_LEAF) <= set(window.pages), mode
    _reset()


def test_switching_mode_saves_and_hides_tabs(window):
    _reset()
    settings_page = window.pages["settings"]
    settings_page.cb_mode.setCurrentIndex(settings_page.cb_mode.findData("player"))
    try:
        assert load_settings()["studio_mode"] == "player"
        assert set(load_settings()["hidden_pages"]) == M.mode_hidden("player")
        assert not window.tab_visible("humanize")
        assert window.tab_visible("lazer")
        assert settings_page.section_toggles["humanize"].isChecked() is False
    finally:
        _reset()
        window.apply_nav_visibility()


def test_manual_hidden_list_still_wins_over_mode(window):
    _reset()
    save_settings({**load_settings(), "studio_mode": "player", "hidden_pages": []})
    try:
        window.apply_nav_visibility()
        assert window.tab_visible("humanize")
    finally:
        _reset()
        window.apply_nav_visibility()


def test_every_mode_works_offline_without_server(window):
    _reset()
    data = load_settings()
    data.pop("server_url", None)
    save_settings(data)
    try:
        for mode in M.MODES:
            save_settings({**load_settings(), "studio_mode": mode, "hidden_pages": sorted(M.mode_hidden(mode))})
            window.apply_nav_visibility()
            window.switch_page("humanize")
            assert window.current_key() in window.pages
    finally:
        _reset()
        window.apply_nav_visibility()


def test_card_shows_mode_badge_only_when_given():
    assert build_card("x", [("a", 1)], mode="Игрок / Тренировка")["mode"] == "Игрок / Тренировка"
    assert build_card("x", [("a", 1)])["mode"] is None


def test_card_with_badge_renders(tmp_path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from studio_pro.ui.session_card import render_card
    img = render_card(build_card("Сессия", [("Действий", 2)], mode="Маппер / Полировка"))
    assert not img.isNull() and img.width() == 1200


def test_wizard_bar_mentions_mode_and_step(window):
    _reset()
    save_settings({**load_settings(), "studio_mode": "challenge"})
    try:
        w = window.pages["wizard"]
        w._show(1)
        assert "Челленджи" in w.bar.text() and "рекомендуем" in w.bar.text()
    finally:
        _reset()
