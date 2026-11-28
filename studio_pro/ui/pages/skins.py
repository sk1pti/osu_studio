# -*- coding: utf-8 -*-
"""Страница «Скины»: локальный каталог .osk, превью без распаковки, импорт и обновления из папки входящих."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QListWidget, QListWidgetItem, QWidget

from ...config import DATA_ROOT
from ...core import skins as S
from ..theme import TEXT_2
from ..widgets import Button, Card, Log, caption, page_header, scroll_page


def _library():
    return S.SkinLibrary(DATA_ROOT / "skins_library")


class SkinPreview(QWidget):
    """Превью скина: фон, кружок с оверлеем, курсор и цвета комбо. Рисуется из картинок архива."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(260)
        self._img = {}
        self._combo = []

    def set_parts(self, parts):
        self._img = {}
        for key in ("background", "hitcircle", "overlay", "cursor"):
            data = parts.get(key)
            if data:
                img = QImage.fromData(data)
                if not img.isNull():
                    self._img[key] = img
        self._combo = parts.get("combo") or []
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        bg = self._img.get("background")
        if bg is not None:
            scaled = QPixmap.fromImage(bg).scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                                  Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap((w - scaled.width()) // 2, (h - scaled.height()) // 2, scaled)
        else:
            p.fillRect(self.rect(), QColor("#11141c"))
        cx, cy = w * 0.4, h * 0.5
        size = min(w, h) * 0.42
        circle = self._img.get("hitcircle")
        if circle is not None:
            p.drawPixmap(QRectF(cx - size / 2, cy - size / 2, size, size).toRect(), QPixmap.fromImage(circle))
        over = self._img.get("overlay")
        if over is not None:
            p.drawPixmap(QRectF(cx - size / 2, cy - size / 2, size, size).toRect(), QPixmap.fromImage(over))
        cur = self._img.get("cursor")
        if cur is not None:
            cs = size * 0.45
            p.drawPixmap(QRectF(w * 0.72, h * 0.32, cs, cs).toRect(), QPixmap.fromImage(cur))
        x = 12
        for r, g, b in self._combo[:6]:
            p.fillRect(QRectF(x, h - 26, 22, 14), QColor(r, g, b))
            x += 28
        p.end()


class Page:
    def __init__(self, app):
        self.app = app
        self.view, self.box = scroll_page()
        self.library = _library()
        self._build()
        self.refresh()

    def _build(self):
        page_header(self.box, "Скины", "Локальная коллекция скинов osu! (.osk). Превью показывает скин без установки.")
        left = Card("Коллекция", "обновления: положите новую версию в папку «входящие»")
        self.box.addWidget(left)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(Button("Импорт .osk…", self.import_skin, "primary"))
        row.addWidget(Button("Проверить входящие", self.scan_inbox, "info"))
        row.addWidget(Button("Папка входящих", self.open_inbox, "ghost"))
        row.addWidget(Button("Удалить", self.remove_selected, "ghost"))
        row.addStretch(1)
        left.body.addLayout(row)
        self.lst = QListWidget()
        self.lst.setMinimumHeight(180)
        self.lst.currentRowChanged.connect(self.show_selected)
        left.body.addWidget(self.lst)

        prev = Card("Превью", "фон, кружок, курсор и цвета комбо из архива")
        self.box.addWidget(prev)
        self.preview = SkinPreview()
        prev.body.addWidget(self.preview)
        self.info = caption("", TEXT_2, 9)
        prev.body.addWidget(self.info)
        self.log = Log(4)
        self.box.addWidget(self.log)

    def _entries(self):
        return self.library.list()

    def refresh(self):
        self.lst.blockSignals(True)
        self.lst.clear()
        for e in self._entries():
            QListWidgetItem(f"{e['name']}  ·  {e['author'] or 'автор не указан'}  ·  v{e['version'] or '?'}", self.lst)
        self.lst.blockSignals(False)
        if self.lst.count():
            self.lst.setCurrentRow(0)
        else:
            self.preview.set_parts({})
            self.info.setText("Коллекция пуста. Импортируйте .osk или положите файлы во «входящие».")

    def _selected(self):
        row = self.lst.currentRow()
        entries = self._entries()
        return entries[row] if 0 <= row < len(entries) else None

    def show_selected(self, row):
        e = self._selected()
        if e is None:
            return
        path = self.library.archive_path(e["id"])
        try:
            parts = S.preview_parts(path, e["name"])
        except (ValueError, OSError) as err:
            self.log.add(f"не открылся скин: {err}", "err")
            return
        self.preview.set_parts(parts)
        self.info.setText(f"{e['name']} · автор: {e['author'] or '—'} · версия: {e['version'] or '—'} · "
                          f"файлов в архиве: {e['files']} · цветов комбо: {len(parts['combo'])}")

    def import_skin(self):
        path, _ = QFileDialog.getOpenFileName(self.app, "Скин osu!", "", "Скин osu! (*.osk)")
        if path:
            self._do_import(path)

    def _do_import(self, path):
        try:
            status, rec = self.library.add(path)
        except (ValueError, OSError) as err:
            self.log.add(str(err), "err")
            return self.app.notify(f"Не импортирован: {err}", "err")
        text = {"added": "добавлен", "updated": "обновлён до новой версии",
                "same": "уже есть такой же", "older": "в коллекции версия новее — оставлена она"}[status]
        self.log.add(f"{rec['name']}: {text}", "ok" if status in ("added", "updated") else "info")
        self.refresh()
        self.app.notify(f"{rec['name']}: {text}", "ok")

    def scan_inbox(self):
        results = self.library.scan_inbox()
        if not results:
            return self.app.notify("Во «входящих» нет .osk файлов", "info")
        for name, status in results:
            self.log.add(f"{name}: {status}", "err" if status.startswith("ошибка") else "info")
        self.refresh()

    def open_inbox(self):
        from ...utils.fs import open_dir
        open_dir(str(self.library.inbox))

    def remove_selected(self):
        e = self._selected()
        if e is None:
            return self.app.notify("Выберите скин", "warn")
        if self.library.remove(e["id"]):
            self.log.add(f"удалён: {e['name']}", "info")
            self.refresh()

    def prefs(self):
        return {}
