# -*- coding: utf-8 -*-
"""Полоса по времени карты: плотность нот и отметки мест с замечаниями."""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from ..core.stroke import density_curve
from .theme import PINK, PLAYFIELD, RED, TEXT_3


class TimelineMap(QWidget):
    issue_clicked = Signal(int, str)   # время (мс) и текст замечания

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(54)
        self._density = []
        self._issues = []
        self._span = (0, 0)

    def set_data(self, note_times, issue_items):
        """issue_items — список (время_мс, текст_замечания)."""
        self._density = density_curve(list(note_times)) if note_times else []
        self._issues = sorted(issue_items, key=lambda x: x[0])
        t = sorted(list(note_times) + [x[0] for x in self._issues])
        self._span = (t[0], t[-1]) if t else (0, 0)
        self.update()

    def mousePressEvent(self, event):
        """Клик рядом с красной отметкой: сигнал с её временем и текстом. Далеко от отметок — ничего."""
        if not self._issues:
            return
        x = event.position().x()
        best = min(self._issues, key=lambda it: abs(self.x_of(it[0]) - x))
        if abs(self.x_of(best[0]) - x) <= 8:
            self.issue_clicked.emit(int(best[0]), str(best[1]))

    def x_of(self, t, width=None):
        """Координата X для времени t (мс) в пределах полосы."""
        w = self.width() if width is None else width
        lo, hi = self._span
        if hi <= lo:
            return 0.0
        return (t - lo) / (hi - lo) * w

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(PLAYFIELD))
        if not self._density:
            p.setPen(QColor(TEXT_3))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "полоса появится после проверки карты")
            p.end()
            return
        top = max(c for _, c in self._density) or 1
        bar_w = max(1.0, self.width() / len(self._density))
        for i, (_, c) in enumerate(self._density):
            h = (self.height() - 12) * c / top
            col = QColor(PINK)
            col.setAlphaF(0.3 + 0.7 * c / top)
            p.fillRect(QRectF(i * bar_w, self.height() - 6 - h, max(1.0, bar_w - 1), h), col)
        marker = QColor(RED)
        for t, _msg in self._issues:
            x = self.x_of(t)
            p.fillRect(QRectF(x - 1, 0, 3, 8), marker)
        p.end()
