# -*- coding: utf-8 -*-
"""Заставка при запуске: круг и расходящееся кольцо, как при входе в osu!.

Время задаётся методом set_time(ms), поэтому анимацию можно проверить кадр за кадром.
Таймер в реальном запуске просто вызывает set_time с накопленным временем.
"""
import math

from PySide6.QtCore import QElapsedTimer, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from .theme import BG, PINK, PINK_DIM, TEXT, TEXT_2, font

TOTAL_MS = 2000
GROW_END = 480      # круг вырастает
RING_END = 900      # кольцо уходит
FADE_START = 1400   # общий переход в окно
SIZE = 420


def ease_out_back(t):
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def clamp01(x):
    return max(0.0, min(1.0, x))


def frame_state(ms):
    """Чистая функция: состояние кадра по времени. Удобна для тестов."""
    grow = clamp01(ms / GROW_END)
    circle_scale = ease_out_back(grow) if grow > 0 else 0.0
    ring_t = clamp01((ms - 120) / (RING_END - 120))
    ring_scale = 0.9 + 1.1 * ring_t
    ring_alpha = 1.0 - ring_t
    pulse = 0.0
    if ms > GROW_END:
        pulse = math.sin((ms - GROW_END) / 220.0) * 0.03
    text_alpha = clamp01((ms - 380) / 300.0)
    fade = clamp01((ms - FADE_START) / (TOTAL_MS - FADE_START))
    return {
        "circle": max(0.0, circle_scale + pulse),
        "ring_scale": ring_scale,
        "ring_alpha": ring_alpha,
        "text_alpha": text_alpha,
        "window_alpha": 1.0 - fade,
    }


class Splash(QWidget):
    finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.SplashScreen
                            | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(SIZE, SIZE)
        self._state = frame_state(0)
        self._done = False
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def start(self):
        self._clock.start()
        self._timer.start()
        self.show()

    def _tick(self):
        self.set_time(self._clock.elapsed())

    def set_time(self, ms):
        if self._done:
            return
        ms = max(0, min(TOTAL_MS, ms))
        self._state = frame_state(ms)
        self.setWindowOpacity(self._state["window_alpha"])
        self.update()
        if ms >= TOTAL_MS:
            self._done = True
            self._timer.stop()
            self.finished.emit()

    def paintEvent(self, _):
        s = self._state
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx = cy = SIZE / 2
        base = 120.0

        if s["ring_alpha"] > 0.01:
            ring = QColor(PINK)
            ring.setAlphaF(0.55 * s["ring_alpha"])
            p.setPen(QPen(ring, 6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            r = base * s["ring_scale"]
            p.drawEllipse(QRectF(cx - r, cy - r, 2 * r, 2 * r))

        r = base * s["circle"]
        if r > 0.5:
            grad = QRadialGradient(cx, cy, r)
            grad.setColorAt(0.0, QColor(PINK))
            grad.setColorAt(0.75, QColor(PINK_DIM))
            grad.setColorAt(1.0, QColor(BG))
            p.setPen(QPen(QColor("#ffffff"), 4))
            p.setBrush(grad)
            p.drawEllipse(QRectF(cx - r, cy - r, 2 * r, 2 * r))

            if s["text_alpha"] > 0.01 and r > 40:
                txt = QColor(TEXT)
                txt.setAlphaF(s["text_alpha"])
                p.setPen(txt)
                f = QFont(font(26, True))
                p.setFont(f)
                p.drawText(QRectF(0, cy - 40, SIZE, 40), Qt.AlignmentFlag.AlignCenter, "o!")
                sub = QColor(TEXT_2)
                sub.setAlphaF(s["text_alpha"])
                p.setPen(sub)
                p.setFont(font(11))
                p.drawText(QRectF(0, cy + 6, SIZE, 24), Qt.AlignmentFlag.AlignCenter, "osu! Studio PRO")
        p.end()
