# -*- coding: utf-8 -*-
"""Выравнивание нот по сетке битов: ноты, которые чуть уехали от деления, встают на ближайшее деление.

Сдвигаются только объекты, отклонение которых не больше max_shift_ms. Всё, что дальше, остаётся как было:
такие ноты обычно намеренные (синкопы, ручная работа), и тихо их двигать нельзя.
Меняется только время объекта; формы слайдеров и позиции не трогаются.
"""
from .parser import parse_osu

DIVISORS = (1, 2, 4)
MAX_SHIFT_MS = 8.0


def _red_points(text):
    """Все красные точки (время, длина бита) по порядку. Смена темпа — несколько точек."""
    return sorted(((t, bl) for t, bl, uninh in parse_osu(text)["tp"] if uninh and bl > 0), key=lambda x: x[0])


def _beat_at(reds, t):
    """Красная точка, действующая в момент t: последняя с временем не позже t, иначе первая."""
    current = reds[0]
    for point in reds:
        if point[0] <= t:
            current = point
        else:
            break
    return current


def snap_time(t, origin, beat, divisors=DIVISORS, max_shift=MAX_SHIFT_MS):
    """Ближайшее деление бита к времени t. Возвращает (новое_время, сдвиг). Далеко — без изменений."""
    best, best_dist = t, None
    for div in divisors:
        step = beat / div
        cand = origin + round((t - origin) / step) * step
        dist = abs(t - cand)
        if best_dist is None or dist < best_dist:
            best, best_dist = cand, dist
    if best_dist is None or best_dist > max_shift:
        return t, 0.0
    return round(best), round(best - t, 2)


def align_map(text, max_shift=MAX_SHIFT_MS):
    """Возвращает (новый_текст, число_сдвинутых_объектов). Бросает ValueError, если нет красной точки."""
    reds = _red_points(text)
    if not reds:
        raise ValueError("в карте нет красной тайминговой точки: выравнивать не по чему")
    lines = text.split("\n")
    in_hits, moved = False, 0
    for i, line in enumerate(lines):
        stripped = line.rstrip("\r")
        if stripped.startswith("["):
            in_hits = stripped.strip() == "[HitObjects]"
            continue
        if not in_hits or not stripped or "," not in stripped:
            continue
        parts = stripped.split(",")
        if len(parts) < 3:
            continue
        try:
            t = int(parts[2])
        except ValueError:
            continue
        origin, beat = _beat_at(reds, t)
        new_t, shift = snap_time(t, origin, beat, max_shift=max_shift)
        if new_t != t:
            parts[2] = str(new_t)
            # У спиннера конец задан временем (поле 5): сдвигаем его на тот же шаг, чтобы длительность не менялась
            if len(parts) > 5 and int(parts[3]) & 8 and parts[5].strip().lstrip("-").isdigit():
                parts[5] = str(int(parts[5]) + (new_t - t))
            ending = "\r" if line.endswith("\r") else ""
            lines[i] = ",".join(parts) + ending
            moved += 1
    return "\n".join(lines), moved
