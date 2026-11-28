# -*- coding: utf-8 -*-
"""Дымовой тест Qt-интерфейса: все страницы открываются, базовые действия не падают."""
import os
import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="module")
def window():
    from studio_pro.ui.theme import apply_theme
    from studio_pro.ui.app import App
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    win = App()
    win.show()
    yield win
    win.close()


@pytest.mark.parametrize("key", ["humanize", "cube", "build", "search", "lint", "ref", "tags", "rules", "plugins", "diff", "presets", "analysis", "tracks", "draw", "community"])
def test_page_opens(window, key):
    window.switch_page(key)
    assert window.current_key() == key


def test_tags_requires_fields(window):
    window.switch_page("tags")
    page = window.pages["tags"]
    page.f_artist.setText("")
    page.f_title.setText("")
    page.gen()  # не должен падать; предупреждение уходит в статус-бар
