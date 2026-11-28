# -*- coding: utf-8 -*-
"""Страница «Рейт-правила»: упрощённые критерии osu! и проверка карты по ним."""
import os

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QListWidget, QListWidgetItem

from ...config import D_IN
from ...core.io import read_text
from ...core.rules import FULL_URL, RULES, SOURCE_URL, check_rules, summary
from ..widgets import Card, Field, Button, Log, page_header, caption, scroll_page
from ...core.report import to_markdown
from ...core.recent import remember
from ...config import D_WIP
from ..theme import TEXT_3

BADGE = {"ok": "✓", "warn": "!", "err": "✗", "manual": "○", "auto_na": "–"}
TAG = {"ok": "ok", "warn": "warn", "err": "err", "manual": "dim", "auto_na": "dim"}


class Page:
    def __init__(self, app):
        self.app = app
        self.view, self.box = scroll_page()
        self._results = []
        self._build()

    def _build(self):
        page_header(self.box, "Рейт-правила",
                    "Упрощённые критерии osu! ranking. Авто-проверки — приближённые, полный список смотрите по ссылке.")

        file_card = Card("Карта для проверки", ".osu из папки 3_wip или любая другая")
        self.box.addWidget(file_card)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.f_path = Field()
        row.addWidget(self.f_path, 1)
        row.addWidget(Button("Обзор", self.pick, "ghost"))
        row.addWidget(Button("Проверить", self.run, "primary"))
        row.addWidget(Button("Полные критерии", lambda: QDesktopServices.openUrl(QUrl(FULL_URL)), "info"))
        row.addWidget(Button("Экспорт .md", self.export_md, "ghost"))
        file_card.body.addLayout(row)

        body = QHBoxLayout()
        body.setSpacing(16)
        self.box.addLayout(body, 1)

        res = Card("Результат", "✓ ок · ! предупреждение · ✗ ошибка · ○ проверить вручную")
        body.addWidget(res, 1)
        self.log = Log(14)
        res.body.addWidget(self.log, 1)

        rules_card = Card("Все правила", "двойной клик — открыть источник")
        rules_card.setFixedWidth(400)
        body.addWidget(rules_card)
        self.rules_list = QListWidget()
        self.rules_list.setMinimumHeight(300)
        for rid, text, mode in RULES:
            label = ("авто · " if mode == "auto" else "вручную · ") + text
            item = QListWidgetItem(label)
            item.setToolTip(text)
            self.rules_list.addItem(item)
        self.rules_list.itemDoubleClicked.connect(lambda *_: QDesktopServices.openUrl(QUrl(SOURCE_URL)))
        rules_card.body.addWidget(self.rules_list, 1)
        rules_card.body.addWidget(caption("Источник: упрощённые критерии osu! wiki. Текст может обновляться.", TEXT_3, 8))

    def export_md(self):
        if not self._results:
            return self.app.notify("Сначала запустите проверку", "warn")
        level = {"ok": "ok", "warn": "warn", "err": "err", "manual": "manual", "auto_na": "info"}
        items = [(level.get(r["status"], "info"), r["text"] + (f" — {r['detail']}" if r["detail"] else ""))
                 for r in self._results]
        stem = os.path.splitext(os.path.basename(self._path))[0]
        os.makedirs(str(D_WIP), exist_ok=True)
        dest = os.path.join(str(D_WIP), f"{stem}_rules.md")
        with open(dest, "w", encoding="utf-8") as f:
            f.write(to_markdown("Рейт-правила: проверка карты", items, source=os.path.basename(self._path)))
        self.app.notify(f"Отчёт сохранён: {os.path.basename(dest)}", "ok")

    def pick(self):
        p, _ = QFileDialog.getOpenFileName(self.app, "Карта", str(D_IN), "osu! (*.osu)")
        if p:
            self.f_path.setText(p)

    def run(self):
        path = self.f_path.text().strip()
        if not os.path.isfile(path):
            return self.app.notify("Выберите файл .osu", "warn")
        if not path.lower().endswith(".osu"):
            return self.app.notify("Проверка работает с .osu (распакуйте .osz)", "warn")
        self._results = check_rules(read_text(path))
        self._path = path
        remember(path)
        self.log.clear()
        for r in self._results:
            detail = f" — {r['detail']}" if r["detail"] else ""
            self.log.add(f"{BADGE.get(r['status'], '?')} {r['text']}{detail}", TAG.get(r["status"]))
        overall = summary(self._results)
        msg = {"ok": "Авто-проверки пройдены", "warn": "Есть предупреждения", "err": "Есть ошибки"}[overall]
        self.app.notify(msg, overall)

    def prefs(self):
        return {}
