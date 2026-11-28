# -*- coding: utf-8 -*-
"""Страница «Рисовать карту»: ведёте мышкой под музыку, программа строит карту по биту."""
import os
import re
import shutil
import time

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QSlider, QWidget

from ...config import D_IN, D_UTIL, D_WIP
from ...core.draw_map import build_notes, build_osu, profile
from ...core.preview import render, write_wav
from ...core.stroke import density_curve, load_draft, save_draft
from ...core.rhythm import analyse_audio
from ..theme import PINK, PINK_DIM, PLAYFIELD, TEXT_2, TEXT_3, font
from ..widgets import Card, Field, Button, Log, page_header, caption, fit_playfield, scroll_page, make_pen
from ..worker import Job

LEVEL_NAMES = {-5: "очень легко", -3: "легко", -1: "спокойно", 0: "обычно", 1: "бодрее",
               3: "сложно", 5: "экстрим"}


def _level_name(d):
    return LEVEL_NAMES.get(d, "плотнее" if d > 0 else "мягче")


class Canvas(QWidget):
    """Холст: запись мышью, след с затуханием, пульс на каждый бит."""

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self.page = page
        self.setMinimumHeight(360)
        self.setMouseTracking(False)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self.update)
        self._timer.start()
        self._drawing = False

    def _to_field(self, pos):
        fit = fit_playfield(self.width(), self.height())
        if fit is None:
            return None
        scale, ox, oy = fit
        return (pos.x() - ox) / scale, (pos.y() - oy) / scale

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.page.recording:
            p = self._to_field(e.position())
            if p:
                self._drawing = True
                self.page.begin_stroke(p)

    def mouseMoveEvent(self, e):
        if self._drawing:
            p = self._to_field(e.position())
            if p:
                self.page.add_point(p)

    def mouseReleaseEvent(self, e):
        if self._drawing:
            self._drawing = False
            self.page.end_stroke()

    def paintEvent(self, _):
        fit = fit_playfield(self.width(), self.height())
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(PLAYFIELD))
        if fit is None:
            p.end()
            return
        scale, ox, oy = fit

        def scr(x, y):
            return QPointF(ox + x * scale, oy + y * scale)

        p.setPen(make_pen("#374060", 1))
        p.setBrush(QColor("#0d1017"))
        p.drawRoundedRect(QRectF(ox, oy, 512 * scale, 384 * scale), 12, 12)

        now = self.page.now_ms()
        bpm, offset = self.page.grid()
        if bpm and now is not None:
            period = 60000.0 / bpm
            phase = ((now - offset) % period) / period
            radius = (1 - phase) * 60 * scale + 8
            ring = QColor(PINK)
            ring.setAlphaF(max(0.0, 0.5 - 0.5 * phase))
            p.setPen(make_pen(ring.name(), 3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            c = scr(256, 192)
            p.drawEllipse(c, radius, radius)
            glow = QColor(PINK_DIM)
            glow.setAlphaF(0.25 * (1 - phase))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow)
            p.drawEllipse(c, 10 * scale, 10 * scale)

        for stroke in self.page.strokes + ([self.page.current] if self.page.current else []):
            if len(stroke) < 2:
                continue
            for i in range(1, len(stroke)):
                ta, xa, ya = stroke[i - 1]
                tb, xb, yb = stroke[i]
                age = ((now if now is not None else tb) - tb) / 1500.0
                alpha = max(0.0, 1.0 - age)
                if alpha <= 0:
                    continue
                col = QColor(PINK)
                col.setAlphaF(alpha)
                p.setPen(make_pen(col.name(), 2.5 * scale + 0.5))
                p.drawLine(scr(xa, ya), scr(xb, yb))
        p.end()


DRAFT_PATH = D_UTIL / "draw_draft.json"
UTIL_PREVIEW = D_UTIL / "draw_preview.wav"


class DensityBars(QWidget):
    """Кривая плотности: нот в каждом окне времени. Видно, где карта «напрягает»."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = []
        self.setMinimumHeight(56)

    def set_data(self, data):
        self._data = data
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(PLAYFIELD))
        if self._data:
            top = max(c for _, c in self._data) or 1
            n = len(self._data)
            w = self.width() / n
            for i, (_, c) in enumerate(self._data):
                h = (self.height() - 8) * c / top
                col = QColor(PINK)
                col.setAlphaF(0.35 + 0.65 * c / top)
                p.fillRect(QRectF(i * w + 1, self.height() - 4 - h, max(1.0, w - 2), h), col)
        else:
            p.setPen(QColor(TEXT_3))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "кривая появится после штриха")
        p.end()


class Page:
    def __init__(self, app):
        self.app = app
        self.view, self.box = scroll_page(backdrop="draw")
        self.recording = False
        self.strokes = []
        self.current = None
        self._track = None
        self._clock = QElapsedTimer()
        self._job = None
        self._build()

    # ── Интерфейс ─────────────────────────────────────────────────────
    def _build(self):
        page_header(self.box, "Рисовать карту",
                    "Ведите мышкой под музыку. Программа ставит ноты на биты и строит карту. Сложность — ползунок.")

        src = Card("Трек", "BPM и сдвиг можно определить автоматически")
        self.box.addWidget(src)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.f_track = Field()
        row.addWidget(self.f_track, 1)
        row.addWidget(Button("Обзор", self.pick_track, "ghost"))
        row.addWidget(Button("Найти BPM", self.detect, "info"))
        src.body.addLayout(row)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(caption("BPM"))
        self.f_bpm = Field("120")
        self.f_bpm.setFixedWidth(90)
        row.addWidget(self.f_bpm)
        row.addWidget(caption("Сдвиг, мс"))
        self.f_offset = Field("0")
        self.f_offset.setFixedWidth(110)
        row.addWidget(self.f_offset)
        row.addStretch(1)
        src.body.addLayout(row)

        lvl = Card("Сложность", "−5 мягче · 0 обычно · +5 экстрим")
        self.box.addWidget(lvl)
        row = QHBoxLayout()
        row.setSpacing(12)
        self.sl = QSlider(Qt.Orientation.Horizontal)
        self.sl.setRange(-5, 5)
        self.sl.setValue(0)
        self.sl.valueChanged.connect(self._on_level)
        row.addWidget(self.sl, 1)
        self.lbl_level = QLabel()
        self.lbl_level.setFont(font(11, True))
        row.addWidget(self.lbl_level)
        lvl.body.addLayout(row)
        self.lbl_stats = caption("", TEXT_2, 9)
        lvl.body.addWidget(self.lbl_stats)
        self.bars = DensityBars()
        lvl.body.addWidget(self.bars)
        self._on_level(0)

        draw = Card("Холст", "● запись · мышь рисует, пока кнопка нажата")
        self.box.addWidget(draw, 1)
        self.canvas = Canvas(self)
        draw.body.addWidget(self.canvas, 1)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.btn_rec = Button("● Запись", self.toggle_record, "primary")
        row.addWidget(self.btn_rec)
        row.addWidget(Button("Отменить штрих", self.undo, "ghost"))
        row.addWidget(Button("Очистить", self.clear, "ghost"))
        row.addStretch(1)
        row.addWidget(Button("Прослушать", self.listen, "info"))
        row.addWidget(Button("Сгенерировать карту", self.generate, "success"))
        draw.body.addLayout(row)
        self.log = Log(4)
        self.box.addWidget(self.log)
        self._restore_draft()

    # ── Черновик ──────────────────────────────────────────────────────
    def _autosave(self):
        bpm, offset = self.grid()
        save_draft(DRAFT_PATH, self.strokes, {"bpm": bpm, "offset": offset, "level": self.sl.value()})

    def _restore_draft(self):
        strokes, meta = load_draft(DRAFT_PATH)
        if not strokes:
            return
        self.strokes = strokes
        if meta.get("bpm"):
            self.f_bpm.setText(str(meta["bpm"]))
        if meta.get("offset") is not None:
            self.f_offset.setText(str(meta["offset"]))
        self.sl.setValue(int(meta.get("level", 0)))
        self.log.set_message(f"Восстановлен черновик: штрихов {len(strokes)}")
        self._update_stats()

    # ── Сложность ─────────────────────────────────────────────────────
    def _on_level(self, d):
        self.lbl_level.setText(f"{d:+d} · {_level_name(d)}" if d else "0 · обычно")
        self._update_stats()

    def _update_stats(self):
        samples = self._samples()
        if len(samples) < 2:
            return self.lbl_stats.setText("Нарисуйте штрих — здесь появится прогноз плотности")
        bpm, offset = self.grid()
        try:
            notes = build_notes(samples, bpm, offset, diff=self.sl.value())
        except ValueError as e:
            self.bars.set_data([])
            return self.lbl_stats.setText(str(e))
        self.bars.set_data(density_curve([n["t"] for n in notes]))
        prof = profile(self.sl.value())
        dur = max(0.001, (samples[-1][0] - samples[0][0]) / 1000.0)
        self.lbl_stats.setText(f"Нот: {len(notes)} · ~{len(notes) / dur:.1f} в секунду · "
                               f"слайдеров: {sum(n['kind'] == 'slider' for n in notes)} · "
                               f"делители 1/{'/'.join(str(x) for x in prof['divisors'])}")

    # ── Трек и BPM ────────────────────────────────────────────────────
    def grid(self):
        try:
            bpm = float(self.f_bpm.text().replace(",", "."))
            offset = float(self.f_offset.text().replace(",", "."))
        except ValueError:
            return None, 0.0
        return bpm, offset

    def pick_track(self):
        p, _ = QFileDialog.getOpenFileName(self.app, "Трек", str(D_IN), "Аудио (*.mp3 *.ogg *.wav)")
        if p:
            self.f_track.setText(p)
            self._track = {"title": os.path.splitext(os.path.basename(p))[0], "artist": "",
                           "creator": "", "audio": p, "osu": None}
            self.app.music.load([self._track])

    def detect(self):
        path = self.f_track.text().strip()
        if not os.path.isfile(path):
            return self.app.notify("Сначала выберите трек", "warn")
        job = Job(lambda j: _detect(path), self.app)
        job.on_done = self._on_detected
        job.on_fail = lambda msg: (self.log.add(msg, "err"), self.app.notify("Не удалось найти BPM", "err"))
        self.log.set_message("Анализирую трек…")
        self._job = job
        job.start()

    def _on_detected(self, res):
        bpm, offset, conf = res
        self.f_bpm.setText(f"{bpm:.2f}")
        self.f_offset.setText(f"{offset:.0f}")
        self.log.set_message(f"BPM {bpm:.2f}, сдвиг {offset:.0f} мс (уверенность {conf:.2f})")
        self._update_stats()
        self.app.notify("BPM определён", "ok")

    # ── Запись ────────────────────────────────────────────────────────
    def now_ms(self):
        if self.recording and self.app.music.is_playing():
            ms = self.app.music.current_ms()
            if ms is not None:
                return ms
        if self.recording:
            return int(self._clock.elapsed())
        return None

    def toggle_record(self):
        if self.recording:
            return self.stop_record()
        bpm, _ = self.grid()
        if not bpm:
            return self.app.notify("Укажите BPM", "warn")
        if self._track is not None:
            self.app.music.load([self._track])
            self.app.music.play_index(0)
        self._clock.start()
        self.recording = True
        self.current = None
        self.btn_rec.setText("■ Стоп")

    def stop_record(self):
        self.recording = False
        self.end_stroke()
        self.btn_rec.setText("● Запись")
        self._update_stats()

    def begin_stroke(self, p):
        t = self.now_ms()
        if t is None:
            return
        self.current = [(t, p[0], p[1])]

    def add_point(self, p):
        if self.current is None:
            return
        t = self.now_ms()
        if t is None or t <= self.current[-1][0]:
            return
        self.current.append((t, min(512.0, max(0.0, p[0])), min(384.0, max(0.0, p[1]))))

    def end_stroke(self):
        if self.current and len(self.current) > 1:
            self.strokes.append(self.current)
            self._autosave()
            self._update_stats()
        self.current = None

    def undo(self):
        if self.strokes:
            self.strokes.pop()
            self._autosave()
            self._update_stats()

    def clear(self):
        self.strokes = []
        self.current = None
        self._autosave()
        self._update_stats()

    def listen(self):
        """Щелчки на нотах (и поверх трека, если он WAV) — карту можно услышать до генерации."""
        samples = self._samples()
        bpm, offset = self.grid()
        if len(samples) < 2 or not bpm:
            return self.app.notify("Нарисуйте штрих и укажите BPM", "warn")
        try:
            notes = build_notes(samples, bpm, offset, diff=self.sl.value())
        except ValueError as e:
            return self.app.notify(str(e), "err")
        track = self.f_track.text().strip()
        end = max(n.get("end_t", n["t"]) for n in notes) + 1000
        x = render(notes, duration_ms=end, track_path=track if os.path.isfile(track) else None)
        path = write_wav(UTIL_PREVIEW, x)
        self.app.music.load([{"title": "Превью карты", "artist": "", "creator": "", "audio": path, "osu": None}])
        self.app.music.play_index(0)
        self.app.notify(f"Превью: {len(notes)} нот", "ok")

    def _samples(self):
        out = []
        for s in self.strokes:
            out.extend(s)
        out.sort(key=lambda s: s[0])
        return out

    # ── Генерация ─────────────────────────────────────────────────────
    def generate(self):
        samples = self._samples()
        bpm, offset = self.grid()
        if len(samples) < 2:
            return self.app.notify("Сначала нарисуйте рисунок", "warn")
        if not bpm:
            return self.app.notify("Укажите BPM", "warn")
        track = self.f_track.text().strip()
        if not os.path.isfile(track):
            return self.app.notify("Выберите трек: карте нужен аудиофайл", "warn")
        title = os.path.splitext(os.path.basename(track))[0]
        safe = re.sub(r"[^\w\- ]", "_", title).strip()[:60] or "drawn"
        folder = os.path.join(str(D_WIP), f"{safe}_drawn")
        os.makedirs(folder, exist_ok=True)
        audio_name = os.path.basename(track)
        shutil.copy2(track, os.path.join(folder, audio_name))
        try:
            text, stats = build_osu(samples, bpm, offset, audio_name, diff=self.sl.value(),
                                    seed=int(time.time()) % 100000, title=title, artist="",
                                    creator="osu! Studio")
        except ValueError as e:
            return self.app.notify(str(e), "err")
        dest = os.path.join(folder, f"{safe} [Drawn {self.sl.value():+d}].osu")
        with open(dest, "w", encoding="utf-8", newline="") as f:
            f.write(text.replace("\n", "\r\n"))
        self.log.set_message(f"Готово: {dest}\nНот {stats['notes']}, слайдеров {stats['sliders']}, "
                             f"~{stats['density_per_s']} в секунду")
        self.app.notify("Карта создана", "ok")

    def prefs(self):
        return {}


def _detect(path):
    """Фоновая задача: BPM и сдвиг. Сдвиг = (−фаза) по модулю периода."""
    res = analyse_audio(path)
    bpm = float(res["bpm"])
    refined = analyse_audio(path, map_bpm=bpm, map_first_beat_ms=0)
    period = 60000.0 / refined.get("bpm_refined", bpm)
    phase = refined.get("phase_ms") or 0.0
    offset = (-phase) % period
    return refined.get("bpm_refined", bpm), offset, res["confidence"]
