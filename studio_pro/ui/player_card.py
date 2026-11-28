# -*- coding: utf-8 -*-
"""Отрисовка карточки игрока в PNG. Рисуется только в главном потоке.

Композиция: слева ник и страна, справа крупный PP (главный акцент), ниже ряд плиток с ранг/точность/игры,
фон приглушён градиентом от левого края, футер отделён линией.
"""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPen, QPixmap

from .theme import BG, PINK, TEXT, TEXT_2, TEXT_3

TILE_FILL = QColor(20, 24, 32, 175)
TILE_EDGE = QColor(255, 255, 255, 38)


def _cover_bg(p, w, h, bg_bytes):
    cover = QImage.fromData(bg_bytes) if bg_bytes else QImage()
    if cover.isNull():
        return
    pm = QPixmap.fromImage(cover).scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                         Qt.TransformationMode.SmoothTransformation)
    p.drawPixmap((w - pm.width()) // 2, (h - pm.height()) // 2, pm)


def _pill(p, rect, fill, text, color, size=15):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(fill)
    p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
    p.setPen(color)
    p.setFont(QFont("Segoe UI", size, QFont.Weight.DemiBold))
    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)


def _spaced(value):
    """1234567 -> «1 234 567»: разделитель тысяч пробелом, как в osu!."""
    try:
        return f"{int(round(float(value))):,}".replace(",", " ")
    except (TypeError, ValueError):
        return str(value)


def render_player_card(data, bg_bytes=None):
    w, h = data["width"], data["height"]
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(QColor(BG))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    _cover_bg(p, w, h, bg_bytes)
    # читаемость: тёмный градиент от левого края, чуть светлее справа
    grad = QLinearGradient(0, 0, w, 0)
    grad.setColorAt(0.0, QColor(10, 11, 15, 215))
    grad.setColorAt(0.55, QColor(10, 11, 15, 150))
    grad.setColorAt(1.0, QColor(10, 11, 15, 110))
    p.fillRect(QRectF(0, 0, w, h), grad)
    p.fillRect(QRectF(0, 0, 8, h), QColor(PINK))

    margin = 72
    # страна и ник
    if data.get("country"):
        _pill(p, QRectF(margin, 64, 92, 34), QColor(PINK), data["country"], QColor(BG), 14)
    p.setPen(QColor(TEXT_2))
    p.setFont(QFont("Segoe UI", 17))
    p.drawText(QRectF(margin + 108, 64, 620, 34), Qt.AlignmentFlag.AlignVCenter, data.get("country_name", ""))
    p.setPen(QColor(TEXT))
    p.setFont(QFont("Segoe UI", 66, QFont.Weight.Bold))
    p.drawText(QRectF(margin, 110, 680, 110), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
               data["username"])

    # главный акцент: PP справа
    stats = data.get("stats") or []
    pp = next((v for label, v in stats if label == "PP"), None)
    if pp is not None:
        right = w - margin
        p.setPen(QColor(TEXT_2))
        p.setFont(QFont("Segoe UI", 15, QFont.Weight.DemiBold))
        p.drawText(QRectF(right - 360, 70, 360, 26), Qt.AlignmentFlag.AlignRight, "PERFORMANCE")
        p.setPen(QColor(PINK))
        p.setFont(QFont("Segoe UI", 96, QFont.Weight.Bold))
        p.drawText(QRectF(right - 460, 92, 460, 130), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   f"{_spaced(pp)}")
    if data.get("badge"):
        _pill(p, QRectF(margin, 238, 340, 36), QColor(255, 255, 255, 30), data["badge"], TEXT, 14)

    # плитки: остальные показатели
    rest = [(l, v) for l, v in stats if l != "PP"]
    if rest:
        gap = 16
        top, th = 300, 150
        box_w = (w - 2 * margin - gap * (len(rest) - 1)) / len(rest)
        for i, (label, value) in enumerate(rest):
            x = margin + i * (box_w + gap)
            rect = QRectF(x, top, box_w, th)
            p.setPen(QPen(TILE_EDGE, 1.5))
            p.setBrush(TILE_FILL)
            p.drawRoundedRect(rect, 18, 18)
            p.setPen(QColor(TEXT_2))
            p.setFont(QFont("Segoe UI", 14))
            p.drawText(QRectF(x, top + 22, box_w, 28), Qt.AlignmentFlag.AlignHCenter, label)
            p.setPen(QColor(TEXT))
            p.setFont(QFont("Segoe UI", 30, QFont.Weight.Bold))
            p.drawText(QRectF(x, top + 56, box_w, 70), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                       value)

    # футер
    p.setPen(QPen(TILE_EDGE, 1))
    p.drawLine(margin, h - 92, w - margin, h - 92)
    p.setPen(QColor(TEXT_3))
    p.setFont(QFont("Segoe UI", 13))
    footer = "osu! Studio PRO · github.com/sk1pti/osu_studio"
    if data.get("background"):
        footer = f"фон: {data['background']}     ·     " + footer
    p.drawText(QRectF(margin, h - 72, w - 2 * margin, 30), Qt.AlignmentFlag.AlignLeft, footer)
    p.end()
    return img
