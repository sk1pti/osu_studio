# -*- coding: utf-8 -*-
"""Чеклист «похоже на готовую к модерации карту».

ВАЖНО: это эвристики для самопроверки, а не официальные правила ranking criteria.
Пороги подобраны по типичным жалобам модераторов; их можно менять здесь.
"""
from .io import get_val
from .parser import parse_osu, fmt_t
from . import playability

MIN_SLIDER_PX = 18.0    # слайдер короче этого похож на «жёлтую ноту»
SPINNER_MIN_MS = 1000   # спиннер короче этого — подозрительно
MIN_OBJECTS = 10        # карта с меньшим числом нот почти наверняка неполная


def _item(level, code, msg, t=None):
    return {"level": level, "code": code, "msg": msg, "t": t}


def ranking_checklist(text, level="normal"):
    """Возвращает список замечаний: {level: 'err'|'warn'|'info', code, msg, t}."""
    info = parse_osu(text)
    objs = info["objs"]
    out = []

    if len(objs) < MIN_OBJECTS:
        out.append(_item("warn", "size", f"Всего {len(objs)} объектов — для дифа это мало"))

    # Прыжки, короткие интервалы, скопления и наложения — из общей проверки играбельности
    for item in playability.check(text, level)["issues"]:
        out.append(_item(item["level"], item["code"], item["msg"], item["t"]))

    # Короткие слайдеры и длинные/короткие спиннеры
    for o in objs:
        if o["kind"] == "slider" and o["len"] < MIN_SLIDER_PX:
            out.append(_item("warn", "slider", f"{fmt_t(o['t'])} — слайдер короче {MIN_SLIDER_PX:.0f}px", o["t"]))
        if o["kind"] == "spinner" and o["end"] - o["t"] < SPINNER_MIN_MS:
            out.append(_item("warn", "spinner", f"{fmt_t(o['t'])} — спиннер короче {SPINNER_MIN_MS} мс", o["t"]))

    # Диапазоны сложности
    ranges = {"CircleSize": (0, 10), "ApproachRate": (0, 10), "OverallDifficulty": (0, 10), "HPDrainRate": (0, 10)}
    for key, (lo, hi) in ranges.items():
        raw = get_val(text, key)
        try:
            v = float(raw)
        except (TypeError, ValueError):
            out.append(_item("err", "diff", f"Не задано значение {key}"))
            continue
        if not lo <= v <= hi:
            out.append(_item("err", "diff", f"{key}={v} вне диапазона {lo}–{hi}"))

    # Метаданные для публикации
    if not get_val(text, "AudioFilename"):
        out.append(_item("err", "meta", "Не указан AudioFilename"))
    if not get_val(text, "Creator"):
        out.append(_item("err", "meta", "Не указан Creator"))

    return out


def summary(items):
    """Итог: 'ok' если замечаний нет, иначе самый строгий уровень."""
    if not items:
        return "ok"
    levels = {i["level"] for i in items}
    return "err" if "err" in levels else "warn"
