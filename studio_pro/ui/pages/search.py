# -*- coding: utf-8 -*-
import os
"""Страница «Поиск карт» через osu! API."""
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QComboBox, QFileDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem

from ...config import load_settings, save_settings
from ...osu_api import OsuApi, OsuApiError, STATUSES, client_url
from ...core.library import scan_songs
from ..widgets import Card, Field, Button, Log, page_header, caption, scroll_page
from ..worker import Job
from ..theme import TEXT_3


def item_label(it, local):
    """Подпись результата. Если набор уже есть в Songs, в начале стоит отметка."""
    mark = "✓ " if it.get("id") in local else ""
    return f"{mark}{it['artist']} — {it['title']}  ·  {it['creator']}  [{it['status']}]"


class Page:
    def __init__(self, app):
        self.app = app
        self.view, self.box = scroll_page()
        self._job = None
        self._results = []
        self._local = {}
        self._build()
        s = load_settings().get("osu_api") or {}
        self.f_id.setText(s.get("client_id", ""))
        self.f_secret.setText(s.get("client_secret", ""))

    def _build(self):
        page_header(self.box, "Поиск карт",
                    "Поиск по каталогу osu! через официальный API. Нужны ключи OAuth вашего аккаунта.")

        keys = Card("Ключи osu! API", "создаются в osu! → настройки аккаунта → OAuth")
        self.box.addWidget(keys)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(caption("Client ID"))
        self.f_id = Field()
        self.f_id.setMinimumWidth(160)
        row.addWidget(self.f_id)
        row.addWidget(caption("Client secret"))
        self.f_secret = Field()
        self.f_secret.setEchoMode(QLineEdit.EchoMode.Password)
        row.addWidget(self.f_secret, 1)
        row.addWidget(Button("Сохранить ключи", self.save_keys, "ghost"))
        keys.body.addLayout(row)
        keys.body.addWidget(caption("Секрет хранится в settings.json на этом компьютере. "
                                    "Не передавайте файл другим людям.", TEXT_3, 8))

        local = Card("Скачанные карты", "папка Songs из osu! — отмечаются в результатах")
        self.box.addWidget(local)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.f_songs = Field(load_settings().get("songs_folder", ""))
        row.addWidget(self.f_songs, 1)
        row.addWidget(Button("Обзор", self.pick_songs, "ghost"))
        row.addWidget(Button("Сканировать", self.scan, "info"))
        local.body.addLayout(row)
        self.songs_status = caption("", TEXT_3, 9)
        local.body.addWidget(self.songs_status)

        search = Card("Запрос", "статус и текст")
        self.box.addWidget(search)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.f_query = Field()
        self.f_query.setPlaceholderText("исполнитель, название, маппер…")
        self.f_query.returnPressed.connect(self.run_search)
        row.addWidget(self.f_query, 1)
        self.cb_status = QComboBox()
        self.cb_status.addItems(STATUSES)
        self.cb_status.setCurrentText("ranked")
        row.addWidget(self.cb_status)
        row.addWidget(Button("Искать", self.run_search, "primary"))
        search.body.addLayout(row)

        body = QHBoxLayout()
        body.setSpacing(16)
        self.box.addLayout(body, 1)
        res = Card("Результаты")
        body.addWidget(res, 1)
        self.lst = QListWidget()
        self.lst.setMinimumHeight(320)
        self.lst.currentRowChanged.connect(self.show_details)
        res.body.addWidget(self.lst)

        info = Card("Карта", "двойной клик — открыть на сайте")
        info.setFixedWidth(380)
        body.addWidget(info)
        self.details = Log(12)
        info.body.addWidget(self.details, 1)
        btns = QHBoxLayout()
        btns.setSpacing(10)
        btns.addWidget(Button("Открыть на сайте", self.open_site, "info"))
        btns.addWidget(Button("Открыть в клиенте osu!", self.open_in_client, "success"))
        btns.addStretch(1)
        info.body.addLayout(btns)
        self.lst.itemDoubleClicked.connect(lambda *_: self.open_site())

        self.status_log = Log(3)
        self.box.addWidget(self.status_log)

    # ── Действия ──────────────────────────────────────────────────────
    def save_keys(self):
        data = load_settings()
        data["osu_api"] = {"client_id": self.f_id.text().strip(), "client_secret": self.f_secret.text().strip()}
        save_settings(data)
        self.app.notify("Ключи сохранены", "ok")

    def _api(self):
        data = load_settings().get("osu_api") or {}
        return OsuApi(data.get("client_id", ""), data.get("client_secret", ""))

    def pick_songs(self):
        d = QFileDialog.getExistingDirectory(self.app, "Папка Songs", self.f_songs.text() or "")
        if d:
            self.f_songs.setText(d)
            self.scan()

    def scan(self):
        folder = self.f_songs.text().strip()
        if not folder or not os.path.isdir(folder):
            return self.app.notify("Укажите папку Songs", "warn")
        data = load_settings()
        data["songs_folder"] = folder
        save_settings(data)
        self._local = scan_songs(folder)
        self.songs_status.setText(f"Найдено скачанных наборов: {len(self._local)}")
        self._refresh_labels()
        self.app.notify(f"Скачанных наборов: {len(self._local)}", "ok")

    def _refresh_labels(self):
        for i, it in enumerate(self._results):
            self.lst.item(i).setText(item_label(it, self._local))

    def run_search(self):
        if self._job is not None and self._job.isRunning():
            return self.app.notify("Поиск уже идёт", "warn")
        query = self.f_query.text().strip()
        if not query:
            return self.app.notify("Введите запрос", "warn")
        status = self.cb_status.currentText()
        try:
            api = self._api()
        except OsuApiError as e:
            return self.app.notify(str(e), "err")

        job = Job(lambda j: api.search(query, status), self.app)
        job.on_done = self._on_results
        job.on_fail = self._on_error
        self.status_log.set_message("Ищу…")
        self._job = job
        job.start()

    def _on_results(self, items):
        self._results = items
        self.lst.clear()
        for it in items:
            QListWidgetItem(item_label(it, self._local), self.lst)
        self.status_log.set_message(f"Найдено: {len(items)}")
        self.app.notify(f"Найдено карт: {len(items)}", "ok")
        if items:
            self.lst.setCurrentRow(0)

    def _on_error(self, msg):
        self.status_log.set_message(msg)
        self.app.notify(msg, "err")

    def show_details(self, row):
        if not (0 <= row < len(self._results)):
            return
        it = self._results[row]
        self.details.set_message(
            f"{it['artist']} — {it['title']}\n"
            f"Маппер: {it['creator']}\n"
            f"Статус: {it['status']}\n"
            f"BPM: {it['bpm'] if it['bpm'] is not None else '—'}\n"
            f"ID: {it['id']}\n"
            f"{it['url']}")

    def open_in_client(self):
        row = self.lst.currentRow()
        if not (0 <= row < len(self._results)):
            return self.app.notify("Сначала выберите карту", "warn")
        url = client_url(self._results[row]["id"])
        if not QDesktopServices.openUrl(QUrl(url)):
            self.app.notify("Не удалось открыть osu!. Установлен ли клиент и связан ли с ним osu://?", "err")
        else:
            self.app.notify("Открываю карту в osu!", "ok")

    def open_site(self):
        row = self.lst.currentRow()
        if 0 <= row < len(self._results):
            QDesktopServices.openUrl(QUrl(self._results[row]["url"]))

    def prefs(self):
        return {}
