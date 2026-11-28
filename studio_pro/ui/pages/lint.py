# -*- coding: utf-8 -*-
import os
import re

from PySide6.QtWidgets import QComboBox, QFileDialog, QHBoxLayout

from ...core.io import get_val, read_text
from ...core.lint import lint_osu
from ...core.checklist import ranking_checklist
from ...core.grid_align import align_map
from ...core.edit_journal import read as journal_read, record as journal_record, to_markdown as journal_markdown
from ...core.format_check import check_format
from ...core.level_hints import hint
from ...core.plugin_sdk import objects
from ..timeline_map import TimelineMap
from ...core.playability import DEFAULT_LEVEL, LEVELS
from ..widgets import Card, Field, Button, Log, page_header, scroll_page
from ...utils.fs import open_dir
from ...core.recent import remember
from ...core.report import to_markdown
from ...config import D_WIP

ERR_WORDS = ("ошиб", "error", "критич", "нельзя", "invalid")
WARN_WORDS = ("warn", "предупр", "внимание", "подозр", "слишком", "мало", "много")


def _tag_for(line):
    low = line.lower()
    if any(w in low for w in ERR_WORDS):
        return "err"
    if any(w in low for w in WARN_WORDS):
        return "warn"
    return None


class Page:
    def __init__(self, app):
        self.app = app
        self.view, self.box = scroll_page()
        self._build()

    def _build(self):
        page_header(self.box, "Линтер", "Проверка .osu на типичные ошибки мэппинга")
        card = Card("Файл", "пусто — возьмётся первый дифф из сборщика")
        self.box.addWidget(card)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.l_path = Field()
        row.addWidget(self.l_path, 1)
        self.cb_level = QComboBox()
        for key, crit in LEVELS.items():
            self.cb_level.addItem(crit["title"], key)
        self.cb_level.setCurrentIndex(list(LEVELS).index(DEFAULT_LEVEL))
        row.addWidget(self.cb_level)
        row.addWidget(Button("Обзор", self.pick, "ghost"))
        row.addWidget(Button("Проверить", self.run_lint, "primary"))
        row.addWidget(Button("Папка", self.open_folder, "ghost"))
        row.addWidget(Button("Экспорт .md", self.export_md, "info"))
        row.addWidget(Button("Полный отчёт .md", self.export_full, "success"))
        row.addWidget(Button("Выровнять по сетке", self.align_grid, "info"))
        row.addWidget(Button("Журнал правок", self.show_journal, "ghost"))
        card.body.addLayout(row)
        self.l_log = Log(15)
        self.box.addWidget(self.l_log, 1)
        self.tmap = TimelineMap()
        self.box.addWidget(self.tmap)

    def open_folder(self):
        p = self.l_path.text().strip()
        if p and os.path.isfile(p):
            open_dir(os.path.dirname(p))
        else:
            self.app.notify("Сначала выберите файл", "warn")

    def _on_issue_clicked(self, t, msg):
        """Клик по красной отметке на полосе: показываем замечание и его время."""
        self.app.notify(f"{t // 60000}:{(t // 1000) % 60:02d}  {msg}", "warn")
        self.l_log.add(f"→ {t // 60000}:{(t // 1000) % 60:02d}  {msg}", "info")

    def _map_name(self):
        path = self.l_path.text().strip() or (self.app.build_files[0] if self.app.build_files else "")
        return os.path.splitext(os.path.basename(path))[0] if path else ""

    def show_journal(self):
        name = self._map_name()
        if not name:
            return self.app.notify("Выберите файл карты", "warn")
        self.l_log.clear()
        for line in journal_markdown(name, journal_read(name)).splitlines():
            if line.strip():
                self.l_log.add(line, "info")

    def align_grid(self):
        """Ноты, которые немного уехали от сетки (до 8 мс), встают на деление. Пишется новый файл, оригинал не трогается."""
        path = self.l_path.text().strip() or (self.app.build_files[0] if self.app.build_files else "")
        if not os.path.isfile(path) or not path.lower().endswith(".osu"):
            return self.app.notify("Выберите файл .osu", "warn")
        try:
            new_text, moved = align_map(read_text(path))
        except ValueError as e:
            return self.app.notify(str(e), "err")
        if moved == 0:
            return self.app.notify("Все ноты уже на сетке, менять нечего", "ok")
        stem = os.path.splitext(os.path.basename(path))[0]
        os.makedirs(str(D_WIP), exist_ok=True)
        dest = os.path.join(str(D_WIP), f"{stem}_aligned.osu")
        with open(dest, "w", encoding="utf-8", newline="") as f:
            f.write(new_text)
        journal_record(stem, "выравнивание по сетке", f"сдвинуто нот: {moved}")
        self.app.notify(f"Выровнено нот: {moved}. Файл: {os.path.basename(dest)}", "ok")

    def export_full(self):
        """Один файл: линтер, рейт-правила и чек-лист публикации. Нужен файл .osu."""
        from ...core.publish_check import checklist_to_report_items, publish_checklist
        from ...core.report import combined_markdown
        path = self.l_path.text().strip() or (self.app.build_files[0] if self.app.build_files else "")
        if not os.path.isfile(path) or not path.lower().endswith(".osu"):
            return self.app.notify("Выберите файл .osu для полного отчёта", "warn")
        text = read_text(path)
        level = self.cb_level.currentData()
        lint_items = [(line[1:line.index("]")].lower().replace("ошибка", "err").replace("внимание", "warn")
                       .replace("инфо", "info"), line[line.index("]") + 2:])
                      for line in lint_osu(text) if line.startswith("[")]
        check_items = [(i["level"], i["msg"]) for i in ranking_checklist(text, level)]
        rules_page = self.app.pages.get("rules")
        rules = getattr(rules_page, "_results", None) or []
        rule_items = [({"ok": "ok", "warn": "warn", "err": "err", "manual": "manual"}.get(r["status"], "info"),
                       r["text"] + (f" — {r['detail']}" if r["detail"] else "")) for r in rules]
        publish = checklist_to_report_items(publish_checklist(text, os.path.isfile(
            os.path.join(os.path.dirname(path), get_val(text, "AudioFilename") or "")), level))
        md = combined_markdown("Полный отчёт по карте", [
            ("Файл и валидность", lint_items),
            ("Играбельность (" + LEVELS[level]["title"] + ")", check_items),
            ("Рейт-правила", rule_items),
            ("Чек-лист перед публикацией", publish),
        ], source=os.path.basename(path))
        stem = os.path.splitext(os.path.basename(path))[0]
        os.makedirs(str(D_WIP), exist_ok=True)
        dest = os.path.join(str(D_WIP), f"{stem}_full_report.md")
        with open(dest, "w", encoding="utf-8") as f:
            f.write(md)
        self.app.notify(f"Полный отчёт сохранён: {os.path.basename(dest)}", "ok")

    def export_md(self):
        items = getattr(self, "_last", None)
        if not items:
            return self.app.notify("Сначала запустите проверку", "warn")
        stem = os.path.splitext(os.path.basename(self._last_path))[0]
        dest = os.path.join(str(D_WIP), f"{stem}_lint.md")
        os.makedirs(str(D_WIP), exist_ok=True)
        with open(dest, "w", encoding="utf-8") as f:
            f.write(to_markdown("Отчёт линтера", items, source=os.path.basename(self._last_path)))
        self.app.notify(f"Отчёт сохранён: {os.path.basename(dest)}", "ok")

    def pick(self):
        p, _ = QFileDialog.getOpenFileName(self.app, "Файл карты", "", "osu! (*.osu)")
        if p:
            self.l_path.setText(p)

    def run_lint(self):
        p = self.l_path.text().strip() or (self.app.build_files[0] if self.app.build_files else "")
        if not os.path.isfile(p):
            return self.app.notify("Нет файла для проверки", "warn")
        text = read_text(p)
        lines = lint_osu(text)
        audio = re.search(r"^AudioFilename:\s*(.+)$", text, re.M)
        if audio and not os.path.isfile(os.path.join(os.path.dirname(p), audio.group(1).strip())):
            lines.append("[ВНИМАНИЕ] Аудиофайл '%s' не найден рядом с картой" % audio.group(1).strip())
        level = self.cb_level.currentData()
        check = ranking_checklist(text, level)
        self.l_log.clear()
        self.l_log.add(LEVELS[level]["hint"], "info")
        self.l_log.add(hint(text, level), "info")
        note_times = [o["t"] for o in objects(text)]
        issue_items = [(i["t"], i["msg"]) for i in check if i.get("level") in ("warn", "err") and i.get("t") is not None]
        self.tmap.set_data(note_times, issue_items)
        self.tmap.issue_clicked.connect(self._on_issue_clicked)
        for level, line, msg in check_format(text):
            self.l_log.add(f"[{'ОШИБКА' if level == 'err' else 'ВНИМАНИЕ'}] формат, строка {line}: {msg}",
                           "err" if level == "err" else "info")
        if not lines and not check:
            self.l_log.add("✓ Проблем не найдено", "ok")
            self.app.notify("Проверка пройдена", "ok")
            return
        for line in lines:
            self.l_log.add(line, _tag_for(line))
        if check:
            self.l_log.add("")
            self.l_log.add("Чеклист модерации (эвристики, не официальные правила ranking criteria):", "info")
            for item in check:
                self.l_log.add(item["msg"], "err" if item["level"] == "err" else "warn")
        total = len(lines) + len(check)
        community = self.app.pages.get("community")
        if community is not None:
            community.send_check_stats(check)
        self._last = [("warn", x) for x in lines] + [(i["level"], i["msg"]) for i in check]
        self._last_path = p
        remember(p)
        self.app.notify(f"Найдено замечаний: {total}", "warn")

    def prefs(self):
        return {}
