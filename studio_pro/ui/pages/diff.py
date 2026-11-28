# -*- coding: utf-8 -*-
"""Страница «Сравнение карт»: что изменилось между двумя .osu."""
import os

from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QTreeWidget, QTreeWidgetItem

from ...config import D_IN
from ...core.diff import diff_osu
from ...core.io import read_text
from ...core.parser import fmt_t
from ..widgets import Card, Field, Button, Log, page_header, caption, scroll_page


class Page:
    def __init__(self, app):
        self.app = app
        self.view, self.box = scroll_page()
        self._build()

    def _build(self):
        page_header(self.box, "Сравнение карт",
                    "Сравнивает объекты по порядку: время, x, y и тип. Удобно после правок и хуманизации.")
        files = Card("Файлы", "старая версия и новая")
        self.box.addWidget(files)
        self.f_a = self._row(files, "Было (старая версия)")
        self.f_b = self._row(files, "Стало (новая версия)")
        btn = QHBoxLayout()
        btn.addStretch(1)
        btn.addWidget(Button("Сравнить", self.run, "primary"))
        files.body.addLayout(btn)

        res = Card("Итог")
        self.box.addWidget(res)
        self.summary = Log(4)
        res.body.addWidget(self.summary)

        det = Card("Изменения", "первые 500 строк")
        self.box.addWidget(det, 1)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(5)
        self.tree.setHeaderLabels(["№", "Время", "Поле", "Было", "Стало"])
        self.tree.setMinimumHeight(260)
        self.tree.setColumnWidth(0, 60)
        self.tree.setColumnWidth(1, 110)
        det.body.addWidget(self.tree)

    def _row(self, card, label):
        card.body.addWidget(caption(label))
        row = QHBoxLayout()
        row.setSpacing(10)
        f = Field()
        row.addWidget(f, 1)
        row.addWidget(Button("Обзор", lambda: self._pick(f), "ghost"))
        card.body.addLayout(row)
        return f

    def _pick(self, field):
        p, _ = QFileDialog.getOpenFileName(self.app, "Карта", str(D_IN), "osu! (*.osu)")
        if p:
            field.setText(p)

    def run(self):
        a, b = self.f_a.text().strip(), self.f_b.text().strip()
        if not (os.path.isfile(a) and os.path.isfile(b)):
            return self.app.notify("Выберите оба файла .osu", "warn")
        d = diff_osu(read_text(a), read_text(b))
        self.summary.set_message(
            f"Объектов: было {d['a_count']}, стало {d['b_count']}\n"
            f"Добавлено: {d['added']} · удалено: {d['removed']} · изменено полей: {len(d['changes'])}")
        self.tree.clear()
        for c in d["changes"][:500]:
            QTreeWidgetItem(self.tree, [str(c["index"]), fmt_t(c["t"]), c["field"], str(c["a"]), str(c["b"])])
        if not d["changes"] and not d["added"] and not d["removed"]:
            self.app.notify("Карты одинаковые по объектам", "ok")
        else:
            self.app.notify(f"Изменений: {len(d['changes'])}", "warn")

    def prefs(self):
        return {}
