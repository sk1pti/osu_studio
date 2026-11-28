# -*- coding: utf-8 -*-
"""Страница «Плагины»: включение своих проверок и преобразований."""
import os

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QListWidget, QListWidgetItem, QMessageBox

from ...config import D_IN, D_WIP, DATA_ROOT, load_settings, save_settings
from ...core import plugins as P
from ...core.io import read_text, write_text
from ...utils.fs import open_dir
from ..widgets import Card, Field, Button, Log, page_header, scroll_page

GUIDE_URL = "https://github.com/sk1pti/osu_studio/blob/main/PLUGINS.md"
BADGE = {"ok": "✓", "warn": "!", "err": "✗"}
TAG = {"ok": "ok", "warn": "warn", "err": "err"}


def plugins_folder():
    return DATA_ROOT / "plugins"


class Page:
    def __init__(self, app):
        self.app = app
        self.view, self.box = scroll_page()
        self._infos = []
        self._modules = []
        self._build()
        P.write_examples(plugins_folder())
        self.reload()

    def _build(self):
        page_header(self.box, "Плагины",
                    "Свои проверки и преобразования карт. Плагин — обычный .py-файл в папке plugins.")

        top = Card("Установленные плагины", "отметьте, чтобы включить")
        self.box.addWidget(top)
        self.lst = QListWidget()
        self.lst.setMinimumHeight(180)
        self.lst.itemChanged.connect(self._on_toggled)
        self.lst.currentRowChanged.connect(self._show_info)
        top.body.addWidget(self.lst)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(Button("Обновить список", self.reload, "ghost"))
        row.addWidget(Button("Открыть папку плагинов", lambda: open_dir(str(plugins_folder())), "ghost"))
        row.addWidget(Button("Гайд: как писать плагины", lambda: QDesktopServices.openUrl(QUrl(GUIDE_URL)), "info"))
        row.addStretch(1)
        top.body.addLayout(row)
        self.info = Log(4)
        top.body.addWidget(self.info)

        check = Card("Проверка карты плагинами", "применяются только включённые")
        self.box.addWidget(check)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.f_path = Field()
        row.addWidget(self.f_path, 1)
        row.addWidget(Button("Обзор", self.pick, "ghost"))
        row.addWidget(Button("Проверить", self.run_lint, "primary"))
        row.addWidget(Button("Применить трансформации", self.run_transform, "success"))
        check.body.addLayout(row)
        self.log = Log(10)
        check.body.addWidget(self.log)

    # ── Список ────────────────────────────────────────────────────────
    def reload(self):
        s = load_settings()
        trusted = s.get("plugins_trusted") or {}
        enabled = set(s.get("plugins_enabled") or [])
        self._infos = P.discover(plugins_folder(), trusted, enabled)
        self._modules = []
        self.lst.blockSignals(True)
        self.lst.clear()
        for info in self._infos:
            head, desc = P.describe(info)
            item = QListWidgetItem(f"{head}\n{desc}")
            item.setToolTip(f"Файл: {info.file}\nAPI: {info.api or '—'}\nSHA-256: {info.sha256[:16]}…")
            flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            if not info.error:
                flags |= Qt.ItemFlag.ItemIsUserCheckable
            item.setFlags(flags)
            item.setCheckState(Qt.CheckState.Checked if info.enabled else Qt.CheckState.Unchecked)
            self.lst.addItem(item)
        self.lst.blockSignals(False)
        self._load_enabled()
        self.app.notify(f"Плагинов найдено: {len(self._infos)}, включено: {len(self._modules)}", "info")

    def _load_enabled(self):
        self._modules = []
        for info in self._infos:
            if not info.enabled:
                continue
            try:
                self._modules.append((info.name, P.load_module(info)))
            except Exception as e:  # noqa: BLE001
                info.enabled = False
                self.info.add(f"{info.name}: не загружен — {e}", "err")
                self._set_check(info.file, False)

    def _set_check(self, file, on):
        for i, info in enumerate(self._infos):
            if info.file == file:
                self.lst.blockSignals(True)
                self.lst.item(i).setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
                self.lst.blockSignals(False)

    def _on_toggled(self, item):
        row = self.lst.row(item)
        info = self._infos[row]
        want = item.checkState() == Qt.CheckState.Checked
        if want and not info.trusted:
            ans = QMessageBox.warning(
                self.app, "Включить плагин?",
                f"«{info.name}» выполняет Python-код с полным доступом к вашему компьютеру и файлам.\n\n"
                f"Файл: {info.file}\nАвтор: {info.author}\n\n"
                "Включайте только плагины, которые вы сами написали или которым доверяете полностью.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if ans != QMessageBox.StandardButton.Yes:
                self._set_check(info.file, False)
                return
            s = load_settings()
            trusted = s.get("plugins_trusted") or {}
            trusted[info.stem] = info.sha256
            s["plugins_trusted"] = trusted
            save_settings(s)
        s = load_settings()
        enabled = set(s.get("plugins_enabled") or [])
        (enabled.add if want else enabled.discard)(info.stem)
        s["plugins_enabled"] = sorted(enabled)
        save_settings(s)
        self.reload()

    def _show_info(self, row):
        if not (0 <= row < len(self._infos)):
            return
        i = self._infos[row]
        if i.error:
            self.info.set_message(f"{i.file}\nОшибка: {i.error}")
            return
        kinds = " + ".join(k for k, v in (("lint", i.has_lint), ("transform", i.has_transform)) if v)
        self.info.set_message(f"{i.name} · v{i.version} · {i.author}\n{i.description}\nФункции: {kinds}\n"
                              f"Файл: {i.file}\nПодтверждён: {'да' if i.trusted else 'нет'} · "
                              f"включён: {'да' if i.enabled else 'нет'}")

    # ── Карта ─────────────────────────────────────────────────────────
    def pick(self):
        p, _ = QFileDialog.getOpenFileName(self.app, "Карта", str(D_IN), "osu! (*.osu)")
        if p:
            self.f_path.setText(p)

    def _load_text(self):
        path = self.f_path.text().strip()
        if not os.path.isfile(path) or not path.lower().endswith(".osu"):
            self.app.notify("Выберите файл .osu", "warn")
            return None, None
        return path, read_text(path)

    def run_lint(self):
        path, text = self._load_text()
        if path is None:
            return
        if not self._modules:
            return self.app.notify("Нет включённых плагинов", "warn")
        results = P.run_lint(self._modules, text)
        self.log.clear()
        if not results:
            self.log.add("Плагины не нашли замечаний", "ok")
        for r in results:
            self.log.add(f"{BADGE.get(r['level'], '?')} {r['msg']}", TAG.get(r["level"]))
        self.app.notify(f"Замечаний от плагинов: {len(results)}", "warn" if results else "ok")

    def run_transform(self):
        path, text = self._load_text()
        if path is None:
            return
        if not self._modules:
            return self.app.notify("Нет включённых плагинов", "warn")
        new_text, applied, errors = P.run_transform(self._modules, text)
        self.log.clear()
        for e in errors:
            self.log.add(f"✗ {e}", "err")
        if not applied:
            self.log.add("Трансформации не применились — файл не записан", "warn")
            return self.app.notify("Ничего не применено", "warn")
        dest = os.path.join(str(D_WIP), os.path.basename(path)[:-4] + "_plugins.osu")
        os.makedirs(str(D_WIP), exist_ok=True)
        write_text(dest, new_text)
        self.log.add(f"✓ Применено: {', '.join(applied)}", "ok")
        self.log.add(f"Сохранено: {dest}", "info")
        self.app.notify(f"Сохранено: {os.path.basename(dest)}", "ok")

    def prefs(self):
        return {}
