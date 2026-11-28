# -*- coding: utf-8 -*-
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QMessageBox


@pytest.fixture
def no_system_dialogs(monkeypatch):
    def fail(*a, **k):
        raise RuntimeError("системный диалог вместо панели гайда")
    monkeypatch.setattr(QMessageBox, "information", staticmethod(fail))


def test_help_opens_panel_not_system_dialog(window, no_system_dialogs):
    window.switch_page("lint")
    window.show_guide()
    g = window._guide
    assert g.isVisible()
    assert g.title.text() == "Линтер"
    assert "Как пользоваться" in g.body.text()


def test_guide_follows_open_tab(window, no_system_dialogs):
    window.switch_page("humanize")
    window.show_guide()
    assert window._guide.title.text() == "Хуманизатор"


def test_escape_closes_panel(window, no_system_dialogs):
    window.show_guide()
    g = window._guide
    assert g.isVisible()
    g.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))
    assert not g.isVisible()


def test_click_outside_card_closes_panel(window, no_system_dialogs):
    window.show_guide()
    g = window._guide
    from PySide6.QtCore import QPointF, Qt as Q
    from PySide6.QtGui import QMouseEvent
    corner = QPointF(4, 4)
    ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, corner, corner, Q.MouseButton.LeftButton,
                     Q.MouseButton.LeftButton, Q.KeyboardModifier.NoModifier)
    g.mousePressEvent(ev)
    assert not g.isVisible()


def test_card_is_centered_and_bounded(window, no_system_dialogs):
    window.show_guide()
    g = window._guide
    assert g.card.width() <= 620
    assert abs(g.card.x() - (g.width() - g.card.width()) // 2) <= 1
