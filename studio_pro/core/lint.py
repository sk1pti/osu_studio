# -*- coding: utf-8 -*-
"""Линтер валидности .osu: файл читается, структура и метаданные корректны, тайминг разумный.

Игровые вещи (наложения, выход за поле, короткие интервалы, прыжки, скопления) — в core.playability.
Здесь их нет, чтобы одна и та же проблема не попадала в отчёт дважды.
"""
from .io import get_val
from .parser import fmt_t, parse_osu

MAX_LINES_PER_CATEGORY = 10
BPM_MIN, BPM_MAX = 30.0, 300.0
SV_MIN, SV_MAX = 0.4, 3.6          # допустимый SliderMultiplier в osu!


GRID_DIVISORS = (1, 2, 4)   # целый бит, половина, четверть — обычные ритмы карт
GRID_TOLERANCE_MS = 2.0


def _on_grid(offset, beat):
    """Попадает ли смещение от первой точки в одно из делений бита (допуск GRID_TOLERANCE_MS)."""
    for div in GRID_DIVISORS:
        step = beat / div
        dist = abs(offset - round(offset / step) * step)
        if dist <= GRID_TOLERANCE_MS:
            return True
    return False


def _raw_value(text, key):
    """Значение поля как есть, с пробелами по краям (get_val их срезает)."""
    import re
    m = re.search(r"^" + re.escape(key) + r"[ \t]*:(.*)$", text, re.M)
    return m.group(1).rstrip("\r") if m else ""


def lint_osu(text):
    """Возвращает список строк вида «[ОШИБКА] текст» / «[ВНИМАНИЕ] текст» / «[ИНФО] текст»."""
    res, counts = [], {}

    def add(category, level, msg):
        counts[category] = counts.get(category, 0) + 1
        if counts[category] <= MAX_LINES_PER_CATEGORY:
            res.append(f"[{level}] {msg}")
        elif counts[category] == MAX_LINES_PER_CATEGORY + 1:
            res.append(f"[{level}] ...и ещё в категории «{category}»")

    info = parse_osu(text)
    objs = info["objs"]
    if not objs:
        add("Объекты", "ОШИБКА", "Нет хит-объектов")
        return res

    # Тайминг
    tps = sorted(info["tp"], key=lambda x: x[0])
    red = [tp for tp in tps if tp[2]]
    if not red:
        add("Тайминг", "ОШИБКА", "Нет ни одной красной тайминговой точки (uninherited)")
    else:
        t0, beat, _ = red[0]
        if beat <= 0:
            add("Тайминг", "ОШИБКА", f"Первая красная точка с нулевым или отрицательным beatLength ({beat})")
        else:
            bpm = 60000.0 / beat
            if not BPM_MIN <= bpm <= BPM_MAX:
                add("Тайминг", "ВНИМАНИЕ", f"BPM {bpm:.0f} вне разумного диапазона {BPM_MIN:.0f}–{BPM_MAX:.0f}")
            off_grid = 0
            for o in objs:
                if o["kind"] == "spinner":
                    continue
                if not _on_grid(o["t"] - t0, beat):
                    off_grid += 1
            if off_grid > len(objs) * 0.3:
                add("Тайминг", "ВНИМАНИЕ", f"Много нот ({off_grid}) вне основной сетки BPM")
    sm = info.get("sm", 1.4)
    if not SV_MIN <= sm <= SV_MAX:
        add("Тайминг", "ВНИМАНИЕ", f"SliderMultiplier {sm} вне диапазона {SV_MIN}–{SV_MAX}")

    # Структура объектов
    if any(o["t"] < 0 for o in objs):
        add("Структура", "ОШИБКА", "Объекты с отрицательным временем (до начала аудио)")
    for a, b in zip(objs, objs[1:]):
        if b["t"] < a["t"]:
            add("Структура", "ОШИБКА", f"Объекты не отсортированы по времени, около {fmt_t(b['t'])}")
            break
    seen = set()
    for o in objs:
        key = (o["x"], o["y"], o["t"], o["kind"])
        if key in seen:
            add("Структура", "ОШИБКА", f"Дубликат объекта в {fmt_t(o['t'])} ({o['x']},{o['y']})")
        seen.add(key)
    for o in objs:
        if o["kind"] == "slider" and o["len"] <= 0:
            add("Структура", "ОШИБКА", f"Слайдер нулевой длины в {fmt_t(o['t'])}")
    if not (objs[0]["ty"] & 4):
        add("Структура", "ВНИМАНИЕ", "Первый объект карты не начинает новое комбо (New Combo)")

    # Метаданные
    mode = get_val(text, "Mode")
    if mode and mode.strip() != "0":
        add("Метаданные", "ИНФО", f"Режим Mode={mode.strip()}: линтер рассчитан на osu!standard")
    if not get_val(text, "AudioFilename"):
        add("Метаданные", "ОШИБКА", "Не указан AudioFilename")
    for key in ("Title", "Artist", "Creator", "Version"):
        value = get_val(text, key)
        if not value:
            add("Метаданные", "ВНИМАНИЕ", f"Пустое поле {key}")
        elif _raw_value(text, key) != _raw_value(text, key).strip():
            add("Метаданные", "ВНИМАНИЕ", f"Лишние пробелы в начале или конце поля {key}")
    if not get_val(text, "Tags"):
        add("Метаданные", "ВНИМАНИЕ", "Пустое поле Tags: добавьте участников, жанр и язык")
    return res
