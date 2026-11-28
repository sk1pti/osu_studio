# -*- coding: utf-8 -*-
"""Пресеты настроек: формат .osupreset, проверка и готовые примеры.

Пресет — это только данные (JSON). Код из файла не выполняется. Неизвестные поля отбрасываются,
числа приводятся к допустимым диапазонам.
"""
import json
from pathlib import Path

FORMAT = "osupreset"
VERSION = 1
EXT = ".osupreset"

CUBE_STEPS = ("cube", "humanize", "lint", "tags")
HUM_TOGGLES = ("micro", "stream", "collinear", "spiral", "repeat", "overlap", "edges", "nc")
CHALLENGES = ("none", "mirror_x", "corridor_y")


class PresetError(ValueError):
    pass


def _num(v, lo, hi, name):
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise PresetError(f"{name}: нужно число")
    if not lo <= x <= hi:
        raise PresetError(f"{name}: {x} вне диапазона {lo}–{hi}")
    return round(x, 3)


def _flags(d, keys, name):
    if not isinstance(d, dict):
        raise PresetError(f"{name}: нужен объект")
    return {k: bool(d.get(k, False)) for k in keys}


def normalize_settings(kind, s):
    if not isinstance(s, dict):
        raise PresetError("settings: нужен объект")
    if kind == "cube":
        challenge = str(s.get("challenge", "none"))
        if challenge not in CHALLENGES:
            raise PresetError(f"challenge: неизвестное значение {challenge!r}")
        return {
            "steps": _flags(s.get("steps", {}), CUBE_STEPS, "steps"),
            "fill_mode": bool(s.get("fill_mode", False)),
            "adaptive": bool(s.get("adaptive", True)),
            "adjust_cs": bool(s.get("adjust_cs", True)),
            "pad": _num(s.get("pad", 14), 6, 28, "pad"),
            "strength": _num(s.get("strength", 0.65), 0.1, 1.0, "strength"),
            "challenge": challenge,
        }
    if kind == "humanize":
        return {
            "toggles": _flags(s.get("toggles", {}), HUM_TOGGLES, "toggles"),
            "strength": _num(s.get("strength", 0.75), 0.1, 1.0, "strength"),
            "jitter": _num(s.get("jitter", 2.0), 0.0, 5.0, "jitter"),
        }
    raise PresetError(f"неизвестный тип пресета: {kind!r}")


def make(kind, name, description, settings, author=""):
    name = str(name).strip()
    if not name:
        raise PresetError("у пресета должно быть название")
    return {
        "format": FORMAT, "version": VERSION, "kind": kind,
        "name": name[:80], "description": str(description)[:400], "author": str(author)[:80],
        "settings": normalize_settings(kind, settings),
    }


def validate(data):
    if not isinstance(data, dict):
        raise PresetError("файл не является пресетом")
    if data.get("format") != FORMAT:
        raise PresetError("неверный формат (ожидается osupreset)")
    if data.get("version") != VERSION:
        raise PresetError(f"версия {data.get('version')} не поддерживается")
    return make(data.get("kind"), data.get("name", ""), data.get("description", ""),
                data.get("settings", {}), data.get("author", ""))


def dumps(preset):
    return json.dumps(validate(preset), ensure_ascii=False, indent=2)


def load_file(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise PresetError(f"не удалось прочитать файл: {e}") from e
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise PresetError(f"некорректный JSON: {e}") from e
    return validate(data)


def save_file(preset, path):
    Path(path).write_text(dumps(preset), encoding="utf-8")
    return str(path)


def builtin():
    """Готовые пресеты. Это стартовые точки, а не гарантированные настройки."""
    return [
        make("cube", "Джамп — резкие прыжки",
             "Для карт с крупными прыжками: сглаживание умеренное, отступ побольше, CS подстраивается.",
             {"steps": {"cube": True, "humanize": True, "lint": True, "tags": True},
              "fill_mode": False, "adaptive": True, "adjust_cs": True, "pad": 14, "strength": 0.45,
              "challenge": "none"}, author="osu! Studio"),
        make("cube", "Стрим — плотные потоки",
             "Слабое сглаживание, чтобы не ломать ровные стримы. Плотные куски защищены автоматически.",
             {"steps": {"cube": True, "humanize": True, "lint": True, "tags": True},
              "fill_mode": False, "adaptive": True, "adjust_cs": True, "pad": 12, "strength": 0.3,
              "challenge": "none"}, author="osu! Studio"),
        make("cube", "Техничный ритм",
             "Для сложных ритмов с частыми сменами направления: сильнее сглаживание, больше отступ.",
             {"steps": {"cube": True, "humanize": True, "lint": True, "tags": True},
              "fill_mode": False, "adaptive": True, "adjust_cs": True, "pad": 16, "strength": 0.6,
              "challenge": "none"}, author="osu! Studio"),
        make("cube", "Заполнить куб",
             "Растягивает карту на весь квадрат 384×384. Удобно для читаемости на маленьких экранах.",
             {"steps": {"cube": True, "humanize": False, "lint": True, "tags": True},
              "fill_mode": True, "adaptive": True, "adjust_cs": True, "pad": 10, "strength": 0.5,
              "challenge": "none"}, author="osu! Studio"),
        make("humanize", "Мягкая правка",
             "Лёгкая правка: почти все детекторы включены, но коррекция слабая. Не даёт гарантий.",
             {"toggles": {k: True for k in HUM_TOGGLES}, "strength": 0.35, "jitter": 1.0},
             author="osu! Studio"),
        make("humanize", "Средняя правка",
             "Баланс между изменениями и исходной картой. Сравните результат в «Сравнении карт».",
             {"toggles": {k: True for k in HUM_TOGGLES}, "strength": 0.6, "jitter": 2.0},
             author="osu! Studio"),
        make("humanize", "Сильная правка (осторожно)",
             "Много изменений. Проверьте карту глазами: сильная правка может ухудшить ритм.",
             {"toggles": {k: True for k in HUM_TOGGLES}, "strength": 0.9, "jitter": 3.5},
             author="osu! Studio"),
    ]
