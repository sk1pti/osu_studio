# -*- coding: utf-8 -*-
"""Отрисовка карточки итогов в PNG и копирование в буфер обмена."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import QApplication

from .theme import BG, BORDER, PINK, SURFACE, TEXT, TEXT_2, TEXT_3


def render_card(card):
    img = QImage(card["width"], card["height"], QImage.Format.Format_ARGB32)
    img.fill(QColor(BG))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    w, h = card["width"], card["height"]
    p.fillRect(QRectF(40, 40, w - 80, h - 80), QColor(SURFACE))
    p.setPen(QColor(BORDER))
    p.drawRect(QRectF(40, 40, w - 80, h - 80))
    p.fillRect(QRectF(40, 40, 8, h - 80), QColor(PINK))
    p.setPen(QColor(TEXT))
    f = QFont("Segoe UI", 34, QFont.Weight.Bold)
    p.setFont(f)
    p.drawText(QRectF(80, 70, w - 160, 70), Qt.AlignmentFlag.AlignLeft, card["title"])
    y = 170
    for label, value in card["rows"]:
        p.setFont(QFont("Segoe UI", 16))
        p.setPen(QColor(TEXT_2))
        p.drawText(QRectF(80, y, 420, 50), Qt.AlignmentFlag.AlignLeft, label)
        p.setFont(QFont("Segoe UI", 20, QFont.Weight.DemiBold))
        p.setPen(QColor(TEXT))
        p.drawText(QRectF(500, y, w - 580, 50), Qt.AlignmentFlag.AlignLeft, value)
        y += 62
    if card.get("mode"):
        p.setFont(QFont("Segoe UI", 15, QFont.Weight.DemiBold))
        p.setPen(QColor(BG))
        p.fillRect(QRectF(w - 80 - 340, 70, 320, 40), QColor(PINK))
        p.drawText(QRectF(w - 80 - 340, 70, 320, 40), Qt.AlignmentFlag.AlignCenter, card["mode"])
    p.setFont(QFont("Segoe UI", 14))
    p.setPen(QColor(TEXT_3))
    p.drawText(QRectF(80, h - 110, w - 160, 36), Qt.AlignmentFlag.AlignLeft, card["footer"])
    p.end()
    return img


def copy_to_clipboard(image):
    app = QApplication.instance()
    if app is None:
        raise RuntimeError("буфер обмена доступен только в запущенной программе")
    app.clipboard().setImage(image)
