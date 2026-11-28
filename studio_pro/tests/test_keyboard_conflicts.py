# -*- coding: utf-8 -*-
"""Горячие клавиши не должны отнимать управление у фокусного виджета (ползунки, кнопки, поля ввода)."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


def _focus_on(win, widget):
    """Делает окно активным и ставит фокус на виджет. Без активного окна фокус в тестах не работает."""
    win.activateWindow()
    win.raise_()
    QTest.qWaitForWindowActive(win, 2000)
    widget.setFocus()
    QApplication.processEvents()
    assert QApplication.focusWidget() is widget, f"фокус не встал: {QApplication.focusWidget()}"


@pytest.fixture
def window_on_humanize(window):
    window.switch_page("humanize")
    return window


def test_arrow_steps_timeline_when_timeline_has_focus(window_on_humanize):
    win = window_on_humanize
    tl = win.pages["humanize"].timeline
    tl.set_range(0, 1000)
    tl.set_value(500)
    _focus_on(win, tl)
    QTest.keyClick(tl, Qt.Key.Key_Right)
    assert tl.value() == 600


def test_arrow_moves_focused_qt_slider_not_timeline(window_on_humanize):
    """Настоящий QAbstractSlider с фокусом получает стрелку сам, таймлайн не трогается."""
    from PySide6.QtWidgets import QSlider
    win = window_on_humanize
    tl = win.pages["humanize"].timeline
    tl.set_range(0, 1000)
    tl.set_value(500)
    qs = QSlider(Qt.Orientation.Horizontal, win.pages["humanize"].view)
    qs.setRange(0, 10)
    qs.setValue(3)
    qs.setGeometry(10, 60, 200, 24)
    qs.show()
    _focus_on(win, qs)
    QTest.keyClick(qs, Qt.Key.Key_Right)
    assert qs.value() == 4
    assert tl.value() == 500


def test_space_activates_focused_button_not_playback(window):
    win = window
    win.switch_page("humanize")
    page = win.pages["humanize"]
    clicked = []
    btn = page.btn_undo
    btn.setEnabled(True)
    btn.clicked.connect(lambda: clicked.append(1))
    _focus_on(win, btn)
    QTest.keyClick(btn, Qt.Key.Key_Space)
    assert clicked == [1], "пробел должен нажимать сфокусированную кнопку"


def test_typing_space_in_text_field_is_not_hijacked(window):
    from PySide6.QtWidgets import QLineEdit
    win = window
    win.switch_page("humanize")
    field = QLineEdit(win.pages["humanize"].view)
    field.setGeometry(10, 10, 200, 28)
    field.setText("ab")
    field.show()
    _focus_on(win, field)
    QTest.keyClick(field, Qt.Key.Key_Space)
    assert field.text() == "ab "
