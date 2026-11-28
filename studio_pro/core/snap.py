# -*- coding: utf-8 -*-
"""Проверка привязки объектов к сетке тайминга (snap).

Сетка строится от красных (uninherited) тайминговых точек: тик = beatLength / делитель.
Объект считается привязанным, если отстоит от тика не дальше порога (по умолчанию 3 мс).
"""
import bisect

from .parser import parse_osu, fmt_t

DIVISORS = (1, 2, 3, 4, 6, 8, 12, 16)


def red_points(text):
    """[(time_ms, beat_length_ms)] для красных тайминговых точек, по времени."""
    out, in_sec = [], False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("["):
            in_sec = s == "[TimingPoints]"
            continue
        if not in_sec or not s or s.startswith("//"):
            continue
        parts = s.split(",")
        try:
            t, beat = float(parts[0]), float(parts[1])
            uninherited = len(parts) < 7 or parts[6].strip() == "1"
        except (ValueError, IndexError):
            continue
        if uninherited and beat > 0:
            out.append((t, beat))
    return sorted(out)


def snap_report(text, threshold_ms=3.0):
    points = red_points(text)
    if not points:
        return {"error": "в карте нет красных тайминговых точек"}
    times = [p[0] for p in points]
    objs = parse_osu(text)["objs"]
    per_div = {d: 0 for d in DIVISORS}
    off, total = [], 0
    for o in objs:
        t = o["t"]
        i = max(0, bisect.bisect_right(times, t) - 1)
        base, beat = points[i]
        best_err, chosen = None, None
        for d in DIVISORS:
            tick = beat / d
            k = round((t - base) / tick)
            err = abs((t - base) - k * tick)
            if best_err is None or err < best_err:
                best_err = err
            if err <= threshold_ms and chosen is None:
                chosen = d
        total += 1
        if chosen is not None:
            per_div[chosen] += 1
        else:
            off.append({"t": t, "err_ms": round(best_err, 1)})
    snapped = total - len(off)
    return {
        "total": total,
        "snapped": snapped,
        "snapped_ratio": round(snapped / total, 3) if total else 1.0,
        "per_divisor": {d: c for d, c in per_div.items() if c},
        "off_grid": off,
        "threshold_ms": threshold_ms,
    }


def format_report(rep):
    if "error" in rep:
        return [("err", rep["error"])]
    lines = [("info", f"Привязано к сетке: {rep['snapped']} из {rep['total']} ({rep['snapped_ratio'] * 100:.1f}%), "
                       f"порог {rep['threshold_ms']:.0f} мс")]
    if rep["per_divisor"]:
        lines.append(("ok", "По делителям: " + ", ".join(f"1/{d}: {c}" for d, c in rep["per_divisor"].items())))
    if rep["off_grid"]:
        lines.append(("warn", f"Вне сетки: {len(rep['off_grid'])}"))
        for o in rep["off_grid"][:10]:
            lines.append(("warn", f"  {fmt_t(o['t'])} — отклонение {o['err_ms']} мс"))
        if len(rep["off_grid"]) > 10:
            lines.append(("warn", f"  и ещё {len(rep['off_grid']) - 10}"))
    else:
        lines.append(("ok", "Все объекты на сетке"))
    return lines
