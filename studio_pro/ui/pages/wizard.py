# -*- coding: utf-8 -*-
"""Мастер «Карта → Настройка → Сборка → Итог». Не дублирует логику: вызывает действия вкладки «Лазер»."""
import os

from ...config import load_settings, update_setting
from PySide6.QtWidgets import QHBoxLayout, QLabel, QStackedWidget, QVBoxLayout, QWidget

from ..theme import TEXT_2, font
from ... import i18n
from ...core.modes import MODES, normalize_mode, recommended_steps
from ..widgets import Button, Card, Field, page_header, scroll_page

STEPS = ["Карта", "Настройка", "Сборка", "Итог"]


class Page:
    def __init__(self, app):
        self.app = app
        self.view, self.box = scroll_page()
        self.step = 0
        self._ready = False
        self._build()
        self._show(0)

    def _lazer(self):
        return self.app.pages["lazer"]

    def _build(self):
        page_header(self.box, "Мастер", "Один путь: карта → настройка → .osz → карточка итогов.")
        self.bar = QLabel()
        self.bar.setFont(font(10, True))
        self.bar.setStyleSheet(f"color: {TEXT_2};")
        self.box.addWidget(self.bar)
        self.stack = QStackedWidget()
        self.box.addWidget(self.stack, 1)
        self.stack.addWidget(self._step_card(
            "1. Выберите карту",
            "Укажите .osu из извлечённых файлов или любой свой. Аудио для Rate берётся из вкладки «Лазер».",
            [Field()], None))
        self.stack.addWidget(self._step_card(
            "2. Настройте",
            "Откройте карту в нужном разделе. Проверка и хуманизация — по вашему решению.",
            [], [("Хуманизатор", lambda: self._lazer().send("humanize")),
                 ("Линтер", lambda: self._lazer().send("lint")),
                 ("Лвл-Куб", lambda: self._lazer().send("cube"))]))
        self.stack.addWidget(self._step_card(
            "3. Соберите .osz",
            "Карта добавится в сборщик. Метаданные и названия дифов задаются там.",
            [], [("В сборщик", lambda: self._lazer().send("build"))]))
        self.stack.addWidget(self._step_card(
            "4. Итог",
            "Сделайте карточку итогов: PNG сохранится, копирование — в буфер.",
            [], [("Сделать карточку", self._make_card),
                 ("Копировать PNG", lambda: self._lazer().copy_card())]))
        nav = QHBoxLayout()
        nav.setSpacing(10)
        self.btn_back = Button("Назад", self.back, "ghost")
        self.btn_next = Button("Дальше", self.next, "primary")
        nav.addWidget(self.btn_back)
        nav.addStretch(1)
        nav.addWidget(self.btn_next)
        self.box.addLayout(nav)

    def _step_card(self, title, text, fields, actions):
        card = Card(title, text)
        for f in fields:
            card.body.addWidget(f)
        if actions:
            row = QHBoxLayout()
            row.setSpacing(10)
            for label, fn in actions:
                row.addWidget(Button(label, fn, "ghost"))
            row.addStretch(1)
            card.body.addLayout(row)
        holder = QWidget()
        lay = QVBoxLayout(holder)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(card)
        lay.addStretch(1)
        return holder

    def _make_card(self):
        self._lazer().f_name.setText(self._lazer().f_name.text() or "Сессия")
        self._lazer().make_card()

    def restore_after_build(self):
        """Вызывается главным окном, когда все страницы созданы: сам мастер не может читать их в конструкторе."""
        self._ready = True
        self._restore()

    def _restore(self):
        """Возвращает последний шаг и карту, если они сохранялись и карта ещё существует."""
        saved = load_settings().get("wizard_state") or {}
        path = saved.get("map", "")
        step = int(saved.get("step", 0) or 0)
        if path and os.path.isfile(path):
            lazer = self._lazer()
            if not lazer.f_map.text().strip():
                lazer.f_map.setText(path)
        if 0 <= step < len(STEPS):
            self._show(step if path and os.path.isfile(path) else 0)

    def _save(self):
        if not self._ready:      # до сборки главного окна чужих страниц ещё нет
            return
        map_path = self._lazer().f_map.text().strip()
        update_setting("wizard_state", {"step": self.step, "map": map_path})

    def _show(self, idx):
        self.step = idx
        self.stack.setCurrentIndex(idx)
        self.bar.setText("   ·   ".join(f"[{i + 1}] {name}" if i == idx else f"{i + 1} {name}"
                                        for i, name in enumerate(STEPS)))
        mode = normalize_mode(load_settings().get("studio_mode"))
        steps = recommended_steps(mode)
        self.bar.setText(self.bar.text() + f"   ·   режим: {i18n.t(MODES[mode]['title_key'])}"
                         f"   ·   рекомендуем: {steps[min(idx, len(steps) - 1)]}")
        self.btn_back.setEnabled(idx > 0)
        self.btn_next.setEnabled(idx < len(STEPS) - 1)
        self._save()

    def back(self):
        self._show(max(0, self.step - 1))

    def next(self):
        if self.step == 0:
            path = self._lazer().f_map.text().strip()
            if not os.path.isfile(path):
                return self.app.notify("Сначала выберите существующий .osu на вкладке «Лазер» (поле «Дальше с картой»)", "warn")
        self._show(min(len(STEPS) - 1, self.step + 1))

    def prefs(self):
        return {}
