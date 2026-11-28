# -*- coding: utf-8 -*-
"""Карта из рисунка: траектория мыши + сетка битов -> .osu.

Алгоритм (детерминированный, без нейросетей):
1. Траектория — список (t_мс, x, y) в координатах поля 512×384.
2. Ноты ставятся на тики сетки битов. Набор делителей и минимальные расстояния
   зависят от уровня сложности.
3. Там, где рисунок продолжается дольше полбита, а сложность позволяет, ставится слайдер.
4. Новое комбо — после паузы или каждые N нот (N зависит от сложности).

Слайдеры прямые (кривые не строятся): это честное упрощение, его видно в настройках.
"""
import bisect
import math
import random

from .stroke import bezier_length, fit_cubic, simplify, smooth

PF_W, PF_H, MARGIN = 512, 384, 16
MIN_TIME_GAP_MS = 60
SLIDER_MIN_PX = 40.0


def profile(diff):
    """Уровень сложности -5..+5 -> параметры генерации. Чем выше, тем плотнее."""
    d = max(-5, min(5, int(round(diff))))
    t = (d + 5) / 10.0   # 0 = самый лёгкий, 1 = самый сложный
    if t < 0.25:
        divisors = (1, 2)
    elif t < 0.5:
        divisors = (1, 2, 4)
    elif t < 0.8:
        divisors = (1, 2, 4, 8)
    else:
        divisors = (1, 2, 4, 8, 16)
    return {
        "diff": d,
        "divisors": divisors,
        "min_gap_px": round(120 - 70 * t, 1),
        "slider_prob": round(0.05 + 0.35 * t, 3),
        "nc_every": int(round(10 - 6 * t)),
        "cs": round(3.4 + 1.6 * t, 1),
        "ar": round(7.5 + 2.0 * t, 1),
        "od": round(6.0 + 3.0 * t, 1),
    }


class Timeline:
    """Траектория с быстрым поиском по времени."""

    def __init__(self, samples):
        self.samples = sorted(samples, key=lambda s: s[0])
        self.times = [s[0] for s in self.samples]

    def __len__(self):
        return len(self.samples)

    @property
    def t0(self):
        return self.times[0]

    @property
    def t1(self):
        return self.times[-1]

    def at(self, t, max_gap):
        """Точка траектории в момент t (линейная интерполяция) или None, если рисунка там нет."""
        i = bisect.bisect_left(self.times, t)
        if i == 0:
            a = b = 0
        elif i >= len(self.times):
            a = b = len(self.times) - 1
        else:
            a, b = i - 1, i
        ta, xa, ya = self.samples[a]
        tb, xb, yb = self.samples[b]
        if min(abs(t - ta), abs(t - tb)) > max_gap:
            return None
        if tb == ta:
            return xa, ya
        f = min(1.0, max(0.0, (t - ta) / (tb - ta)))
        return xa + (xb - xa) * f, ya + (yb - ya) * f


def _clamp(x, y):
    return (min(PF_W - MARGIN, max(MARGIN, x)), min(PF_H - MARGIN, max(MARGIN, y)))


def _ticks(t0, t1, offset, period, divisors):
    ticks = set()
    for div in divisors:
        step = period / div
        m0 = math.floor((t0 - offset) / step) - 1
        m1 = math.ceil((t1 - offset) / step) + 1
        for m in range(m0, m1 + 1):
            ticks.add(round(offset + m * step))
    return sorted(t for t in ticks if t0 <= t <= t1)


def build_notes(samples, bpm, offset_ms, diff=0, seed=1):
    """Возвращает список нот: {'t','x','y','kind','end_t','end_x','end_y','new_combo'}."""
    if len(samples) < 2:
        raise ValueError("Слишком короткий рисунок: нарисуйте хотя бы пару точек")
    if not (20 <= bpm <= 400):
        raise ValueError("BPM должен быть от 20 до 400")
    samples = smooth(sorted(samples, key=lambda s: s[0]), window=5)
    tl = Timeline(samples)
    period = 60000.0 / bpm
    prof = profile(diff)
    rng = random.Random(seed)
    ticks = _ticks(tl.t0, tl.t1, offset_ms, period, prof["divisors"])
    notes, last_xy, last_t, hold_until, combo = [], None, -1e12, -1e12, 0
    for t in ticks:
        if t < hold_until:
            continue
        p = tl.at(t, max_gap=period / 2)
        if p is None:
            continue
        x, y = _clamp(*p)
        if last_xy is not None:
            if t - last_t < MIN_TIME_GAP_MS:
                continue
            if math.hypot(x - last_xy[0], y - last_xy[1]) < prof["min_gap_px"]:
                continue
        pause = last_xy is not None and t - last_t > period
        new_combo = last_xy is None or pause or combo >= prof["nc_every"]
        combo = 1 if new_combo else combo + 1
        note = {"t": t, "x": round(x), "y": round(y), "kind": "circle", "new_combo": new_combo}
        hold_end = t + period * 0.5
        if rng.random() < prof["slider_prob"] and hold_end <= tl.t1:
            end = tl.at(hold_end, max_gap=period / 4)
            if end is not None:
                ex, ey = _clamp(*end)
                chord = math.hypot(ex - x, ey - y)
                if chord >= SLIDER_MIN_PX:
                    dense = [(q[1], q[2]) for q in samples if t <= q[0] <= hold_end]
                    dense = [(x, y)] + dense + [(ex, ey)]
                    simp = simplify([(i, px, py) for i, (px, py) in enumerate(dense)], eps=3.0)
                    ctrl = fit_cubic([(q[1], q[2]) for q in simp], dense=dense)
                    ctrl = [_clamp(*c) for c in ctrl]
                    length = bezier_length(ctrl)
                    if length >= SLIDER_MIN_PX:
                        note.update(kind="slider", end_t=round(hold_end), end_x=round(ctrl[3][0]),
                                    end_y=round(ctrl[3][1]), length=round(length, 2),
                                    ctrl=[(round(c[0]), round(c[1])) for c in ctrl[1:]])
                        hold_until = hold_end + MIN_TIME_GAP_MS
                        last_xy, last_t = (ctrl[3][0], ctrl[3][1]), hold_end
                        notes.append(note)
                        continue
        last_xy, last_t = (x, y), t
        notes.append(note)
    return notes


def build_osu(samples, bpm, offset_ms, audio_name, diff=0, seed=1, title="Drawn map", artist="",
              creator="osu! Studio"):
    """Полный текст .osu и статистика."""
    notes = build_notes(samples, bpm, offset_ms, diff, seed)
    prof = profile(diff)
    period = 60000.0 / bpm
    version = f"Drawn {'+' if prof['diff'] > 0 else ''}{prof['diff']}"
    lines = [
        "osu file format v14", "",
        "[General]", f"AudioFilename: {audio_name}", "Mode: 0", "",
        "[Metadata]", f"Title:{title}", f"Artist:{artist}", f"Creator:{creator}", f"Version:{version}", "",
        "[Difficulty]", f"HPDrainRate:{prof['od'] - 1:.1f}", f"CircleSize:{prof['cs']}",
        f"OverallDifficulty:{prof['od']}", f"ApproachRate:{prof['ar']}", "SliderMultiplier:1.4",
        "SliderTickRate:1", "", "[TimingPoints]", f"{round(offset_ms)},{period:.6f},4,2,1,60,1,0", "",
        "[HitObjects]",
    ]
    for n in notes:
        nc = 4 if n["new_combo"] else 0
        if n["kind"] == "slider":
            pts = "|".join(f"{cx}:{cy}" for cx, cy in n["ctrl"])
            lines.append(f"{n['x']},{n['y']},{n['t']},{2 | nc},0,B|{pts},1,{n['length']},0|0,0:0|0:0,0:0:0:0:")
        else:
            lines.append(f"{n['x']},{n['y']},{n['t']},{1 | nc},0,0:0:0:0:")
    text = "\n".join(lines) + "\n"
    duration = (max(s[0] for s in samples) - min(s[0] for s in samples)) / 1000.0
    stats = {
        "notes": len(notes),
        "sliders": sum(1 for n in notes if n["kind"] == "slider"),
        "density_per_s": round(len(notes) / duration, 2) if duration > 0 else 0.0,
        "profile": prof,
    }
    return text, stats
