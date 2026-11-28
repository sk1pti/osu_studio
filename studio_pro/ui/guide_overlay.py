# -*- coding: utf-8 -*-
"""Гайд внутри окна: затемнённая подложка и карточка по центру. Не блокирует программу.

Закрывается по Esc, по клику вне карточки и по кнопке «Понятно». Появляется с плавным затуханием.
"""
from PySide6.QtCore import QPropertyAnimation, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QGraphicsOpacityEffect, QLabel, QVBoxLayout, QWidget

from .theme import BORDER_HI, PINK, SURFACE, TEXT, TEXT_2, font
from .widgets import Button

FADE_MS = 180
CARD_MAX_W = 620


class GuideOverlay(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(FADE_MS)

        self.card = QFrame(self)
        self.card.setObjectName("guideCard")
        self.card.setStyleSheet(
            f"QFrame#guideCard {{ background: {SURFACE}; border: 1px solid {BORDER_HI};"
            f" border-radius: 18px; }}")
        lay = QVBoxLayout(self.card)
        lay.setContentsMargins(26, 22, 26, 20)
        lay.setSpacing(12)
        self.title = QLabel()
        self.title.setFont(font(16, True))
        self.title.setStyleSheet(f"color: {TEXT}; background: transparent;")
        self.body = QLabel()
        self.body.setWordWrap(True)
        self.body.setFont(font(10))
        self.body.setStyleSheet(f"color: {TEXT_2}; background: transparent; line-height: 150%;")
        self.body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.accent = QFrame()
        self.accent.setFixedHeight(3)
        self.accent.setStyleSheet(f"background: {PINK}; border-radius: 1px;")
        lay.addWidget(self.accent)
        lay.addWidget(self.title)
        lay.addWidget(self.body)
        close = Button("Понятно", self.close_overlay, "primary")
        lay.addWidget(close, 0, Qt.AlignmentFlag.AlignRight)
        self.hide()

    # ── Показ и закрытие ──────────────────────────────────────────────
    def show_for(self, title, text):
        self.title.setText(title)
        self.body.setText(text)
        self._fit()
        self.show()
        self.raise_()
        self.setFocus()
        self._effect.setOpacity(0.0)
        self._anim.stop()
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()

    def close_overlay(self):
        self.hide()

    def _fit(self):
        """Подложка на всё окно, карточка по центру и не шире CARD_MAX_W."""
        parent = self.parentWidget()
        self.setGeometry(parent.rect())
        w = min(CARD_MAX_W, max(320, parent.width() - 120))
        self.card.setFixedWidth(w)
        self.card.adjustSize()
        h = self.card.sizeHint().height()
        self.card.setGeometry((self.width() - w) // 2, max(40, (self.height() - h) // 2), w, h)

    def resize_to_parent(self):
        if self.isVisible():
            self._fit()

    # ── Рисование и взаимодействие ───────────────────────────────────
    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(8, 9, 12, 170))
        p.end()

    def mousePressEvent(self, event):
        if not self.card.geometry().contains(event.position().toPoint()):
            self.close_overlay()
        else:
            super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close_overlay()
            return
        super().keyPressEvent(event)
