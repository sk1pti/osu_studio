# -*- coding: utf-8 -*-
import pytest

from studio_pro import i18n
from studio_pro.config import load_settings, save_settings


@pytest.fixture(autouse=True)
def _reset_lang():
    yield
    i18n.set_lang("ru")


def test_english_has_every_russian_key():
    assert i18n.missing("en") == []


def test_translation_switches_and_falls_back():
    i18n.set_lang("en")
    assert i18n.t("nav.lint") == "Linter"
    i18n.set_lang("ru")
    assert i18n.t("nav.lint") == "Линтер"
    assert i18n.t("no.such.key") == "no.such.key"


def test_unknown_language_uses_russian():
    i18n.set_lang("xx")
    assert i18n.current() == "ru"


def test_hiding_section_removes_it_from_menu_and_restores(window):
    s = load_settings()
    before = s.get("hidden_pages")
    try:
        data = load_settings()
        data["hidden_pages"] = ["lint"]
        save_settings(data)
        window.apply_nav_visibility()
        assert not window.tab_visible("lint")
        assert window.tab_visible("settings")
    finally:
        data = load_settings()
        data["hidden_pages"] = before or []
        save_settings(data)
        window.apply_nav_visibility()
    assert window.tab_visible("lint")


def test_active_hidden_page_switches_away(window):
    window.switch_page("lint")
    data = load_settings()
    prev = data.get("hidden_pages")
    try:
        data["hidden_pages"] = ["lint"]
        save_settings(data)
        window.apply_nav_visibility()
        assert window.active_page != "lint"
    finally:
        data = load_settings()
        data["hidden_pages"] = prev or []
        save_settings(data)
        window.apply_nav_visibility()


def test_humanize_has_no_duplicate_cube_button(window):
    from PySide6.QtWidgets import QPushButton
    btns = window.pages["humanize"].view.findChildren(QPushButton)
    assert not any("1:1 Куб" in b.text() for b in btns)
