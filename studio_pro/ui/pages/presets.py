# -*- coding: utf-8 -*-
"""Страница «Пресеты»: готовые и свои настройки куба и хуманизатора, импорт и экспорт файлов."""
import os
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QFileDialog, QHBoxLayout, QListWidget, QListWidgetItem, QMessageBox

from ...config import DATA_ROOT
from ...core import presets as P
from ...core.history import History
from ..widgets import Card, Field, Button, Log, page_header, scroll_page

KIND_TITLE = {"cube": "Куб", "humanize": "Хуманизатор"}


def user_dir():
    return DATA_ROOT / "presets"


def _safe_name(name):
    return re.sub(r"[^\w\- ]", "_", name).strip()[:60] or "preset"


class Page:
    def __init__(self, app):
        self.app = app
        self.view, self.box = scroll_page()
        self._items = []   # [(source, preset, path)]
        self.history = History()   # снимки настроек страниц до применения пресета
        self._build()
        self.reload()

    def _build(self):
        page_header(self.box, "Пресеты",
                    "Наборы настроек куба и хуманизатора. Применяются одним кликом, передаются файлом .osupreset.")

        lib = Card("Библиотека", "готовые — встроенные, мои — из папки presets")
        self.box.addWidget(lib)
        self.lst = QListWidget()
        self.lst.setMinimumHeight(260)
        self.lst.currentRowChanged.connect(self._show)
        self.lst.itemDoubleClicked.connect(lambda *_: self.apply_selected())
        lib.body.addWidget(self.lst)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(Button("Применить", self.apply_selected, "primary"))
        row.addWidget(Button("Удалить мой", self.delete_selected, "ghost"))
        row.addStretch(1)
        row.addWidget(Button("Импорт файла…", self.import_file, "info"))
        lib.body.addLayout(row)
        self.info = Log(4)
        lib.body.addWidget(self.info)

        exp = Card("Сохранить текущие настройки", "как пресет, которым можно поделиться")
        self.box.addWidget(exp)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.cb_kind = QComboBox()
        for k, t in KIND_TITLE.items():
            self.cb_kind.addItem(t, k)
        row.addWidget(self.cb_kind)
        self.f_name = Field()
        self.f_name.setPlaceholderText("название пресета")
        row.addWidget(self.f_name, 1)
        self.f_desc = Field()
        self.f_desc.setPlaceholderText("описание (необязательно)")
        row.addWidget(self.f_desc, 2)
        row.addWidget(Button("Экспорт .osupreset…", self.export_current, "success"))
        exp.body.addLayout(row)

    # ── Библиотека ────────────────────────────────────────────────────
    def reload(self):
        self._items = [("готовый", p, None) for p in P.builtin()]
        folder = user_dir()
        if folder.is_dir():
            for f in sorted(folder.glob("*" + P.EXT)):
                try:
                    self._items.append(("мой", P.load_file(f), str(f)))
                except P.PresetError as e:
                    self._items.append(("ошибка", None, f"{f.name}: {e}"))
        self.lst.clear()
        for source, preset, extra in self._items:
            if preset is None:
                item = QListWidgetItem(f"⚠ {extra}")
                item.setFlags(Qt.ItemFlag.NoItemFlags)
            else:
                item = QListWidgetItem(f"[{KIND_TITLE[preset['kind']]}] {preset['name']}  ·  {source}")
            self.lst.addItem(item)

    def _show(self, row):
        if not (0 <= row < len(self._items)):
            return
        source, preset, extra = self._items[row]
        if preset is None:
            return self.info.set_message(extra)
        s = preset["settings"]
        self.info.set_message(
            f"{preset['name']} — {KIND_TITLE[preset['kind']]}\n{preset['description']}\n"
            f"Автор: {preset['author'] or '—'} · источник: {source}\n"
            f"Параметры: {', '.join(f'{k}={v}' for k, v in s.items() if not isinstance(v, dict))}")

    def _selected(self):
        row = self.lst.currentRow()
        if 0 <= row < len(self._items):
            return self._items[row]
        return None

    # ── Применить ─────────────────────────────────────────────────────
    def apply_selected(self):
        sel = self._selected()
        if not sel or sel[1] is None:
            return self.app.notify("Выберите пресет", "warn")
        preset = sel[1]
        target = self.app.pages[preset["kind"]]
        s = preset["settings"]
        self._kind_last = preset["kind"]
        self.history.record(self._snapshot(preset["kind"]))
        target.apply_settings(dict(s))
        self.app.switch_page(preset["kind"])
        self.app.notify(f"Пресет применён: {preset['name']}", "ok")

    # ── Отмена применения пресета ─────────────────────────────────────
    PREFS_KEY = {"cube": "cube_prefs", "humanize": "hum_prefs"}

    def _snapshot(self, kind):
        """Текущие настройки страницы в виде (тип, снимок). Снимок можно вернуть через apply_settings."""
        page = self.app.pages[kind]
        return (kind, dict(page.prefs()[self.PREFS_KEY[kind]]))

    def action_undo(self):
        prev = self.history.undo(self._snapshot(self._last_kind()) if self._last_kind() else None)
        if prev is None:
            return self.app.notify("Нечего отменять", "warn")
        kind, snap = prev
        self.app.pages[kind].apply_settings(snap)
        self.app.notify("Применение пресета отменено", "ok")

    def action_redo(self):
        nxt = self.history.redo(self._snapshot(self._last_kind()) if self._last_kind() else None)
        if nxt is None:
            return self.app.notify("Нечего повторять", "warn")
        kind, snap = nxt
        self.app.pages[kind].apply_settings(snap)
        self.app.notify("Повтор", "ok")

    def _last_kind(self):
        """Тип страницы, которую последний раз меняли пресетом (по ней и идёт отмена)."""
        return getattr(self, "_kind_last", None)

    # ── Экспорт / импорт / удаление ───────────────────────────────────
    def export_current(self):
        kind = self.cb_kind.currentData()
        name = self.f_name.text().strip()
        if not name:
            return self.app.notify("Введите название пресета", "warn")
        page = self.app.pages[kind]
        if kind == "cube":
            settings = page.prefs()["cube_prefs"]
        else:
            settings = page.prefs()["hum_prefs"]
        try:
            preset = P.make(kind, name, self.f_desc.text(), settings, author="")
        except P.PresetError as e:
            return self.app.notify(str(e), "err")
        path, _ = QFileDialog.getSaveFileName(self.app, "Сохранить пресет",
                                              _safe_name(name) + P.EXT, f"osu! пресет (*{P.EXT})")
        if not path:
            return
        if not path.endswith(P.EXT):
            path += P.EXT
        P.save_file(preset, path)
        self.app.notify(f"Пресет сохранён: {os.path.basename(path)}", "ok")

    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(self.app, "Пресет", "", f"osu! пресет (*{P.EXT})")
        if not path:
            return
        try:
            preset = P.load_file(path)
        except P.PresetError as e:
            return QMessageBox.warning(self.app, "Импорт пресета", str(e))
        folder = user_dir()
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / (_safe_name(preset["name"]) + P.EXT)
        n = 2
        while dest.exists():
            dest = folder / f"{_safe_name(preset['name'])} ({n}){P.EXT}"
            n += 1
        P.save_file(preset, dest)
        self.reload()
        self.app.notify(f"Пресет добавлен: {preset['name']}", "ok")

    def delete_selected(self):
        sel = self._selected()
        if not sel or sel[0] != "мой":
            return self.app.notify("Удалять можно только свои пресеты", "warn")
        if QMessageBox.question(self.app, "Удалить пресет?", f"Удалить файл?\n{sel[2]}") != QMessageBox.StandardButton.Yes:
            return
        os.remove(sel[2])
        self.reload()
        self.app.notify("Пресет удалён", "ok")

    def prefs(self):
        return {}
