# -*- coding: utf-8 -*-
"""Помощники для плагинов: карта разобрана, плагину не нужно читать формат .osu самому.

Использование в плагине:
    from studio_pro.core.plugin_sdk import objects, bpm, result

Все функции принимают текст карты (весь .osu одной строкой) и не меняют его.
"""
from .io import get_val
from .parser import parse_osu
from .playability import slider_end_ms

LEVELS = ("ok", "warn", "err")


def objects(text):
    """Список объектов по времени: {t, end, x, y, kind ('circle'|'slider'|'spinner'), end_x, end_y}."""
    info = parse_osu(text)
    sm = info.get("sm", 1.4)
    out = []
    for o in sorted(info["objs"], key=lambda o: o["t"]):
        kind = o["kind"] if o["kind"] in ("circle", "slider", "spinner") else "circle"
        if kind == "slider":
            end = slider_end_ms(o, info["tp"], sm)
            ex, ey = o["ex"], o["ey"]
        elif kind == "spinner":
            end, ex, ey = o.get("end", o["t"]), o["x"], o["y"]
        else:
            end, ex, ey = o["t"], o["x"], o["y"]
        out.append({"t": o["t"], "end": end, "x": o["x"], "y": o["y"], "kind": kind, "end_x": ex, "end_y": ey})
    return out


def timing_points(text):
    """Тайминг: [{time, beat_length, uninherited}]. Для uninherited beat_length — длина бита в мс."""
    return [{"time": t, "beat_length": bl, "uninherited": bool(u)} for t, bl, u in parse_osu(text)["tp"]]


def bpm(text):
    """BPM по первой красной точке тайминга или None, если её нет."""
    for tp in timing_points(text):
        if tp["uninherited"] and tp["beat_length"] > 0:
            return round(60000.0 / tp["beat_length"], 2)
    return None


def metadata(text):
    """Поля [Metadata]: Title, Artist, Creator, Version, Tags (строки, пробелы срезаны)."""
    return {k: (get_val(text, k) or "").strip() for k in ("Title", "Artist", "Creator", "Version", "Tags")}


def difficulty(text):
    """Числовые параметры сложности: CircleSize, ApproachRate, OverallDifficulty, HPDrainRate, SliderMultiplier."""
    keys = ("CircleSize", "ApproachRate", "OverallDifficulty", "HPDrainRate", "SliderMultiplier")
    out = {}
    for k in keys:
        try:
            out[k] = float(get_val(text, k))
        except (TypeError, ValueError):
            out[k] = None
    return out


def result(level, msg):
    """Замечание в правильном формате. Неизвестный уровень — ошибка разработчика, сразу видна."""
    if level not in LEVELS:
        raise ValueError(f"уровень должен быть одним из {LEVELS}, получено {level!r}")
    return {"level": level, "msg": str(msg)}
