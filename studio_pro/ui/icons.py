# -*- coding: utf-8 -*-
"""Иконки и фоны интерфейса: пути к ресурсам и быстрый доступ.

Ресурсы лежат в ui/assets. При сборке exe их подключает build_exe.spec (datas), путь остаётся тем же.
"""
from pathlib import Path

from PySide6.QtGui import QIcon

ASSETS = Path(__file__).resolve().parent / "assets"


def icon_path(name):
    return ASSETS / "icons" / f"{name}.svg"


def icon(name):
    """Иконка по имени. Отсутствующая иконка — пустой QIcon, без падения программы."""
    path = icon_path(name)
    return QIcon(str(path)) if path.is_file() else QIcon()


def background_path(name):
    """Путь к приглушённому фону страницы. None, если фона нет."""
    path = ASSETS / "bg" / f"{name}.jpg"
    return path if path.is_file() else None
