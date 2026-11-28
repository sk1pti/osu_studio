# -*- coding: utf-8 -*-
"""Геометрия штриха: сглаживание, упрощение, подгонка кривой Безье, черновики, кривая плотности."""
import json
import math
from pathlib import Path


def smooth(samples, window=5):
    """Скользящее среднее по координатам (время не трогаем). Окно нечётное; 1 = без сглаживания."""
    if window <= 1 or len(samples) < 3:
        return list(samples)
    half = window // 2
    out = []
    n = len(samples)
    for i in range(n):
        lo, hi = max(0, i - half), min(n, i + half + 1)
        xs = [samples[k][1] for k in range(lo, hi)]
        ys = [samples[k][2] for k in range(lo, hi)]
        out.append((samples[i][0], sum(xs) / len(xs), sum(ys) / len(ys)))
    return out


def _seg_dist(p, a, b):
    ax, ay = a[1], a[2]
    bx, by = b[1], b[2]
    px, py = p[1], p[2]
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def simplify(samples, eps=4.0):
    """Алгоритм Рамера–Дугласа–Пекера. Сохраняет первую и последнюю точку и их время."""
    if len(samples) < 3:
        return list(samples)
    keep = [False] * len(samples)
    keep[0] = keep[-1] = True
    stack = [(0, len(samples) - 1)]
    while stack:
        lo, hi = stack.pop()
        dmax, idx = 0.0, None
        for i in range(lo + 1, hi):
            d = _seg_dist(samples[i], samples[lo], samples[hi])
            if d > dmax:
                dmax, idx = d, i
        if idx is not None and dmax > eps:
            keep[idx] = True
            stack.append((lo, idx))
            stack.append((idx, hi))
    return [s for s, k in zip(samples, keep) if k]


def polyline_length(points):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:]))


def _tangent_from(dense, origin, chord, reverse=False):
    """Направление у конца кривой по плотному рисунку: первая точка дальше 4% хорды от конца."""
    seq = list(reversed(dense)) if reverse else dense
    for q in seq[1:]:
        if math.hypot(q[0] - origin[0], q[1] - origin[1]) >= max(4.0, 0.04 * chord):
            return (q[0] - origin[0], q[1] - origin[1]) if not reverse else (origin[0] - q[0], origin[1] - q[1])
    return None


def fit_cubic(points, dense=None):
    """Кубическая Безье от первой до последней точки.

    points — упрощённые вершины (x, y); dense — плотный рисунок (x, y) для точных касательных.
    Возвращает 4 контрольные точки [P0, P1, P2, P3].
    """
    p0, p3 = points[0], points[-1]
    chord = math.hypot(p3[0] - p0[0], p3[1] - p0[1])
    if len(points) < 3 or chord < 1e-6:
        return [p0, (p0[0] + (p3[0] - p0[0]) / 3, p0[1] + (p3[1] - p0[1]) / 3),
                (p0[0] + 2 * (p3[0] - p0[0]) / 3, p0[1] + 2 * (p3[1] - p0[1]) / 3), p3]
    t0 = (points[1][0] - p0[0], points[1][1] - p0[1])
    t1 = (p3[0] - points[-2][0], p3[1] - points[-2][1])
    if dense and len(dense) > 2:
        # Точное направление на концах — по плотному рисунку, а не по упрощённым отрезкам
        d0 = _tangent_from(dense, p0, chord)
        d1 = _tangent_from(dense, p3, chord, reverse=True)
        if d0 is not None:
            t0 = d0
        if d1 is not None:
            t1 = d1
    n0 = math.hypot(*t0) or 1.0
    n1 = math.hypot(*t1) or 1.0
    # Поворот касательной = центральный угол дуги. Для дуги окружности длина ручки
    # h = 4/3 * r * tg(θ/4); при θ→0 это хорда/3 (прямая), поэтому полуокружность тоже ложится.
    cos_turn = max(-1.0, min(1.0, (t0[0] * t1[0] + t0[1] * t1[1]) / (n0 * n1)))
    theta = math.acos(cos_turn)
    if theta < 1e-3:
        h = chord / 3.0
    else:
        r = chord / (2.0 * math.sin(min(theta, math.pi - 1e-6) / 2.0))
        h = 4.0 / 3.0 * r * math.tan(theta / 4.0)
    p1 = (p0[0] + t0[0] / n0 * h, p0[1] + t0[1] / n0 * h)
    p2 = (p3[0] - t1[0] / n1 * h, p3[1] - t1[1] / n1 * h)
    return [p0, p1, p2, p3]


def bezier_point(ctrl, t):
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = ctrl
    u = 1 - t
    a, b, c, d = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
    return a * x0 + b * x1 + c * x2 + d * x3, a * y0 + b * y1 + c * y2 + d * y3


def bezier_sample(ctrl, n=32):
    return [bezier_point(ctrl, i / n) for i in range(n + 1)]


def bezier_length(ctrl, n=64):
    return polyline_length(bezier_sample(ctrl, n))


def max_deviation(points, ctrl, n=64):
    """Насколько далеко кривая уходит от исходного штриха (макс. расстояние до ближайшей точки)."""
    curve = bezier_sample(ctrl, n)
    worst = 0.0
    for p in points:
        worst = max(worst, min(math.hypot(p[0] - c[0], p[1] - c[1]) for c in curve))
    return worst


# ── Черновики ─────────────────────────────────────────────────────────
def save_draft(path, strokes, meta=None):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    data = {"version": 1, "meta": meta or {}, "strokes": [[list(s) for s in st] for st in strokes]}
    Path(path).write_text(json.dumps(data), encoding="utf-8")


def load_draft(path):
    """Возвращает (strokes, meta) или ([], {}) если файла нет или он повреждён."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        strokes = [[tuple(map(float, s)) for s in st] for st in data["strokes"]]
        return strokes, data.get("meta", {})
    except (OSError, ValueError, KeyError, TypeError):
        return [], {}


# ── Кривая плотности ──────────────────────────────────────────────────
def density_curve(times_ms, window_ms=4000, step_ms=1000):
    """Нот в окне: список (центр_окна_мс, число_нот). Для графика сложности по времени."""
    if not times_ms:
        return []
    ts = sorted(times_ms)
    t0, t1 = ts[0], ts[-1]
    if t1 - t0 < window_ms:
        # Короче окна: одно окно на весь рисунок, без обрезанных хвостов
        return [((t0 + t1) / 2, len(ts))]
    out, start = [], t0
    # Только полные окна: обрезанный конец штриха не должен выглядеть как спад плотности
    while start + window_ms <= t1:
        end = start + window_ms
        count = sum(1 for t in ts if start <= t < end)
        out.append((start + window_ms / 2, count))
        start += step_ms
    return out
