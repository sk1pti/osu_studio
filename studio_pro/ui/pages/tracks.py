# -*- coding: utf-8 -*-
"""Страница «Треки»: музыка из ваших карт, двойной клик — играть."""
import os

from PySide6.QtWidgets import QComboBox, QFileDialog, QHBoxLayout, QListWidget, QListWidgetItem

from ...config import D_IN, load_settings, save_settings
from ...core.lazer import default_lazer_dir, files_dir, scan_lazer_audio
from ...core.tracks import label, scan_tracks
from ..widgets import Card, Field, Button, Log, page_header, caption, scroll_page
from ..worker import Job


class Page:
    def __init__(self, app):
        self.app = app
        self.view, self.box = scroll_page(backdrop="tracks")
        self._tracks = []
        self._job = None
        self._build()
        s = load_settings()
        folder = s.get("music_folder") or s.get("songs_folder") or ""
        source = s.get("music_source") or ("songs" if folder else "lazer")
        if not folder:
            lz = default_lazer_dir()
            if files_dir(lz):
                folder, source = str(lz), "lazer"
        self.f_folder.setText(folder)
        self.cb_source.setCurrentIndex(max(0, self.cb_source.findData(source)))
        self._on_source_changed()

    def _build(self):
        page_header(self.box, "Треки", "Музыка из ваших карт. Двойной клик — играть, плеер внизу окна.")
        card = Card("Папка с картами", "обычно это Songs из osu!")
        self.box.addWidget(card)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.f_folder = Field()
        self.cb_source = QComboBox()
        self.cb_source.addItem("Songs (stable)", "songs")
        self.cb_source.addItem("Кеш lazer", "lazer")
        self.cb_source.currentIndexChanged.connect(lambda *_: self._on_source_changed())
        row.addWidget(self.cb_source)
        row.addWidget(self.f_folder, 1)
        row.addWidget(Button("Обзор", self.pick, "ghost"))
        row.addWidget(Button("Найти lazer", self.use_lazer, "info"))
        row.addWidget(Button("Сканировать", self.scan, "primary"))
        card.body.addLayout(row)
        card.body.addWidget(caption("Треки, для которых в папке есть .osu и аудиофайл, попадают в плейлист.", size=9))

        lib = Card("Плейлист")
        self.box.addWidget(lib, 1)
        self.lst = QListWidget()
        self.lst.setMinimumHeight(340)
        self.app.music.changed.connect(self._highlight)
        self.lst.itemDoubleClicked.connect(lambda item: self.app.music.play_index(self.lst.row(item)))
        lib.body.addWidget(self.lst, 1)
        self.log = Log(3)
        lib.body.addWidget(self.log)

    def source(self):
        return self.cb_source.currentData()

    def _on_source_changed(self):
        lazer = self.source() == "lazer"
        self.f_folder.setPlaceholderText(
            "папка данных osu!lazer (внутри неё files)" if lazer else "папка Songs из osu!")

    def use_lazer(self):
        lz = default_lazer_dir()
        if not files_dir(lz):
            return self.app.notify("Кеш osu!lazer не найден. Укажите папку вручную", "warn")
        self.cb_source.setCurrentIndex(self.cb_source.findData("lazer"))
        self.f_folder.setText(str(lz))
        self.scan()

    def pick(self):
        d = QFileDialog.getExistingDirectory(self.app, "Папка с картами", self.f_folder.text() or str(D_IN))
        if d:
            self.f_folder.setText(d)
            self.scan()

    def scan(self):
        folder = self.f_folder.text().strip()
        if not folder or not os.path.isdir(folder):
            return self.app.notify("Укажите папку с картами", "warn")
        if self._job is not None and self._job.isRunning():
            return self.app.notify("Сканирование уже идёт", "warn")
        source = self.source()
        data = load_settings()
        data["music_folder"] = folder
        data["music_source"] = source
        save_settings(data)
        scan = scan_lazer_audio if source == "lazer" else scan_tracks
        job = Job(lambda j: scan(folder), self.app)
        job.on_done = self._on_scanned
        job.on_fail = lambda msg: self.log.add(msg, "err")
        self.log.set_message("Сканирую…")
        self._job = job
        job.start()

    def _on_scanned(self, tracks):
        self._tracks = tracks
        self.lst.clear()
        for t in tracks:
            QListWidgetItem(label(t), self.lst)
        self.app.music.load(tracks)
        self.log.set_message(f"Треков найдено: {len(tracks)}" + (
            " (названия по хешам: база lazer не читается)" if tracks and tracks[0].get("source") == "lazer" else ""))
        self.app.notify(f"Треков в плейлисте: {len(tracks)}", "ok")

    def _highlight(self, track):
        if not track:
            return
        for i, t in enumerate(self._tracks):
            if t["audio"] == track["audio"]:
                self.lst.setCurrentRow(i)
                return

    def tracks(self):
        return self._tracks

    def prefs(self):
        return {}
