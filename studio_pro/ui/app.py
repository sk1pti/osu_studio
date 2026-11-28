# -*- coding: utf-8 -*-
"""Главное окно (Qt): верхняя полоса, боковое меню, страницы и строка статуса."""
import logging
import os
import sys

from PySide6.QtCore import QByteArray, QPropertyAnimation, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QPixmap, QColor, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (QApplication, QComboBox, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel,
                               QMainWindow, QMessageBox, QScrollArea, QStackedWidget, QTabWidget, QVBoxLayout, QWidget)

from ..config import (D_IN, D_REF, D_WIP, D_OUT, D_UTIL, APP_VERSION, UPDATE_MANIFEST_URL,
                      ensure_dirs, load_settings, save_settings)
from .. import updater
from .worker import Job
from .splash import Splash
from .player import MusicPlayer, PlayerBar
from .icons import icon
from ..core.modes import mode_hidden
from ..utils.fs import open_dir
from .theme import (BG, SIDEBAR, SURFACE_2, SURFACE_3, BORDER, TEXT, TEXT_2, TEXT_3, PINK, BLUE,
                    GREEN, AMBER, RED, NAV_HOVER, THEME_NAME, font, apply_theme)
from .widgets import Chip, Dot, Button, caption
from ..core.recent import remember
from .pages import humanize, cube, builder, lint, refs, tags, rules, search, plugins, diff, presets, analysis, tracks, draw, community, skins, lazer, wizard
from .pages import settings as settings_page
from .. import i18n

# Группы разделов: вкладки внутри одного пункта меню. Страницы сохраняют прежние ключи.
GROUPS = {
    "check": ["lint", "rules", "analysis", "diff"],
    "build": ["build", "tags", "ref"],
    "music": ["tracks", "draw", "lazer", "wizard"],
    "ext": ["plugins", "search", "community", "skins"],
    "settings": ["settings", "presets"],
}
GROUP_OF = {child: g for g, kids in GROUPS.items() for child in kids}
# Пункты верхнего уровня меню: отдельные страницы и группы
NAV = ["humanize", "cube", "check", "build", "music", "ext", "settings"]
# Что скрыто, пока пользователь ничего не менял: сообщество нужно серверу, которого пока может не быть
DEFAULT_HIDDEN = []   # сообщество видно сразу: работает и без сервера (каталог на GitHub)
VERSION = "v" + APP_VERSION
# Значок каждого пункта меню: для групп — цветная плашка, для отдельных страниц — иконка
NAV_ICONS = {
    "humanize": "wave", "cube": "cube",
    "check": "plate_check", "build": "plate_build", "music": "plate_music",
    "ext": "plate_ext", "settings": "plate_settings",
}


class Logo(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(34, 34)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(PINK))
        p.drawEllipse(QRectF(1, 1, 32, 32))
        p.setPen(QColor(BG))
        p.setFont(font(10, True))
        p.drawText(QRectF(0, 0, 34, 34), Qt.AlignmentFlag.AlignCenter, "o!")
        p.end()


class NavItem(QFrame):
    clicked = Signal()

    def __init__(self, title, sub, icon_name=""):
        super().__init__()
        self.setObjectName("navitem")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._active = False
        self._hover = False
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        self._ind = QFrame()
        self._ind.setFixedWidth(3)
        row.addWidget(self._ind)
        self._tile = QLabel()
        self._tile.setFixedSize(30, 30)
        self._tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._tile.setPixmap(icon(icon_name).pixmap(QSize(20, 20)) if icon_name else QPixmap())
        row.addSpacing(8)
        row.addWidget(self._tile)
        row.addSpacing(6)
        inner = QWidget()
        col = QVBoxLayout(inner)
        col.setContentsMargins(4, 8, 14, 8)
        col.setSpacing(1)
        self._title = QLabel(title)
        self._title.setFont(font(10, True))
        sub_lbl = QLabel(sub)
        sub_lbl.setFont(font(8))
        sub_lbl.setStyleSheet(f"color: {TEXT_3};")
        col.addWidget(self._title)
        col.addWidget(sub_lbl)
        row.addWidget(inner, 1)
        self._restyle()

    def set_active(self, on):
        self._active = bool(on)
        self._restyle()

    def _restyle(self):
        bg = SURFACE_2 if self._active else (NAV_HOVER if self._hover else SIDEBAR)
        self.setStyleSheet(f"#navitem {{ background: {bg}; border-radius: 14px; }}")
        self._ind.setStyleSheet(f"background: {PINK if self._active else bg};")
        self._title.setStyleSheet(f"color: {TEXT if self._active else TEXT_2};")
        self._tile.setStyleSheet(f"border-radius: 10px; background: {SURFACE_3};")

    def enterEvent(self, e):
        self._hover = True
        self._restyle()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self._restyle()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(e)


class App(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setObjectName("root")
        self.setAcceptDrops(True)
        self.setWindowTitle("osu! Studio PRO")
        self.setMinimumSize(1120, 760)
        self.resize(1280, 860)

        self.build_files = []
        self.nav = {}
        self.music = MusicPlayer(self)
        self.pages = {}
        self.active_page = None
        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(self._reset_status)

        settings = load_settings()
        geo = settings.get("window_geometry")
        if geo:
            self.restoreGeometry(QByteArray.fromBase64(geo.encode()))

        central = QWidget()
        central.setObjectName("root")
        self.setCentralWidget(central)
        self.player_bar = PlayerBar(self.music)
        self.music.error.connect(lambda msg: self.notify(msg, "warn"))
        vol = load_settings().get("music_volume", 30)
        self.player_bar.vol.setValue(int(vol))
        self.player_bar.vol.sliderReleased.connect(self._save_volume)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._topbar())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._sidebar())
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        root.addLayout(body, 1)
        root.addWidget(self._statusbar())

        self.pages = {
            "humanize": humanize.Page(self), "cube": cube.Page(self),
            "build": builder.Page(self), "search": search.Page(self), "lint": lint.Page(self), "ref": refs.Page(self),
            "tags": tags.Page(self), "rules": rules.Page(self), "plugins": plugins.Page(self), "diff": diff.Page(self), "presets": presets.Page(self), "analysis": analysis.Page(self), "tracks": tracks.Page(self), "draw": draw.Page(self), "community": community.Page(self), "skins": skins.Page(self), "lazer": lazer.Page(self), "wizard": wizard.Page(self), "settings": settings_page.Page(self),
        }
        # Хосты: отдельная страница или вкладки группы
        self.hosts = {}
        for top in NAV:
            if top in GROUPS:
                tabs = QTabWidget()
                tabs.setDocumentMode(True)
                for child in GROUPS[top]:
                    tabs.addTab(self.pages[child].view, i18n.t(f"nav.{child}"))
                self.hosts[top] = tabs
            else:
                self.hosts[top] = self.pages[top].view
            self.stack.addWidget(self.hosts[top])

        self.pages["wizard"].restore_after_build()
        if settings.get("music_folder") and os.path.isdir(settings["music_folder"]):
            self.pages["tracks"].scan()
        start = settings.get("last_page")
        self.switch_page(start if start in self.pages else "humanize")
        self.apply_nav_visibility()
        self._bind_hotkeys()
        self.notify(i18n.t("ui.ready"), "info")
        if settings.get("update_check_on_start", True) and self._update_check_due(settings):
            QTimer.singleShot(3000, lambda: self.check_updates(manual=False))

    # ── Обновления ────────────────────────────────────────────────────
    @staticmethod
    def _update_check_due(settings):
        import time
        last = settings.get("last_update_check", 0)
        return time.time() - float(last or 0) > 24 * 3600

    def check_updates(self, manual=True):
        """Проверка в фоне. manual=False — тихо, без сообщений, если обновлений нет или сеть недоступна."""
        import time
        if getattr(self, "_update_job", None) is not None and self._update_job.isRunning():
            return self.notify("Проверка уже идёт", "warn") if manual else None
        job = Job(lambda j: updater.check_for_update(APP_VERSION, UPDATE_MANIFEST_URL), self)
        job.on_done = lambda m: self._on_update_checked(m, manual)
        job.on_fail = lambda msg: (self.notify(f"Обновления: {msg}", "err") if manual else None)
        data = load_settings()
        data["last_update_check"] = time.time()
        save_settings(data)
        self._update_job = job
        if manual:
            self.notify("Проверяю обновления…", "info")
        job.start()

    def _on_update_checked(self, manifest, manual):
        if not manifest:
            if manual:
                self.notify(f"Установлена актуальная версия {APP_VERSION}", "ok")
            return
        notes = manifest.get("notes", "") or "Исправления и улучшения."
        ans = QMessageBox.question(
            self, "Доступно обновление",
            f"Вышла версия {manifest['version']} (у вас {APP_VERSION}).\n\n{notes}\n\nОбновить сейчас?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if ans != QMessageBox.StandardButton.Yes:
            return
        self._start_download(manifest)

    def _start_download(self, manifest):
        job = Job(lambda j: updater.download_installer(manifest), self)
        job.on_done = self._on_downloaded
        job.on_fail = lambda msg: (self.notify(f"Не удалось скачать: {msg}", "err"),
                                   QMessageBox.warning(self, "Обновление", msg))
        self.notify("Скачиваю обновление…", "info")
        self._download_job = job
        job.start()

    def _on_downloaded(self, path):
        try:
            updater.launch_installer(path)
        except updater.UpdateError as e:
            return QMessageBox.information(self, "Обновление", f"Установщик скачан:\n{path}\n\n{e}")
        self.close()

    # ── Разметка ──────────────────────────────────────────────────────
    def _topbar(self):
        top = QFrame()
        top.setObjectName("topbar")
        top.setFixedHeight(60)
        lay = QHBoxLayout(top)
        lay.setContentsMargins(20, 0, 20, 0)
        lay.setSpacing(12)
        lay.addWidget(Logo())

        titles = QVBoxLayout()
        titles.setSpacing(0)
        t1 = QLabel("osu! Studio")
        t1.setFont(font(12, True))
        t2 = QLabel("PRO · Ultimate")
        t2.setFont(font(8))
        t2.setStyleSheet(f"color: {TEXT_3};")
        titles.addWidget(t1)
        titles.addWidget(t2)
        lay.addLayout(titles)
        lay.addStretch(1)

        lbl = QLabel(i18n.t("ui.folders"))
        lbl.setFont(font(9))
        lbl.setStyleSheet(f"color: {TEXT_3};")
        lay.addWidget(lbl)
        help_btn = Button("", self.show_guide, "ghost")
        help_btn.setIcon(icon("help"))
        help_btn.setIconSize(QSize(16, 16))
        help_btn.setFixedWidth(40)
        help_btn.setToolTip("Гайд по текущему разделу")
        lay.addWidget(help_btn)
        folders = (("1_input", D_IN), ("2_refs", D_REF), ("3_wip", D_WIP), ("4_ready_osz", D_OUT))
        for txt, d in folders:
            lay.addWidget(Chip(txt, lambda p=d: open_dir(str(p)), bg=SURFACE_2, fg=TEXT_2))
        return top

    def _sidebar(self):
        sb = QFrame()
        sb.setObjectName("sidebar")
        sb.setFixedWidth(276)
        lay = QVBoxLayout(sb)
        lay.setContentsMargins(12, 22, 12, 18)
        lay.setSpacing(2)

        head = QLabel(i18n.t("ui.workspace"))
        head.setFont(font(8, True))
        head.setStyleSheet(f"color: {TEXT_3};")
        head.setContentsMargins(10, 0, 0, 10)
        lay.addWidget(head)

        # Меню может быть длинным: пункты прокручиваются, футер остаётся на месте
        nav_host = QWidget()
        nav_lay = QVBoxLayout(nav_host)
        nav_lay.setContentsMargins(0, 0, 0, 0)
        nav_lay.setSpacing(2)
        for key in NAV:
            title, sub = i18n.t(f"nav.{key}"), i18n.t(f"sub.{key}")
            item = NavItem(title, sub, NAV_ICONS.get(key, ""))
            item.clicked.connect(lambda k=key: self.switch_page(k))
            self.nav[key] = item
            nav_lay.addWidget(item)
        nav_lay.addStretch(1)
        nav_scroll = QScrollArea()
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_scroll.setWidget(nav_host)
        lay.addWidget(nav_scroll, 1)

        lay.addWidget(caption(i18n.t("ui.recent"), TEXT_3, 8, True))
        self.recent_cb = QComboBox()
        self.recent_cb.setPlaceholderText(i18n.t("ui.recent_empty"))
        self.recent_cb.activated.connect(self._open_recent)
        lay.addWidget(self.recent_cb)
        lay.addWidget(Button(i18n.t("ui.history"), self.show_history, "ghost"))
        self._recent = []
        self._refresh_recent()

        for txt in ("Ctrl+O  открыть файл", "Ctrl+Z  сбросить превью", "F5  обработать"):
            lay.addWidget(self._foot_label(txt, TEXT_3))
        lay.addWidget(Button(i18n.t("ui.check_updates"), lambda: self.check_updates(manual=True), "ghost"))
        self._theme_btn = Button("", self._toggle_theme, "ghost")
        self._theme_btn.setText(i18n.t("ui.theme_to_light") if THEME_NAME == "dark" else i18n.t("ui.theme_to_dark"))
        lay.addWidget(self._theme_btn)
        ver = self._foot_label(VERSION, BORDER)
        ver.setFont(font(8, True))
        lay.addWidget(ver)
        return sb

    @staticmethod
    def _foot_label(text, color):
        lbl = QLabel(text)
        lbl.setFont(font(8))
        lbl.setStyleSheet(f"color: {color}; padding-left: 10px;")
        return lbl

    def _statusbar(self):
        bar = QFrame()
        bar.setObjectName("statusbar")
        bar.setFixedHeight(30)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(20, 0, 20, 0)
        lay.setSpacing(10)
        self._dot = Dot(BLUE, 8)
        lay.addWidget(self._dot)
        self.status_lbl = QLabel("")
        self.status_lbl.setFont(font(9))
        lay.addWidget(self.status_lbl, 1)
        lay.addWidget(self.player_bar)
        return bar

    # ── Навигация ─────────────────────────────────────────────────────
    def current_key(self):
        """Ключ открытой страницы: для группы — выбранная вкладка."""
        if self.active_page in GROUPS:
            return GROUPS[self.active_page][self.hosts[self.active_page].currentIndex()]
        return self.active_page

    def show_guide(self):
        """Гайд открытой вкладки — панелью внутри окна, без системного диалога."""
        from .guides import guide_for
        from .guide_overlay import GuideOverlay
        title, text = guide_for(self.current_key() or "humanize")
        if getattr(self, "_guide", None) is None:
            self._guide = GuideOverlay(self.centralWidget())
        self._guide.show_for(title, text)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        guide = getattr(self, "_guide", None)
        if guide is not None:
            guide.resize_to_parent()

    def tab_visible(self, key):
        """Видна ли страница (вкладка группы или отдельный пункт). Нужно для проверок."""
        top = GROUP_OF.get(key, key)
        if top not in GROUPS:
            return self.nav[top].isVisibleTo(self)
        return self.hosts[top].isTabVisible(GROUPS[top].index(key))

    def apply_nav_visibility(self):
        """Скрывает разделы по настройке. Группа скрыта, если скрыты все её вкладки. Настройки видны всегда."""
        data = load_settings()
        if "hidden_pages" in data:
            hidden = set(data["hidden_pages"])
        else:
            hidden = mode_hidden(data.get("studio_mode"), tuple(DEFAULT_HIDDEN))
        for top in NAV:
            if top in GROUPS:
                any_visible = False
                for idx, child in enumerate(GROUPS[top]):
                    shown = child not in hidden or child == "settings"
                    self.hosts[top].setTabVisible(idx, shown)
                    any_visible = any_visible or shown
                self.nav[top].setVisible(any_visible)
            else:
                self.nav[top].setVisible(top not in hidden or top == "settings")
        visible = [k for k in NAV if self.nav[k].isVisibleTo(self) or not self.nav[k].isHidden()]
        if self.active_page not in visible and visible:
            self.switch_page(visible[0])

    def _group_default_tab(self, group):
        """Вкладка, которую открывает клик по группе: текущая, если видна, иначе первая видимая."""
        host = self.hosts[group]
        current = host.currentIndex()
        if host.isTabVisible(current):
            return GROUPS[group][current]
        for idx, child in enumerate(GROUPS[group]):
            if host.isTabVisible(idx):
                return child
        return GROUPS[group][0]

    def switch_page(self, key):
        """Открывает страницу по любому ключу: пункт меню (группа или отдельная страница) или вкладка."""
        if key in GROUPS:
            key = self._group_default_tab(key)
        if key not in self.pages:
            return
        top = GROUP_OF.get(key, key)
        if top == self.active_page and top not in GROUPS:
            return
        if top == self.active_page and top in GROUPS and self.current_key() == key:
            return
        if self.active_page:
            self.nav[self.active_page].set_active(False)
        self.active_page = top
        self.nav[top].set_active(True)
        if top in GROUPS:
            self.hosts[top].setCurrentIndex(GROUPS[top].index(key))
        self.stack.setCurrentWidget(self.hosts[top])
        self._fade_in(self.hosts[top])

    def _fade_in(self, widget, ms=180):
        """Короткое появление страницы. Эффект снимается после анимации, чтобы не тормозить отрисовку."""
        eff = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", self)
        anim.setDuration(ms)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.finished.connect(lambda: QTimer.singleShot(0, lambda: widget.setGraphicsEffect(None)))
        self._fade_anim = anim
        anim.start()

    # ── Уведомления в статус-баре ─────────────────────────────────────
    def notify(self, msg, kind="info"):
        color = {"ok": GREEN, "warn": AMBER, "err": RED}.get(kind, BLUE)
        self._dot.set_color(color)
        self.status_lbl.setText(msg)
        self.status_lbl.setStyleSheet(f"color: {TEXT};")
        self._status_timer.start(6000)

    def _reset_status(self):
        self._dot.set_color(BLUE)
        self.status_lbl.setText(i18n.t("ui.ready"))
        self.status_lbl.setStyleSheet(f"color: {TEXT_3};")

    # ── Горячие клавиши ───────────────────────────────────────────────
    def _bind_hotkeys(self):
        shortcuts = (
            ("Ctrl+O", lambda: self._page_action("pick_file" if self.active_page == "cube" else "h_pick_file")),
            ("Ctrl+Z", lambda: self._page_action("action_undo")),
            ("Ctrl+Y", lambda: self._page_action("action_redo")),
            ("Ctrl+Shift+Z", lambda: self._page_action("action_redo")),
            ("F5", lambda: self._page_action("action_cubify" if self.active_page == "cube" else "action_humanize")),
        )
        self._shortcuts = []
        from .hotkeys import install as install_hotkeys
        self._timeline_keys = install_hotkeys(QApplication.instance())
        self._timeline_keys.set_target(self)
        for seq, fn in shortcuts:
            sc = QShortcut(QKeySequence(seq), self)
            sc.activated.connect(fn)
            self._shortcuts.append(sc)

    # ── Перетаскивание карт в окно ────────────────────────────────────
    DROP_EXTS = (".osu", ".osz")

    def dragEnterEvent(self, event):
        if self._drop_path(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        path = self._drop_path(event)
        if path:
            event.acceptProposedAction()
            self.open_path(path)
        else:
            event.ignore()

    def _drop_path(self, event):
        if not event.mimeData().hasUrls():
            return None
        for url in event.mimeData().urls():
            p = url.toLocalFile()
            if p.lower().endswith(self.DROP_EXTS):
                return p
        return None

    def _refresh_recent(self):
        from ..core import recent as R
        self._recent = R.normalize(load_settings().get("recent_files"))
        self.recent_cb.blockSignals(True)
        self.recent_cb.clear()
        for e in self._recent[:R.SIDEBAR_SHOWN]:
            self.recent_cb.addItem(os.path.basename(e["path"]))
            self.recent_cb.setItemData(self.recent_cb.count() - 1,
                                       f"{e['path']}\n{R.format_date(e['opened'])}", Qt.ItemDataRole.ToolTipRole)
        self.recent_cb.setCurrentIndex(-1)
        self.recent_cb.blockSignals(False)

    def _open_recent(self, idx):
        if 0 <= idx < len(self._recent):
            p = self._recent[idx]["path"]
            if os.path.isfile(p):
                self.open_path(p)
            else:
                self.notify("Файл не найден: " + os.path.basename(p), "warn")

    def show_history(self):
        """Окно «История» с поиском по всем недавним файлам."""
        from .recent_dialog import RecentDialog
        dlg = RecentDialog(self._recent, self.open_path, self)
        dlg.exec()

    def _toggle_theme(self):
        data = load_settings()
        data["theme"] = "light" if THEME_NAME == "dark" else "dark"
        save_settings(data)
        self.notify(i18n.t("ui.theme_saved"), "info")

    def open_path(self, path):
        """Открывает карту на текущей странице (куб) или в хуманизаторе."""
        remember(path)
        self._refresh_recent()
        if self.active_page == "cube":
            self.pages["cube"]._load_target_path(path)
        else:
            self.switch_page("humanize")
            self.pages["humanize"].load_path(path)
        self.notify(f"Открыто: {os.path.basename(path)}", "ok")

    def _timeline(self):
        """Таймлайн открытой страницы, если она его имеет (хуманизатор, куб)."""
        return getattr(self.pages.get(self.current_key()), "timeline", None)

    def _timeline_step(self, delta_ms):
        tl = self._timeline()
        if tl is None:
            return
        lo, hi = tl.range()
        tl.set_value(min(hi, max(lo, tl.value() + delta_ms)))

    def _timeline_edge(self, end):
        tl = self._timeline()
        if tl is None:
            return
        lo, hi = tl.range()
        tl.set_value(hi if end else lo)

    def _timeline_play(self):
        page = self.pages.get(self.current_key())
        if hasattr(page, "toggle_play"):
            page.toggle_play()

    def _page_action(self, name):
        fn = getattr(self.pages.get(self.current_key()), name, None)
        if fn:
            fn()

    def _save_volume(self):
        data = load_settings()
        data["music_volume"] = self.player_bar.vol.value()
        save_settings(data)

    def closeEvent(self, event):
        self._timeline_keys.clear_target(self)
        from .worker import wait_all
        wait_all(3.0)
        data = load_settings()
        data["music_volume"] = self.player_bar.vol.value()
        data.update({
            "last_page": self.current_key(),
            "window_geometry": bytes(self.saveGeometry().toBase64()).decode(),
        })
        for page in self.pages.values():
            data.update(page.prefs())
        save_settings(data)
        super().closeEvent(event)


def run():
    ensure_dirs()
    logging.basicConfig(filename=str(D_UTIL / "studio.log"), level=logging.INFO,
                        format="%(asctime)s %(levelname)s: %(message)s")
    app = QApplication.instance() or QApplication(sys.argv)
    i18n.set_lang(load_settings().get("lang") or "ru")
    apply_theme(app)
    logging.info("App started")
    win = App()
    # Карты, переданные в командной строке (двойной щелчок по .osu/.osz в Проводнике)
    opened = [a for a in sys.argv[1:] if a.lower().endswith((".osu", ".osz")) and os.path.isfile(a)]

    def show_main():
        win.show()
        s = load_settings()
        if s.get("music_autostart", True):
            QTimer.singleShot(0, lambda: win.music.autostart(win.player_bar.vol.value()))
        if opened:
            QTimer.singleShot(0, lambda: win.open_path(opened[0]))

    skip = os.environ.get("OSU_STUDIO_NO_SPLASH") or not load_settings().get("splash", True)
    if skip:
        show_main()
    else:
        splash = Splash()
        screen = app.primaryScreen().availableGeometry()
        splash.move(screen.center().x() - splash.width() // 2, screen.center().y() - splash.height() // 2)
        win._splash = splash
        splash.finished.connect(lambda: (splash.close(), show_main()))
        splash.start()
    sys.exit(app.exec())
