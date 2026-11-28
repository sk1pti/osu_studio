# -*- coding: utf-8 -*-
"""Проверка играбельности с учётом уровня сложности.

Для каждого уровня (easy … expert) свои пороги. Логика: на высоком уровне допускаются более быстрые прыжки,
более короткие интервалы и более плотные скопления, потому что такие карты их содержат. Поэтому лёгкая карта
с прыжком, который на экспертном уровне нормален, получит замечание.
Все пороги — в таблице LEVELS, проверяются тестами. Это измеримые эвристики, а не оценка ощущений игрока:
каждое замечание называет время, величину и порог уровня, чтобы его можно было проверить глазами.
"""
import bisect
import math

from .io import get_val
from .parser import fmt_t, parse_osu

PF_W, PF_H = 512, 384

# Критерии сложных мест по уровням. Чем выше уровень, тем больше допускается скорости и плотности.
#   jump_warn/err — скорость перемещения между нотами, px/мс (1.6 = 1600 px/с);
#   jump_min_px   — перемещения короче не считаются прыжками;
#   short_gap_ms  — интервал между концом одной ноты и началом следующей, который считается слишком коротким;
#   cluster_*     — скопление: столько нот за окно в одной точке.
LEVELS = {
    "easy": {"title": "Лёгкий", "jump_warn": 1.0, "jump_err": 2.0, "jump_min_px": 150.0,
             "short_gap_ms": 90, "cluster_min": 4, "cluster_window_ms": 400,
             "hint": "Лёгкий: резкими считаются перемещения быстрее 1000 px/с, интервалы короче 90 мс"},
    "normal": {"title": "Обычный", "jump_warn": 1.6, "jump_err": 2.8, "jump_min_px": 120.0,
               "short_gap_ms": 60, "cluster_min": 4, "cluster_window_ms": 350,
               "hint": "Обычный: резкими считаются перемещения быстрее 1600 px/с, интервалы короче 60 мс"},
    "hard": {"title": "Сложный", "jump_warn": 2.0, "jump_err": 3.2, "jump_min_px": 100.0,
             "short_gap_ms": 50, "cluster_min": 5, "cluster_window_ms": 300,
             "hint": "Сложный: резкими считаются перемещения быстрее 2000 px/с, интервалы короче 50 мс"},
    "insane": {"title": "Инсейн", "jump_warn": 2.4, "jump_err": 3.6, "jump_min_px": 80.0,
               "short_gap_ms": 40, "cluster_min": 5, "cluster_window_ms": 250,
               "hint": "Инсейн: резкими считаются перемещения быстрее 2400 px/с, интервалы короче 40 мс"},
    "expert": {"title": "Экспертный", "jump_warn": 2.8, "jump_err": 4.0, "jump_min_px": 60.0,
               "short_gap_ms": 30, "cluster_min": 6, "cluster_window_ms": 200,
               "hint": "Экспертный: резкими считаются перемещения быстрее 2800 px/с, интервалы короче 30 мс"},
}
DEFAULT_LEVEL = "normal"


def level_criteria(level):
    """Критерии уровня с проверкой имени. Неизвестный уровень — ошибка, а не тихий откат."""
    if level not in LEVELS:
        raise ValueError(f"неизвестный уровень сложности: {level!r}; доступны: {', '.join(LEVELS)}")
    return LEVELS[level]


def circle_radius(cs):
    """Радиус кружка в пикселях поля по формуле osu!: 54.4 − 4.48 × CS."""
    return 54.4 - 4.48 * float(cs)


def slider_end_ms(obj, timing_points, slider_multiplier):
    """Время окончания слайдера с учётом тайминга: красные точки задают длину бита,
    зелёные (inherited) — множитель скорости. Без точек берётся 500 мс на бит."""
    t = obj["t"]
    beat, sv = 500.0, 1.0
    for tt, bl, uninh in sorted(timing_points):
        if tt > t:
            break
        if uninh:
            beat, sv = bl, 1.0
        elif bl < 0:
            sv = -100.0 / bl
    px_per_ms = slider_multiplier * 100.0 * sv / beat
    if px_per_ms <= 0:
        return t
    return t + obj["len"] * obj["slides"] / px_per_ms


def _spans(objs, tp, sm):
    objs = sorted(objs, key=lambda o: o["t"])
    out = []
    for o in objs:
        if o["kind"] == "spinner":
            continue          # спиннеры не участвуют в проверке интервалов и прыжков
        if o["kind"] == "slider":
            end = slider_end_ms(o, tp, sm)
            out.append({"t": o["t"], "end": end, "x": o["x"], "y": o["y"], "ex": o["ex"], "ey": o["ey"],
                        "kind": "slider"})
        else:
            out.append({"t": o["t"], "end": o["t"], "x": o["x"], "y": o["y"], "ex": o["x"], "ey": o["y"],
                        "kind": "circle"})
    return out


def check(text, level=DEFAULT_LEVEL):
    """Проверка по тексту .osu на выбранном уровне сложности."""
    info = parse_osu(text)
    cs = float(get_val(text, "CircleSize") or 4)
    return analyse(info["objs"], info["tp"], info.get("sm", 1.4), cs, level)


def analyse(objs, tp, sm, cs, level=DEFAULT_LEVEL):
    """Единая проверка играбельности по разобранным объектам. Её используют линтер и пайплайн."""
    crit = level_criteria(level)
    r = circle_radius(cs)
    spans = _spans(objs, tp, sm)
    issues = _bounds(objs)
    max_speed = 0.0
    for a, b in zip(spans, spans[1:]):
        gap = b["t"] - a["end"]
        dist = math.hypot(b["x"] - a["ex"], b["y"] - a["ey"])
        if gap <= 0:   # gap == 0: начало одного совпадает с концом предыдущего, это тоже одновременность
            issues.append(_issue("overlap", "err", b["t"],
                                 f"одновременные объекты ({fmt_t(a['t'])} и {fmt_t(b['t'])})", crit))
            continue
        if gap < crit["short_gap_ms"] and dist > 2 * r:
            issues.append(_issue("short_gap", "warn", b["t"],
                                 f"короткий интервал: {gap:.0f} мс между нотами, их разделяет {dist:.0f} px "
                                 f"(порог уровня — {crit['short_gap_ms']} мс)", crit))
        if dist >= crit["jump_min_px"]:
            speed = dist / max(gap, 1.0)
            max_speed = max(max_speed, speed)
            if speed >= crit["jump_err"]:
                issues.append(_issue("jump", "err", b["t"],
                                     f"прыжок {dist:.0f} px за {gap:.0f} мс = {speed * 1000:.0f} px/с "
                                     f"(порог уровня — {crit['jump_err'] * 1000:.0f} px/с)", crit))
            elif speed >= crit["jump_warn"]:
                issues.append(_issue("jump", "warn", b["t"],
                                     f"резкий прыжок: {dist:.0f} px за {gap:.0f} мс = {speed * 1000:.0f} px/с "
                                     f"(порог уровня — {crit['jump_warn'] * 1000:.0f} px/с)", crit))
    issues += _clusters(spans, r, crit)
    counts = {}
    for i in issues:
        counts[i["code"]] = counts.get(i["code"], 0) + 1
    level_name = "err" if any(i["level"] == "err" for i in issues) else ("warn" if issues else "ok")
    return {"issues": issues, "counts": counts, "max_speed": round(max_speed * 1000), "level": level_name,
            "criteria": crit["hint"]}


def _bounds(objs):
    """Выход за базовое поле 512×384 с запасом на толщину кружка."""
    bad = []
    for o in objs:
        if o["kind"] == "spinner":
            continue
        pts = [(o["x"], o["y"])] + (o.get("pts", [])[1:] if o["kind"] == "slider" else [])
        if any(x < -8 or x > PF_W + 8 or y < -8 or y > PF_H + 8 for x, y in pts):
            bad.append(o["t"])
    if not bad:
        return []
    return [_issue("bounds", "err", bad[0],
                   f"выход за поле 512×384: {len(bad)} об., первый на {fmt_t(bad[0])}", None)]


def _clusters(spans, r, crit):
    """Скопление: cluster_min нот за cluster_window_ms, все в круге диаметром 2r."""
    out, starts = [], [s["t"] for s in spans]
    window = crit["cluster_window_ms"]
    reported_until = -1e12
    for i in range(len(spans)):
        j = bisect.bisect_right(starts, spans[i]["t"] + window)
        group = spans[i:j]
        if len(group) >= crit["cluster_min"]:
            cx = sum(g["x"] for g in group) / len(group)
            cy = sum(g["y"] for g in group) / len(group)
            spread = max(math.hypot(g["x"] - cx, g["y"] - cy) for g in group)
            if spread <= 2 * r and spans[i]["t"] > reported_until:
                out.append(_issue("cluster", "warn", spans[i]["t"],
                                  f"скопление: {len(group)} нот за {window} мс в одной точке "
                                  f"(порог уровня — {crit['cluster_min']} нот)", crit))
                reported_until = spans[i]["t"] + window
    return out


def _issue(code, level, t, msg, crit):
    return {"code": code, "level": level, "t": t, "msg": msg}
