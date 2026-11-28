# -*- coding: utf-8 -*-
from studio_pro.ui.guides import GUIDES, guide_for
from studio_pro.ui.app import GROUPS, NAV

LEAF_KEYS = sorted({k for kids in GROUPS.values() for k in kids} | {k for k in NAV if k not in GROUPS})


def test_every_menu_section_has_a_guide():
    missing = [k for k in LEAF_KEYS if k not in GUIDES]
    assert missing == [], f"нет гайда для разделов: {missing}"


def test_guides_have_title_and_steps():
    for key, (title, text) in GUIDES.items():
        assert title.strip() and "Как пользоваться" in text, key


def test_unknown_section_gets_placeholder():
    title, text = guide_for("nope")
    assert "ещё не написан" in text


def test_help_button_exists_in_topbar(window):
    from PySide6.QtWidgets import QPushButton
    helps = [b for b in window.findChildren(QPushButton) if b.toolTip() == "Гайд по текущему разделу"]
    assert len(helps) == 1 and not helps[0].icon().isNull()


def test_grouped_pages_are_reachable_by_leaf_key(window):
    """Каждая страница — на своём месте: группа знает вкладку, пункт меню — группу."""
    from studio_pro.ui.app import GROUPS
    for top, kids in GROUPS.items():
        for child in kids:
            window.switch_page(child)
            assert window.current_key() == child
            assert window.active_page == top


def test_community_is_visible_by_default_and_settings_always_visible(window):
    from studio_pro.config import load_settings, save_settings
    data = load_settings()
    saved = data.pop("hidden_pages", None)
    save_settings(data)
    try:
        window.apply_nav_visibility()
        assert window.tab_visible("community")
        assert window.tab_visible("settings")
    finally:
        data = load_settings()
        if saved is None:
            data.pop("hidden_pages", None)
        else:
            data["hidden_pages"] = saved
        save_settings(data)
        window.apply_nav_visibility()


def test_clicking_each_menu_group_opens_a_page(window):
    """Клик по пункту меню-группе (Проверка, Музыка, Расширения, Сборка, Настройки) должен открывать страницу."""
    from studio_pro.ui.app import GROUPS
    for group in GROUPS:
        window.switch_page("humanize")
        window.nav[group].clicked.emit()
        assert window.active_page == group, group
        assert window.current_key() in GROUPS[group], (group, window.current_key())
