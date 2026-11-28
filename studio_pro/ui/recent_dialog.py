# -*- coding: utf-8 -*-
"""Окно «История»: все недавние файлы с датой и поиском. Двойной клик открывает файл."""
import os

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout

from ..core import recent as R
from .widgets import Button, caption


class RecentDialog(QDialog):
    def __init__(self, entries, open_fn, parent=None):
        super().__init__(parent)
        self.setWindowTitle("История")
        self.resize(640, 460)
        self._entries = list(entries)
        self._open = open_fn
        lay = QVBoxLayout(self)
        self.search = QLineEdit()
        self.search.setPlaceholderText("поиск по имени или пути")
        self.search.textChanged.connect(self._refill)
        lay.addWidget(self.search)
        self.lst = QListWidget()
        self.lst.itemDoubleClicked.connect(self._open_current)
        lay.addWidget(self.lst, 1)
        row = QHBoxLayout()
        row.addWidget(caption("Двойной клик — открыть. Файлы, которых нет на диске, помечены.", size=9))
        row.addStretch(1)
        row.addWidget(Button("Закрыть", self.accept, "ghost"))
        lay.addLayout(row)
        self._refill("")

    def _refill(self, query):
        self.lst.clear()
        self._shown = R.search(self._entries, query)
        for e in self._shown:
            mark = "" if os.path.isfile(e["path"]) else "  [нет на диске]"
            QListWidgetItem(f"{R.format_date(e['opened'])}   {os.path.basename(e['path'])}{mark}", self.lst)

    def visible_paths(self):
        return [e["path"] for e in self._shown]

    def _open_current(self, item):
        row = self.lst.row(item)
        if 0 <= row < len(self._shown):
            path = self._shown[row]["path"]
            if os.path.isfile(path):
                self._open(path)
                self.accept()
