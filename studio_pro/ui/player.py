# -*- coding: utf-8 -*-
"""Плеер треков из карт. Работает на QtMultimedia; если аудиоустройства нет, программа не падает."""
import os

from PySide6.QtCore import QObject, QSize, Qt, QPropertyAnimation, QUrl, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QWidget

from .. import i18n
from ..core.playlist import Playlist
from ..core.tracks import label
from .icons import icon
from .theme import TEXT_2, font


def _mmss(ms):
    s = int(ms) // 1000
    return f"{s // 60}:{s % 60:02d}"


class MusicPlayer(QObject):
    changed = Signal(object)     # текущий трек или None
    playing = Signal(bool)
    error = Signal(str)
    position = Signal(int)       # мс
    duration = Signal(int)       # мс

    def __init__(self, parent=None):
        super().__init__(parent)
        self.playlist = Playlist(shuffle=False)
        self._player = None
        self._out = None
        self._fade = None
        self.available = False
        if os.environ.get("OSU_STUDIO_NO_AUDIO"):
            return   # без звука: тесты и машины без аудиоустройства
        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
            self._out = QAudioOutput(self)
            self._player = QMediaPlayer(self)
            self._player.setAudioOutput(self._out)
            self._player.mediaStatusChanged.connect(self._on_status)
            self._player.errorOccurred.connect(lambda *_: self.error.emit("Не удалось воспроизвести файл"))
            self._player.positionChanged.connect(self.position.emit)
            self._player.durationChanged.connect(self.duration.emit)
            self.available = True
        except Exception as e:  # noqa: BLE001 — нет аудио-устройства или бэкенда: плеер просто выключен
            self.error.emit(f"Плеер недоступен: {e}")

    # ── Управление ────────────────────────────────────────────────────
    def load(self, tracks):
        self.playlist.set_tracks(tracks)
        self.changed.emit(None)

    def current_ms(self):
        """Позиция текущего трека в мс или None, если звука нет. По ней синхронизируется запись рисунка."""
        if self.available and self.playlist.current is not None:
            return int(self._player.position())
        return None

    def is_playing(self):
        return bool(self.available and self._player is not None and self._player.isPlaying())

    def seek(self, ms):
        """Перемотка на любую позицию трека (мс). Без звука ничего не делает."""
        if self.available and self.playlist.current is not None:
            self._player.setPosition(max(0, int(ms)))

    def set_volume(self, percent):
        if self._out is not None:
            self._out.setVolume(max(0.0, min(1.0, percent / 100.0)))

    def volume(self):
        return self._out.volume() if self._out is not None else 0.0

    def play_index(self, idx):
        t = self.playlist.select(idx)
        self._start(t)

    def play_random(self):
        self._start(self.playlist.random_start())

    def next(self):
        self._start(self.playlist.next())

    def prev(self):
        self._start(self.playlist.prev())

    def toggle(self):
        if not self.available or self.playlist.current is None:
            return self.play_random()
        if self._player.isPlaying():
            self._player.pause()
            self.playing.emit(False)
        else:
            self._player.play()
            self.playing.emit(True)

    def autostart(self, target_percent, fade_ms=1500):
        """Включает случайный трек и плавно поднимает громкость (после заставки)."""
        if not self.available or not self.playlist.tracks:
            return
        self.play_random()
        self._fade_to(target_percent / 100.0, fade_ms)

    def _fade_to(self, target, ms):
        if self._out is None:
            return
        self._out.setVolume(0.0)
        self._fade = QPropertyAnimation(self._out, b"volume", self)
        self._fade.setDuration(ms)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(target)
        self._fade.start()

    # ── Внутреннее ────────────────────────────────────────────────────
    def _start(self, track):
        self.changed.emit(track)
        if track is None or not self.available:
            return
        self._player.setSource(QUrl.fromLocalFile(track["audio"]))
        self._player.play()
        self.playing.emit(True)

    def _on_status(self, status):
        from PySide6.QtMultimedia import QMediaPlayer
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.next()


class PlayerBar(QWidget):
    """Компактная полоса управления: ◀ ▶/⏸ ▶▶, название, громкость."""

    def __init__(self, music, parent=None):
        super().__init__(parent)
        self.music = music
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.btn_prev = self._btn("prev", music.prev)
        self.btn_play = self._btn("play_plain", music.toggle)
        self.btn_next = self._btn("next", music.next)
        self.title = QLabel("♪ " + i18n.t("ui.no_track"))
        self.title.setFont(font(9))
        self.title.setStyleSheet(f"color: {TEXT_2};")
        self.title.setMaximumWidth(240)
        self.seek = QSlider()
        self.seek.setOrientation(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        self.seek.setMinimumWidth(160)
        self.seek.setToolTip("Перемотка")
        self._dragging = False
        self._dur = 0
        self.time = QLabel("0:00 / 0:00")
        self.time.setFont(font(8))
        self.time.setStyleSheet(f"color: {TEXT_2};")
        self.seek.sliderPressed.connect(lambda: setattr(self, "_dragging", True))
        self.seek.sliderMoved.connect(lambda v: self.time.setText(f"{_mmss(v)} / {_mmss(self._dur)}"))
        self.seek.sliderReleased.connect(self._on_seek_released)
        music.position.connect(self._on_position)
        music.duration.connect(self._on_duration)
        self.vol = QSlider()
        self.vol.setOrientation(Qt.Orientation.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.setFixedWidth(80)
        self.vol.setToolTip("Громкость")
        self.vol.valueChanged.connect(music.set_volume)
        row.addWidget(self.btn_prev)
        row.addWidget(self.btn_play)
        row.addWidget(self.btn_next)
        row.addWidget(self.title)
        row.addWidget(self.seek, 1)
        row.addWidget(self.time)
        row.addWidget(self.vol)
        music.changed.connect(self._on_changed)
        music.playing.connect(lambda on: self.btn_play.setIcon(icon("pause" if on else "play_plain")))

    def _btn(self, icon_name, fn):
        b = QPushButton()
        b.setIcon(icon(icon_name))
        b.setIconSize(QSize(14, 14))
        b.setFixedSize(30, 24)
        b.setStyleSheet("padding: 0px; border-radius: 12px;")
        b.setFont(font(9, True))
        b.clicked.connect(lambda *_: fn())
        return b

    def _on_position(self, ms):
        if not self._dragging:
            self.seek.setValue(ms)
            self.time.setText(f"{_mmss(ms)} / {_mmss(self._dur)}")

    def _on_duration(self, ms):
        self._dur = ms
        self.seek.setRange(0, ms)
        self.time.setText(f"{_mmss(self.seek.value())} / {_mmss(ms)}")

    def _on_seek_released(self):
        self._dragging = False
        self.music.seek(self.seek.value())

    def _on_changed(self, track):
        self.title.setText("♪ " + (label(track) if track else i18n.t("ui.no_track")))
