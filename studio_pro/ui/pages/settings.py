# -*- coding: utf-8 -*-
"""Страница «Настройки»: язык, видимость разделов, запуск."""
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLineEdit
from ...core import osu_credentials as C
from ..worker import Job

from ...config import load_settings, save_settings, update_setting
from ...core.modes import MODES, mode_hidden, normalize_mode
from ... import i18n
from ..widgets import Card, Button, Toggle, page_header, scroll_page

# Разделы, которые можно скрыть. Настройки всегда видны, иначе их не вернуть.
HIDEABLE = ["humanize", "cube", "build", "search", "plugins", "diff", "presets",
            "analysis", "tracks", "draw", "community", "skins", "lazer", "wizard", "lint", "ref", "tags", "rules"]


class Page:
    def __init__(self, app):
        self.app = app
        self.view, self.box = scroll_page()
        self._build()

    def _build(self):
        s = load_settings()
        page_header(self.box, i18n.t("settings.title"), i18n.t("settings.subtitle"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("поиск настройки: например «музыка» или «заставка»")
        self.search.textChanged.connect(self.apply_search)
        self.box.addWidget(self.search)
        self._searchable = []

        mode_card = Card(i18n.t("settings.mode"), i18n.t("settings.mode_hint"))
        self.box.addWidget(mode_card)
        self.cb_mode = QComboBox()
        for key in MODES:
            self.cb_mode.addItem(i18n.t(MODES[key]["title_key"]), key)
        self.cb_mode.setCurrentIndex(max(0, self.cb_mode.findData(normalize_mode(s.get("studio_mode")))))
        self.cb_mode.currentIndexChanged.connect(lambda *_: self.change_mode())
        mode_card.body.addWidget(self.cb_mode)

        api = Card(i18n.t("settings.api_title"), i18n.t("settings.api_hint"))
        self.box.addWidget(api)
        saved = C.load_credentials()
        self.api_id = QLineEdit(saved["client_id"])
        self.api_id.setPlaceholderText("client_id")
        self.api_secret = QLineEdit(saved["client_secret"])
        self.api_secret.setPlaceholderText("client_secret")
        self.api_secret.setEchoMode(QLineEdit.EchoMode.Password)
        api.body.addWidget(self.api_id)
        api.body.addWidget(self.api_secret)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(Button(i18n.t("settings.api_save"), self.api_save, "primary"))
        row.addWidget(Button(i18n.t("settings.api_check"), self.api_check, "info"))
        row.addWidget(Button(i18n.t("settings.api_clear"), self.api_clear, "ghost"))
        row.addStretch(1)
        api.body.addLayout(row)

        lang = Card(i18n.t("settings.language"), i18n.t("settings.language_hint"))
        self.box.addWidget(lang)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.cb_lang = QComboBox()
        for code, name in i18n.LANGS.items():
            self.cb_lang.addItem(name, code)
        self.cb_lang.setCurrentIndex(max(0, self.cb_lang.findData(i18n.current())))
        row.addWidget(self.cb_lang)
        row.addWidget(Button(i18n.t("settings.save"), self.save_lang, "primary"))
        row.addStretch(1)
        lang.body.addLayout(row)

        sec = Card(i18n.t("settings.sections"), i18n.t("settings.sections_hint"))
        self.box.addWidget(sec)
        hidden = set(s.get("hidden_pages") or [])
        self.section_toggles = {}
        for key in HIDEABLE:
            t = Toggle(i18n.t(f"nav.{key}"), key not in hidden)
            t.changed.connect(lambda on, k=key: self._section_changed(k, on))
            self.section_toggles[key] = t
            self._searchable.append((i18n.t(f"nav.{key}"), t))
            sec.body.addWidget(t)

        boot = Card(i18n.t("settings.startup"))
        self.box.addWidget(boot)
        self.t_splash = Toggle(i18n.t("settings.splash"), s.get("splash", True))
        self.t_music = Toggle(i18n.t("settings.music"), s.get("music_autostart", True))
        self.t_updates = Toggle(i18n.t("settings.updates"), s.get("update_check_on_start", True))
        self.t_splash.changed.connect(lambda on: update_setting("splash", bool(on)))
        self.t_music.changed.connect(lambda on: update_setting("music_autostart", bool(on)))
        self.t_updates.changed.connect(lambda on: update_setting("update_check_on_start", bool(on)))
        for t in (self.t_splash, self.t_music, self.t_updates):
            boot.body.addWidget(t)
        self._searchable += [(i18n.t("settings.splash"), self.t_splash),
                             (i18n.t("settings.music"), self.t_music),
                             (i18n.t("settings.updates"), self.t_updates)]

    def api_save(self):
        try:
            C.save_credentials(self.api_id.text(), self.api_secret.text())
        except ValueError as e:
            return self.app.notify(str(e), "warn")
        self.app.notify(i18n.t("settings.api_saved"), "ok")

    def api_check(self):
        cid, secret = self.api_id.text(), self.api_secret.text()
        if not cid.strip() or not secret.strip():
            return self.app.notify(i18n.t("settings.api_need_both"), "warn")
        job = Job(lambda j: C.check_credentials(cid, secret), self.app)
        job.on_done = lambda res: self.app.notify(res[1], "ok" if res[0] else "err")
        job.on_fail = lambda msg: self.app.notify(msg, "err")
        self._api_job = job
        job.start()

    def api_clear(self):
        C.clear_credentials()
        self.api_id.clear()
        self.api_secret.clear()
        self.app.notify(i18n.t("settings.api_cleared"), "info")

    def change_mode(self):
        """Выбор режима: сохраняем его, заменяем список скрытых разделов и обновляем переключатели."""
        mode = self.cb_mode.currentData()
        hidden = mode_hidden(mode)
        update_setting("studio_mode", mode)
        update_setting("hidden_pages", sorted(hidden))
        for key, toggle in self.section_toggles.items():
            toggle.blockSignals(True)
            toggle.setChecked(key not in hidden)
            toggle.blockSignals(False)
        self.app.apply_nav_visibility()
        self.app.notify(i18n.t(MODES[mode]["title_key"]), "ok")

    def apply_search(self, query):
        """Скрывает переключатели, в названии которых нет запроса. Пустой запрос — показывает всё."""
        q = (query or "").strip().lower()
        for label, widget in self._searchable:
            widget.setVisible(not q or q in label.lower())

    def _section_changed(self, key, shown):
        data = load_settings()
        hidden = set(data.get("hidden_pages") or [])
        (hidden.discard if shown else hidden.add)(key)
        data["hidden_pages"] = sorted(hidden)
        save_settings(data)
        self.app.apply_nav_visibility()

    def save_lang(self):
        code = self.cb_lang.currentData()
        update_setting("lang", code)
        self.app.notify(i18n.t("settings.restart_needed"), "info")

    def prefs(self):
        return {}
