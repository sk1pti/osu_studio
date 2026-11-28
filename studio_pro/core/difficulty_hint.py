# -*- coding: utf-8 -*-
"""Эвристика «где карта может быть тяжелее». НЕ калибровано по игрокам.

Пороги — разумные стартовые значения, их легко менять здесь. Результат показывает
участки с повышенной плотностью, скоростью прыжков и резкими сменами направления.
Это подсказка, где посмотреть глазами, а не оценка сложности или точности игрока.
"""
import math

from .parser import parse_osu, fmt_t

WINDOW_MS = 2000
STEP_MS = 1000
DENSE_PER_SEC = 6.0        # объектов в секунду
FAST_PX_PER_SEC = 600.0    # средняя скорость перемещения между нотами
SHARP_TURN_DEG = 120.0     # угол между соседними перемещениями


def _segments_flags(objs, start, end):
    win = [o for o in objs if start <= o["t"] < end and o["kind"] != "spinner"]
    if len(win) < 3:
        return []
    reasons = []
    density = len(win) / (WINDOW_MS / 1000.0)
    if density >= DENSE_PER_SEC:
        reasons.append(f"плотность {density:.1f} ноты/с")
    speeds, turns, prev_vec = [], 0, None
    for a, b in zip(win, win[1:]):
        gap = b["t"] - a["t"]
        dx, dy = b["x"] - a["ex"], b["y"] - a["ey"]
        dist = math.hypot(dx, dy)
        if gap > 0 and dist > 0:
            speeds.append(dist / (gap / 1000.0))
        vec = (dx, dy)
        if prev_vec and (dist > 0) and (math.hypot(*prev_vec) > 0):
            cosang = max(-1.0, min(1.0, (vec[0] * prev_vec[0] + vec[1] * prev_vec[1])
                                   / (dist * math.hypot(*prev_vec))))
            if math.degrees(math.acos(cosang)) >= SHARP_TURN_DEG:
                turns += 1
        prev_vec = vec
    if speeds:
        avg = sum(speeds) / len(speeds)
        if avg >= FAST_PX_PER_SEC and density >= 3:
            reasons.append(f"быстрые перемещения ~{avg:.0f} px/с")
    if turns >= 3:
        reasons.append(f"{turns} резких поворотов")
    return reasons


def hint_segments(text):
    objs = sorted(parse_objs(text), key=lambda o: o["t"])
    if not objs:
        return []
    end_t = objs[-1]["t"] + STEP_MS
    raw = []
    start = objs[0]["t"]
    while start < end_t:
        reasons = _segments_flags(objs, start, start + WINDOW_MS)
        if reasons:
            raw.append({"start": start, "end": start + WINDOW_MS, "reasons": reasons})
        start += STEP_MS
    merged = []
    for seg in raw:
        if merged and seg["start"] <= merged[-1]["end"]:
            merged[-1]["end"] = max(merged[-1]["end"], seg["end"])
            for r in seg["reasons"]:
                if r not in merged[-1]["reasons"]:
                    merged[-1]["reasons"].append(r)
        else:
            merged.append(dict(seg, reasons=list(seg["reasons"])))
    return merged


def parse_objs(text):
    return parse_osu(text)["objs"]


def format_hints(segs):
    if not segs:
        return [("ok", "Заметных участков повышенной сложности не найдено (эвристика)")]
    out = [("warn", f"Участки для внимания (эвристика, не калибровано): {len(segs)}")]
    for s in segs[:12]:
        out.append(("warn", f"{fmt_t(s['start'])}–{fmt_t(s['end'])}: " + "; ".join(s["reasons"])))
    return out
