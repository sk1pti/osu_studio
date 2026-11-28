# -*- coding: utf-8 -*-
"""Страница «Анализ карты»: сетка тайминга, участки для внимания и ритм по аудио."""
import os

from PySide6.QtWidgets import QFileDialog, QHBoxLayout

from ...config import D_IN
from ...core import difficulty_hint as H
from ...core.io import read_text
from ...core.rhythm import AudioError, analyse_audio
from ...core.snap import format_report, red_points, snap_report
from ..widgets import Card, Field, Button, Log, caption, page_header, scroll_page
from ..worker import Job


class Page:
    def __init__(self, app):
        self.app = app
        self.view, self.box = scroll_page()
        self._job = None
        self._build()

    def _build(self):
        page_header(self.box, "Анализ карты",
                    "Сетка тайминга, участки для внимания (эвристика) и ритм по аудио. Всё локально.")
        card = Card("Файлы", "аудио необязательно: без него проверяется только карта")
        self.box.addWidget(card)
        card.body.addWidget(caption("Карта (.osu)"))
        card.body.addLayout(self._picker("f_osu", "osu! (*.osu)"))
        card.body.addWidget(caption("Аудио (WAV; MP3/OGG — если установлен ffmpeg)"))
        card.body.addLayout(self._picker("f_audio", "Аудио (*.wav *.mp3 *.ogg)"))
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(Button("Анализировать", self.run, "primary"))
        card.body.addLayout(row)
        self.log = Log(22)
        self.box.addWidget(self.log, 1)

    def _picker(self, attr, flt):
        row = QHBoxLayout()
        row.setSpacing(10)
        f = Field()
        setattr(self, attr, f)
        row.addWidget(f, 1)
        row.addWidget(Button("Обзор", lambda: self._pick(f, flt), "ghost"))
        return row

    def _pick(self, field, flt):
        p, _ = QFileDialog.getOpenFileName(self.app, "Выберите файл", str(D_IN), flt)
        if p:
            field.setText(p)

    def run(self):
        if self._job is not None and self._job.isRunning():
            return self.app.notify("Анализ уже идёт", "warn")
        osu = self.f_osu.text().strip()
        audio = self.f_audio.text().strip()
        if not os.path.isfile(osu):
            return self.app.notify("Выберите файл .osu", "warn")
        text = read_text(osu)

        job = Job(lambda j: _analyse(text, audio), self.app)
        job.on_done = self._done
        job.on_fail = lambda msg: (self.log.add(msg, "err"), self.app.notify("Анализ не выполнен", "err"))
        self.log.set_message("Считаю…")
        self._job = job
        job.start()

    def _done(self, res):
        self.log.clear()
        for level, text in res["lines"]:
            self.log.add(text, level)
        self.app.notify("Анализ готов", "ok")

    def prefs(self):
        return {}


def _analyse(text, audio_path):
    lines = []
    rep = snap_report(text)
    lines += format_report(rep)
    lines += [("info", "")]
    lines += H.format_hints(H.hint_segments(text))

    if audio_path:
        lines += [("info", "")]
        pts = red_points(text)
        map_bpm = 60000.0 / pts[0][1] if pts else None
        first = pts[0][0] if pts else None
        try:
            res = analyse_audio(audio_path, map_bpm=map_bpm, map_first_beat_ms=first)
        except AudioError as e:
            lines.append(("err", f"Аудио: {e}"))
            return {"lines": lines}
        lines.append(("info", f"Аудио: BPM ≈ {res['bpm']} (уверенность {res['confidence']})"))
        if res.get("bpm_refined"):
            lines.append(("info", f"Уточнённый BPM по ударам: {res['bpm_refined']}"))
        if res["bpm_warning"]:
            lines.append(("warn", res["bpm_warning"]))
        if res["phase_ms"] is not None:
            p = res["phase_ms"]
            if abs(p) <= 15:
                lines.append(("ok", f"Сдвиг карты относительно аудио: {p} мс (в норме)"))
            else:
                side = "позже" if p > 0 else "раньше"
                lines.append(("warn", f"Карта {side} аудио на {abs(p)} мс — проверьте первый тайминг"))
    return {"lines": lines}

