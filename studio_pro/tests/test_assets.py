# -*- coding: utf-8 -*-
import re
from pathlib import Path

from studio_pro.ui.icons import ASSETS, background_path, icon


def test_icons_are_present_and_load():
    names = sorted(p.stem for p in (ASSETS / "icons").glob("*.svg"))
    assert len(names) >= 35, names
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    for name in ("play", "play_plain", "pause", "help", "cube", "plate_check"):
        assert not icon(name).isNull(), name


def test_missing_icon_does_not_crash():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    assert icon("no_such_icon").isNull()
    assert background_path("no_such_bg") is None


def test_backgrounds_are_small_jpegs():
    files = sorted((ASSETS / "bg").glob("*.jpg"))
    assert {f.stem for f in files} == {"tracks", "draw", "humanize", "community"}
    assert all(f.stat().st_size < 120 * 1024 for f in files)


def test_pyinstaller_spec_bundles_assets():
    spec = (Path(__file__).resolve().parents[2] / "build_exe.spec").read_text(encoding="utf-8")
    assert re.search(r'datas=\[\("studio_pro/ui/assets"', spec)


def test_player_buttons_use_icons(window=None):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from studio_pro.ui.player import MusicPlayer, PlayerBar
    m = MusicPlayer()
    bar = PlayerBar(m)
    assert not bar.btn_play.icon().isNull() and not bar.btn_prev.icon().isNull()
    assert bar.btn_play.text() == ""


def test_backdrop_pages_have_backdrop_widget(window):
    from studio_pro.ui.widgets import Backdrop
    for key in ("humanize", "tracks", "draw", "community"):
        assert isinstance(window.pages[key].view.widget(), Backdrop), key
    assert not isinstance(window.pages["lint"].view.widget(), Backdrop)


def test_sidebar_tiles_have_icons(window):
    from studio_pro.ui.app import NAV_ICONS
    for key in ("humanize", "cube", "check", "build", "music", "ext", "settings"):
        assert NAV_ICONS[key]
        assert window.nav[key]._tile.pixmap() is not None and not window.nav[key]._tile.pixmap().isNull(), key
