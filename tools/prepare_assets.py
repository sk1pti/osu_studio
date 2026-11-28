# -*- coding: utf-8 -*-
"""Готовит ресурсы интерфейса из исходников: переименовывает иконки, приглушает фоны, ужимает JPG.

Запуск: python tools/prepare_assets.py <папка с исходниками>. Результат лежит в studio_pro/ui/assets.
Исходники (Gemini, фоны) в репозиторий не кладём: там только готовые файлы.
"""
import glob
import os
import shutil
import sys

from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ASSETS = os.path.join(ROOT, "studio_pro", "ui", "assets")
BG_COLOR = (11, 12, 16)      # #0b0c10 — фон программы
DIM = 0.45                   # насколько приглушить: фон не должен спорить с интерфейсом
BG_MAX_W = 1600

ICONS = {
    "play": 2, "pause": 3, "folder": 4, "search": 5, "chart": 6, "puzzle": 7, "music": 8, "gear": 9,
    "check": 10, "warning": 11, "wave": 12, "stopwatch": 13, "plate_check": 14, "plate_music": 15,
    "plate_ext": 16, "plate_build": 17, "plate_settings": 18, "cube": 20, "cube_outline": 21,
    "zoom_x": 22, "checklist": 23, "compare": 24, "tag": 25, "upload": 26, "pencil": 27,
    "users": 28, "sliders": 29, "prev": 30, "next": 31, "stop": 32, "record": 33,
    "volume": 34, "mute": 35, "close": 36, "info": 37, "help": 38, "refresh": 39,
}

BACKGROUNDS = {
    "tracks": "dark-music-themed-backdrop*.png",
    "draw": "dark-playful-backdrop*.png",
    "humanize": "dark-cinematic-gradient*.png",
    "community": "warm-dark-backdrop*.png",
}


def copy_icons(src_dir):
    os.makedirs(os.path.join(ASSETS, "icons"), exist_ok=True)
    done = 0
    for name, num in ICONS.items():
        matches = glob.glob(os.path.join(src_dir, f"gemini-svg__{num}_.svg"))
        if num == 1:
            matches = []
        if not matches:
            print("нет иконки", num, "для", name)
            continue
        shutil.copyfile(matches[0], os.path.join(ASSETS, "icons", f"{name}.svg"))
        done += 1
    print("иконок:", done)


def dim_background(src, dest):
    img = Image.open(src).convert("RGB")
    if img.width > BG_MAX_W:
        img = img.resize((BG_MAX_W, round(img.height * BG_MAX_W / img.width)), Image.LANCZOS)
    veil = Image.new("RGB", img.size, BG_COLOR)
    out = Image.blend(img, veil, 1 - DIM)
    out.save(dest, "JPEG", quality=80, optimize=True)


def copy_backgrounds(src_dir):
    os.makedirs(os.path.join(ASSETS, "bg"), exist_ok=True)
    for name, pattern in BACKGROUNDS.items():
        matches = glob.glob(os.path.join(src_dir, pattern))
        if not matches:
            print("нет фона для", name)
            continue
        dim_background(matches[0], os.path.join(ASSETS, "bg", f"{name}.jpg"))
    print("фонов:", len(BACKGROUNDS))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Укажите папку с исходниками: python tools/prepare_assets.py <папка>")
    copy_icons(sys.argv[1])
    copy_backgrounds(sys.argv[1])
