# -*- coding: utf-8 -*-
"""Страница «Сообщество»: каталог плагинов, пресеты с оценками, правила, отзывы, статистика."""
import os

from PySide6.QtWidgets import QComboBox, QFileDialog, QHBoxLayout, QListWidget, QListWidgetItem

from ...config import DATA_ROOT, load_settings, save_settings, update_setting
from ...core import presets as P
from ...core.server import ServerClient, ServerError, install_plugin, new_client_id
from ...core.static_catalog import StaticCatalogClient
from ...core.signing import sha256_hex
from ..widgets import Card, Field, Button, Log, Toggle, caption, page_header, scroll_page
from ..worker import Job


def _plugins_dir():
    return DATA_ROOT / "plugins"


class Page:
    def __init__(self, app):
        self.app = app
        self.view, self.box = scroll_page(backdrop="community")
        self._jobs = []
        self._catalog = []
        self._presets = []
        self._rules = []
        self._build()

    def _build(self):
        page_header(self.box, "Сообщество",
                    "Каталог плагинов, пресеты с оценками и правила от других мапперов. Нужен сервер.")
        srv = Card("Сервер", "адрес — с https://")
        self.box.addWidget(srv)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.f_url = Field(load_settings().get("server_url", ""))
        self.f_url.setPlaceholderText("https://ваш-сервер.example")
        row.addWidget(self.f_url, 1)
        row.addWidget(Button("Сохранить", self.save_url, "ghost"))
        row.addWidget(Button("Проверить связь", self.check_link, "info"))
        srv.body.addLayout(row)
        self.stats_on = Toggle("Отправлять анонимную статистику проверок (без файлов и имён)",
                               bool(load_settings().get("send_stats", False)))
        self.stats_on.changed.connect(lambda on: self._save("send_stats", bool(on)))
        srv.body.addWidget(self.stats_on)
        self.status = Log(2)
        srv.body.addWidget(self.status)

        cat = Card("Каталог плагинов", "установка проверяет хеш, подпись и отзыв")
        self.box.addWidget(cat)
        self.lst_cat = QListWidget()
        self.lst_cat.setMinimumHeight(150)
        cat.body.addWidget(self.lst_cat)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(Button("Обновить каталог", self.refresh_catalog, "ghost"))
        row.addWidget(Button("Установить выбранный", self.install_selected, "primary"))
        row.addWidget(Button("Проверить отзывы", self.check_revocations, "ghost"))
        row.addStretch(1)
        cat.body.addLayout(row)

        pre = Card("Пресеты сообщества", "оценивайте и публикуйте свои")
        self.box.addWidget(pre)
        self.lst_pre = QListWidget()
        self.lst_pre.setMinimumHeight(140)
        pre.body.addWidget(self.lst_pre)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(Button("Обновить", self.refresh_presets, "ghost"))
        self.cb_stars = QComboBox()
        for n in range(1, 6):
            self.cb_stars.addItem(f"{n} ★", n)
        row.addWidget(self.cb_stars)
        row.addWidget(Button("Оценить выбранный", self.rate_selected, "primary"))
        row.addWidget(Button("Опубликовать свой пресет…", self.publish_preset, "info"))
        row.addStretch(1)
        pre.body.addLayout(row)

        rules = Card("Правила сообщества", "предложения голосуются")
        self.box.addWidget(rules)
        self.lst_rules = QListWidget()
        self.lst_rules.setMinimumHeight(110)
        rules.body.addWidget(self.lst_rules)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.f_rule = Field()
        self.f_rule.setPlaceholderText("текст правила (от 10 символов) и ссылка на источник")
        row.addWidget(self.f_rule, 1)
        row.addWidget(Button("Обновить", self.refresh_rules, "ghost"))
        row.addWidget(Button("Предложить", self.propose_rule, "primary"))
        rules.body.addLayout(row)
        rules.body.addWidget(caption("Правила попадают в список только после рассмотрения модератором.", size=9))

    # ── Служебное ─────────────────────────────────────────────────────
    def _save(self, key, value):
        update_setting(key, value)

    def _client(self):
        """С адресом сервера — сервер. Без адреса — каталог на GitHub (работает без сервера)."""
        url = self.f_url.text().strip()
        try:
            if url:
                return ServerClient(url)
            return StaticCatalogClient()
        except ServerError as e:
            self.status.set_message(str(e))
            self.app.notify(str(e), "warn")
            return None

    def _run(self, fn, on_done, label):
        job = Job(lambda j: fn(), self.app)
        job.on_done = on_done
        job.on_fail = lambda msg: (self.status.add(f"{label}: {msg}", "err"), self.app.notify(msg, "err"))
        self._jobs.append(job)
        self.status.set_message(f"{label}…")
        job.start()

    def save_url(self):
        url = self.f_url.text().strip()
        if url:
            try:
                ServerClient(url)
            except ServerError as e:
                return self.app.notify(str(e), "warn")
        self._save("server_url", url)
        self.app.notify("Адрес сервера сохранён", "ok")

    # ── Связь ─────────────────────────────────────────────────────────
    def check_link(self):
        client = self._client()
        if client is None:
            return
        self._run(client.version, lambda v: (self.status.set_message(
            f"Связь есть. API v{v['api']}, функции: {', '.join(v['features'])}"),
            self.app.notify("Сервер на связи", "ok")), "Проверка связи")

    # ── Каталог (1, 2) и отзывы (3) ───────────────────────────────────
    def refresh_catalog(self):
        client = self._client()
        if client is None:
            return
        self._run(client.catalog, self._on_catalog, "Каталог")

    def _on_catalog(self, plugins):
        self._catalog = plugins
        self.lst_cat.clear()
        for p in plugins:
            QListWidgetItem(f"{p['name']} {p['version']}  ·  автор: {p['author']}", self.lst_cat)
        self.status.set_message(f"В каталоге плагинов: {len(plugins)}")

    def install_selected(self):
        row = self.lst_cat.currentRow()
        if not (0 <= row < len(self._catalog)):
            return self.app.notify("Выберите плагин в каталоге", "warn")
        client = self._client()
        if client is None:
            return
        entry = self._catalog[row]
        revoked = client.revocations()
        self._run(lambda: install_plugin(entry, client, _plugins_dir(), revoked),
                  self._on_installed, "Установка")

    def _on_installed(self, path):
        self.status.set_message(f"Установлен: {os.path.basename(path)}. Включите его на странице «Плагины».")
        self.app.notify("Плагин установлен — включите в разделе «Плагины»", "ok")

    def check_revocations(self):
        client = self._client()
        if client is None:
            return
        self._run(client.revocations, self._on_revoked, "Отзывы")

    def _on_revoked(self, revoked):
        removed = []
        folder = _plugins_dir()
        if folder.is_dir():
            trusted = dict(load_settings().get("plugins_trusted") or {})
            enabled = set(load_settings().get("plugins_enabled") or [])
            for f in folder.glob("*.py"):
                if sha256_hex(f.read_bytes()) in revoked:
                    f.rename(f.with_suffix(".py.revoked"))
                    trusted.pop(f.stem, None)
                    enabled.discard(f.stem)
                    removed.append(f.name)
            data = load_settings()
            data["plugins_trusted"], data["plugins_enabled"] = trusted, sorted(enabled)
            save_settings(data)
        msg = (f"Отозванные плагины отключены и переименованы: {', '.join(removed)}" if removed
               else f"Установленных отозванных плагинов нет (всего отзывов: {len(revoked)})")
        self.status.set_message(msg)
        self.app.notify(msg, "warn" if removed else "ok")

    # ── Пресеты (5) ───────────────────────────────────────────────────
    def refresh_presets(self):
        client = self._client()
        if client is None:
            return
        self._run(client.presets, self._on_presets, "Пресеты")

    def _on_presets(self, presets):
        self._presets = presets
        self.lst_pre.clear()
        for p in presets:
            label_ = f"{p['name']} · {p['kind']} · ★ {p['rating']} ({p['votes']})"
            QListWidgetItem(label_, self.lst_pre)
        self.status.set_message(f"Пресетов сообщества: {len(presets)}")

    def rate_selected(self):
        row = self.lst_pre.currentRow()
        if not (0 <= row < len(self._presets)):
            return self.app.notify("Выберите пресет", "warn")
        client = self._client()
        if client is None:
            return
        pid = self._presets[row]["id"]
        stars = self.cb_stars.currentData()
        cid = self._client_id()
        self._run(lambda: client.rate_preset(pid, stars, cid),
                  lambda _: (self.app.notify("Оценка принята", "ok"), self.refresh_presets()), "Оценка")

    def publish_preset(self):
        path, _ = QFileDialog.getOpenFileName(self.app, "Пресет", "", f"osu! пресет (*{P.EXT})")
        if not path:
            return
        try:
            preset = P.load_file(path)
        except P.PresetError as e:
            return self.app.notify(str(e), "err")
        client = self._client()
        if client is None:
            return
        self._run(lambda: client.submit_preset(preset),
                  lambda _: (self.app.notify("Пресет опубликован", "ok"), self.refresh_presets()), "Публикация")

    # ── Правила (6) ───────────────────────────────────────────────────
    def refresh_rules(self):
        client = self._client()
        if client is None:
            return
        self._run(client.rules, self._on_rules, "Правила")

    def _on_rules(self, rules):
        self._rules = rules
        self.lst_rules.clear()
        for r in rules:
            QListWidgetItem(r["text"] + (f"  ({r['source_url']})" if r["source_url"] else ""), self.lst_rules)
        self.status.set_message(f"Принятых правил сообщества: {len(rules)}")

    def propose_rule(self):
        text = self.f_rule.text().strip()
        if len(text) < 10:
            return self.app.notify("Текст правила — от 10 символов", "warn")
        client = self._client()
        if client is None:
            return
        self._run(lambda: client.propose_rule(text),
                  lambda _: (self.app.notify("Предложение отправлено на рассмотрение", "ok"), self.f_rule.clear()),
                  "Предложение")

    # ── Статистика (7) ────────────────────────────────────────────────
    def _client_id(self):
        s = load_settings()
        cid = s.get("client_id")
        if not cid:
            cid = new_client_id()
            self._save("client_id", cid)
        return cid

    def send_check_stats(self, check_items):
        """Вызывается из линтера. Шлёт только счётчики кодов проверок, и только если включено."""
        s = load_settings()
        if not s.get("send_stats") or not s.get("server_url"):
            return
        counts = {}
        for item in check_items:
            code = item.get("code")
            if code:
                counts[code] = counts.get(code, 0) + 1
        if not counts:
            return
        try:
            client = ServerClient(s["server_url"])
        except ServerError:
            return
        from ...config import APP_VERSION
        job = Job(lambda j: client.post_stats(counts, APP_VERSION), self.app)
        job.on_fail = lambda msg: None
        self._jobs.append(job)
        job.start()

    def prefs(self):
        return {}
