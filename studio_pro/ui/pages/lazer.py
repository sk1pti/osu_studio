# -*- coding: utf-8 -*-
"""Вкладка «Лазер»: извлечение своих файлов из lazer, Rate, нарезка, экспорт .osz и карточка итогов."""
import os

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel

from ...config import DATA_ROOT
from ...core import edit_journal as J
from ...core.audio_tools import clip_audio, ffmpeg_path, rate_audio
from ...core.lazer import default_lazer_dir
from ...core.lazer_extract import extract_media
from ...core.session_card import build_card
from ..theme import TEXT_2
from ..widgets import Button, Card, Field, Log, caption, page_header, scroll_page
from ..worker import Job
from ...core.player_card import build_player_card, choose_background, manual_profile
from ...osu_api import OsuApi, OsuApiError

EXPORT = DATA_ROOT / "lazer_export"


class Page:
    def __init__(self, app):
        self.app = app
        self.view, self.box = scroll_page()
        self._last_card = None
        self._build()

    def _build(self):
        page_header(self.box, "Лазер", "Свои файлы из osu!lazer, Rate и нарезка, карточка итогов. Работает без сети.")
        src = Card("Извлечение", "копируются только файлы, которые лежат в вашем кеше lazer")
        self.box.addWidget(src)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.f_lazer = Field(str(default_lazer_dir() or ""))
        row.addWidget(self.f_lazer, 1)
        row.addWidget(Button("Извлечь", self.extract, "primary"))
        src.body.addLayout(row)
        src.body.addWidget(caption(f"Результат: {EXPORT}", TEXT_2, 9))

        tools = Card("Rate и нарезка", "нужен ffmpeg в PATH; тон сохраняется")
        self.box.addWidget(tools)
        self.f_audio = Field()
        self.f_audio.setPlaceholderText("путь к аудио (mp3, ogg, wav)")
        tools.body.addWidget(self.f_audio)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(QLabel("Скорость"))
        self.f_rate = Field("1.25")
        self.f_rate.setFixedWidth(90)
        row.addWidget(self.f_rate)
        row.addWidget(Button("Rate", self.rate, "info"))
        row.addSpacing(16)
        row.addWidget(QLabel("Нарезка, мс"))
        self.f_start = Field("0")
        self.f_start.setFixedWidth(100)
        self.f_end = Field("30000")
        self.f_end.setFixedWidth(100)
        row.addWidget(self.f_start)
        row.addWidget(self.f_end)
        row.addWidget(Button("Нарезать", self.clip, "ghost"))
        row.addStretch(1)
        tools.body.addLayout(row)

        nxt = Card("Дальше с картой", "выберите .osu из извлечённых и откройте в нужном разделе")
        self.box.addWidget(nxt)
        self.f_map = Field()
        self.f_map.setPlaceholderText("путь к .osu (например из папки lazer_export/osu)")
        nxt.body.addWidget(self.f_map)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(Button("Хуманизатор", lambda: self.send("humanize"), "primary"))
        row.addWidget(Button("Линтер", lambda: self.send("lint"), "info"))
        row.addWidget(Button("Лвл-Куб", lambda: self.send("cube"), "ghost"))
        row.addWidget(Button("В сборщик", lambda: self.send("build"), "ghost"))
        row.addStretch(1)
        nxt.body.addLayout(row)

        pl = Card("Карточка игрока", "профиль osu! нужны ключи API (см. «Поиск карт»); без сети — ручной ввод")
        self.box.addWidget(pl)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.f_user = Field()
        self.f_user.setPlaceholderText("ник игрока")
        row.addWidget(self.f_user, 1)
        self.bg_mode = QComboBox()
        for key, label in (("profile", "фон: обложка профиля"), ("custom", "фон: свой файл"), ("none", "без фона")):
            self.bg_mode.addItem(label, key)
        row.addWidget(self.bg_mode)
        row.addWidget(Button("Загрузить профиль", self.load_profile, "info"))
        pl.body.addLayout(row)
        manual = QHBoxLayout()
        manual.setSpacing(10)
        self.m_pp, self.m_rank, self.m_crank, self.m_cc = Field(), Field(), Field(), Field()
        for widget, hint in ((self.m_pp, "PP"), (self.m_rank, "мировой ранг"), (self.m_crank, "ранг в стране"),
                             (self.m_cc, "код страны")):
            widget.setPlaceholderText(hint)
            manual.addWidget(widget)
        manual.addWidget(Button("Из введённых", self.make_manual_card, "ghost"))
        pl.body.addLayout(manual)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(Button("Сделать карточку игрока", self.make_profile_card, "success"))
        row.addStretch(1)
        pl.body.addLayout(row)
        self._profile = None
        self._player_img = None

        card = Card("Карточка итогов", "сохраняется PNG и копируется в буфер")
        self.box.addWidget(card)
        self.f_name = Field()
        self.f_name.setPlaceholderText("название сессии, например имя сета")
        card.body.addWidget(self.f_name)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(Button("Сделать карточку", self.make_card, "success"))
        row.addWidget(Button("Копировать PNG", self.copy_card, "ghost"))
        row.addStretch(1)
        card.body.addLayout(row)
        self.log = Log(6)
        self.box.addWidget(self.log)

    def send(self, target):
        """Открывает карту в выбранном разделе тем же способом, что и обычное открытие файла."""
        path = self.f_map.text().strip()
        if not os.path.isfile(path) or not path.lower().endswith((".osu", ".osz")):
            return self.app.notify("Укажите существующий файл .osu или .osz", "warn")
        if target == "humanize":
            self.app.switch_page("humanize")
            self.app.pages["humanize"].load_path(path)
        elif target == "cube":
            self.app.switch_page("cube")
            self.app.pages["cube"]._load_target_path(path)
        elif target == "lint":
            self.app.switch_page("lint")
            self.app.pages["lint"].l_path.setText(path)
        elif target == "build":
            if path not in self.app.build_files:
                self.app.build_files.append(path)
            self.app.switch_page("build")
        self._ok(f"Открыто в разделе «{target}»: {os.path.basename(path)}")

    def _api(self):
        cred = self.app_settings_osu_api()
        return OsuApi(cred.get("client_id", ""), cred.get("client_secret", ""))

    def app_settings_osu_api(self):
        from ...config import load_settings
        return load_settings().get("osu_api") or {}

    def load_profile(self):
        name = self.f_user.text().strip()
        if not name:
            return self.app.notify("Введите ник", "warn")
        try:
            api = self._api()
        except OsuApiError as e:
            return self.app.notify(str(e), "err")
        job = Job(lambda j: api.user(name), self.app)
        job.on_done = self._on_profile
        job.on_fail = lambda msg: self.app.notify(msg, "err")
        self._job = job
        job.start()

    def _on_profile(self, profile):
        self._profile = profile
        self._ok(f"Профиль загружен: {profile['username']}")

    def make_manual_card(self):
        name = self.f_user.text().strip()
        if not name:
            return self.app.notify("Введите ник", "warn")
        profile = manual_profile(name, self.m_pp.text(), self.m_rank.text(), self.m_crank.text(),
                                 self.m_cc.text())
        self._render_and_store(profile, None, "введено вручную")

    def make_profile_card(self):
        if self._profile is None:
            return self.app.notify("Сначала «Загрузить профиль»", "warn")
        mode = self.bg_mode.currentData()
        profile = self._profile
        custom = None
        if mode == "custom":
            from PySide6.QtWidgets import QFileDialog
            path, _ = QFileDialog.getOpenFileName(self.app, "Фон карточки", "", "Картинки (*.jpg *.jpeg *.png)")
            if not path:
                return
            with open(path, "rb") as f:
                custom = f.read(8 * 1024 * 1024 + 1)
        if mode == "profile":
            # обложку качаем в фоне, рисуем в главном потоке
            job = Job(lambda j: choose_background("profile", profile), self.app)
            job.on_done = lambda res: self._render_and_store(profile, res[0], res[1])
            job.on_fail = lambda msg: self.app.notify(msg, "err")
            self._job = job
            job.start()
            return
        bg, label = choose_background(mode, profile, custom)
        self._render_and_store(profile, bg, label)

    def _render_and_store(self, profile, bg, label):
        from ...ui.player_card import render_player_card
        data = build_player_card(profile, background_source=label)
        self._player_img = render_player_card(data, bg)
        EXPORT.mkdir(parents=True, exist_ok=True)
        dest = EXPORT / f"player_{''.join(ch for ch in profile['username'] if ch.isalnum()) or 'player'}.png"
        self._player_img.save(str(dest), "PNG")
        self._ok(f"Карточка игрока сохранена: {dest.name}")

    def _ok(self, text):
        self.log.add(text, "ok")
        self.app.notify(text, "ok")

    def extract(self):
        res = extract_media(self.f_lazer.text().strip(), EXPORT)
        c = res["counts"]
        J.record("lazer", "извлечение из lazer",
                 f"аудио {c['audio']}, фонов {c['backgrounds']}, карт {c['osu']}, повторов {c['duplicates']}")
        for e in res["errors"]:
            self.log.add(e, "err")
        self._ok(f"Аудио {c['audio']}, фонов {c['backgrounds']}, карт {c['osu']}, повторов пропущено {c['duplicates']}")

    def _need_audio(self):
        path = self.f_audio.text().strip()
        if not os.path.isfile(path):
            self.app.notify("Укажите существующий аудиофайл", "warn")
            return None
        if ffmpeg_path() is None:
            self.app.notify("Для Rate и нарезки нужен ffmpeg в PATH", "err")
            return None
        return path

    def rate(self):
        src = self._need_audio()
        if src is None:
            return
        try:
            rate = float(self.f_rate.text().replace(",", "."))
            os.makedirs(EXPORT, exist_ok=True)
            dst = EXPORT / f"{os.path.splitext(os.path.basename(src))[0]}_x{rate:g}{os.path.splitext(src)[1]}"
            rate_audio(src, dst, rate)
        except (ValueError, RuntimeError, OSError) as e:
            return self.app.notify(str(e), "err")
        J.record(self.f_name.text().strip() or "сессия", "Rate", f"скорость {rate:g}")
        self._ok(f"Готово: {dst.name}")

    def clip(self):
        src = self._need_audio()
        if src is None:
            return
        try:
            start, end = int(self.f_start.text()), int(self.f_end.text())
            os.makedirs(EXPORT, exist_ok=True)
            dst = EXPORT / f"{os.path.splitext(os.path.basename(src))[0]}_{start}-{end}{os.path.splitext(src)[1]}"
            clip_audio(src, dst, start, end)
        except (ValueError, RuntimeError, OSError) as e:
            return self.app.notify(str(e), "err")
        J.record(self.f_name.text().strip() or "сессия", "нарезка", f"{start}–{end} мс")
        self._ok(f"Фрагмент: {dst.name}")

    def make_card(self):
        from ...ui.session_card import render_card
        name = self.f_name.text().strip() or "Сессия"
        entries = J.read(name)
        metrics = [("Действий", len(entries))]
        for e in entries[-4:]:
            metrics.append((e["action"], e["details"] or "—"))
        from ...config import load_settings
        from ...core.modes import MODES, normalize_mode
        from ... import i18n
        mode = normalize_mode(load_settings().get("studio_mode"))
        self._last_card = render_card(build_card(name, metrics, mode=i18n.t(MODES[mode]["title_key"])))
        dest = EXPORT / f"card_{''.join(ch for ch in name if ch.isalnum()) or 'session'}.png"
        os.makedirs(EXPORT, exist_ok=True)
        self._last_card.save(str(dest), "PNG")
        self._ok(f"Карточка сохранена: {dest.name}")

    def copy_card(self):
        from ...ui.session_card import copy_to_clipboard
        if self._last_card is None:
            return self.app.notify("Сначала сделайте карточку", "warn")
        copy_to_clipboard(self._last_card)
        self._ok("Карточка скопирована в буфер")

    def prefs(self):
        return {}
