# -*- coding: utf-8 -*-
"""Горячие клавиши таймлайна через фильтр событий приложения.

Почему не QShortcut: глобальный shortcut перехватывает клавишу раньше фокусного виджета. Тогда стрелка не двигает
ползунок, а пробел не нажимает кнопку. Здесь сначала смотрим, кто в фокусе: если управляющий элемент — он получает
клавишу сам, и только иначе клавиша идёт на таймлайн.
"""
from PySide6.QtCore import QObject, Qt
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QAbstractSlider, QAbstractSpinBox, QComboBox,
                               QLineEdit, QPlainTextEdit, QTextEdit)

# Виджеты, которые сами обрабатывают клавиши: им не мешаем
OWN_KEYS = (QAbstractButton, QAbstractSlider, QAbstractSpinBox, QComboBox, QLineEdit, QTextEdit,
            QPlainTextEdit, QAbstractItemView)

KEYMAP = {
    (Qt.Key.Key_Left, Qt.KeyboardModifier.NoModifier): ("step", -100),
    (Qt.Key.Key_Right, Qt.KeyboardModifier.NoModifier): ("step", 100),
    (Qt.Key.Key_Left, Qt.KeyboardModifier.ShiftModifier): ("step", -1000),
    (Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier): ("step", 1000),
    (Qt.Key.Key_Home, Qt.KeyboardModifier.NoModifier): ("edge", False),
    (Qt.Key.Key_End, Qt.KeyboardModifier.NoModifier): ("edge", True),
    (Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier): ("play", None),
}


_FILTER = None   # один фильтр на процесс: иначе каждое окно добавляет свой и они копятся


class TimelineHotkeys(QObject):
    """Фильтр один на приложение. Действия идут в текущее окно (set_target), старые окна не копятся."""

    def __init__(self):
        super().__init__()
        self._target = None

    def set_target(self, window):
        self._target = window

    def clear_target(self, window):
        if self._target is window:
            self._target = None

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent
        if self._target is None:
            return False
        if event.type() != QEvent.Type.KeyPress or event.isAutoRepeat() and event.key() == Qt.Key.Key_Space:
            return False
        from PySide6.QtWidgets import QApplication
        focus = QApplication.focusWidget()
        if isinstance(focus, OWN_KEYS):
            return False
        action = KEYMAP.get((Qt.Key(event.key()), event.modifiers()))
        if action is None:
            return False
        kind, arg = action
        win = self._target
        if kind == "step":
            win._timeline_step(arg)
        elif kind == "edge":
            win._timeline_edge(arg)
        else:
            win._timeline_play()
        return True


def install(app):
    """Ставит фильтр клавиш на приложение один раз и возвращает его."""
    global _FILTER
    if _FILTER is None:
        _FILTER = TimelineHotkeys()
        app.installEventFilter(_FILTER)
    return _FILTER
