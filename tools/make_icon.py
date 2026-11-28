# -*- coding: utf-8 -*-
"""Рисует иконку программы (app.ico) с нуля: розовый круг с «o!» на тёмном фоне. Без чужих изображений.

Запуск: python tools/make_icon.py  — перезаписывает studio_pro/ui/assets/app.ico.
"""
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "studio_pro", "ui", "assets", "app.ico")
SIZES = [16, 24, 32, 48, 64, 128, 256]


def draw(size):
    big = 1024
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, big - 1, big - 1), radius=220, fill=(11, 12, 16, 255))
    # розовый круг с мягким переходом к тёмному краю
    for r in range(380, 0, -4):
        t = r / 380
        col = (int(255 * (1 - 0.35 * t)) , int(95 * (1 - 0.45 * t) + 40), int(162 * (1 - 0.3 * t) + 20), 255)
        d.ellipse((512 - r, 512 - r, 512 + r, 512 + r), fill=col)
    try:
        font = ImageFont.load_default(size=300)
    except TypeError:
        font = ImageFont.load_default()
    text = "o!"
    box = d.textbbox((0, 0), text, font=font)
    w, h = box[2] - box[0], box[3] - box[1]
    d.text((512 - w / 2 - box[0], 512 - h / 2 - box[1]), text, font=font, fill=(11, 12, 16, 255))
    return img.resize((size, size), Image.LANCZOS)


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    frames = [draw(s) for s in SIZES]
    frames[-1].save(OUT, format="ICO", sizes=[(s, s) for s in SIZES], append_images=frames[:-1])
    print("иконка:", OUT, os.path.getsize(OUT), "байт")


if __name__ == "__main__":
    main()
