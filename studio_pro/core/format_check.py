# -*- coding: utf-8 -*-
"""Проверка структуры .osu по правилам формата, которые мы знаем.

ВАЖНО: это не проверка совместимости с игрой. Карта может пройти эти правила и всё равно не открыться
или работать иначе в lazer или stable. Проверяются только формальные вещи: поля, типы, допустимые значения.
"""
KNOWN_SECTIONS = {"General", "Editor", "Metadata", "Difficulty", "Events", "TimingPoints", "Colours", "HitObjects"}
CURVE_TYPES = {"L", "P", "B", "C"}
CIRCLE, SLIDER, SPINNER, HOLD = 1, 2, 8, 128


def check_format(text):
    """Возвращает список (уровень, строка, сообщение). Пустой список — структура в порядке."""
    problems = []
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or not lines[0].startswith("osu file format v"):
        problems.append(("err", 1, "нет заголовка «osu file format v…» в первой строке"))
    section, seen = None, set()
    for n, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        if line.startswith("["):
            section = line.strip("[]")
            if section not in KNOWN_SECTIONS:
                problems.append(("warn", n, f"неизвестный раздел [{section}]"))
            seen.add(section)
            continue
        if section == "TimingPoints":
            problems += _check_timing(line, n)
        elif section == "HitObjects":
            problems += _check_object(line, n)
    if "HitObjects" not in seen:
        problems.append(("err", 0, "нет раздела [HitObjects]"))
    if "TimingPoints" not in seen:
        problems.append(("err", 0, "нет раздела [TimingPoints]"))
    return problems


def _check_timing(line, n):
    out = []
    parts = line.split(",")
    if len(parts) < 2:
        return [("err", n, "тайминговая точка: меньше двух полей")]
    try:
        float(parts[0])
        beat = float(parts[1])
    except ValueError:
        return [("err", n, "тайминговая точка: время или длина бита не число")]
    uninherited = parts[6].strip() == "1" if len(parts) > 6 else True
    if uninherited and beat <= 0:
        out.append(("err", n, f"красная точка с длиной бита {beat} (должна быть больше нуля)"))
    return out


def _check_object(line, n):
    parts = line.split(",")
    if len(parts) < 5:
        return [("err", n, f"объект: нужно не меньше 5 полей, есть {len(parts)}")]
    try:
        x, y, t, typ = int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])
    except ValueError:
        return [("err", n, "объект: координаты, время или тип не целые числа")]
    out = []
    if t < 0:
        out.append(("err", n, f"объект с отрицательным временем {t}"))
    if not (0 <= x <= 512 and 0 <= y <= 384):
        out.append(("warn", n, f"объект вне базового поля: {x},{y}"))
    kinds = [bit for bit in (CIRCLE, SLIDER, SPINNER, HOLD) if typ & bit]
    if len(kinds) != 1:
        out.append(("err", n, f"объект: тип {typ} должен быть ровно одним из кружок/слайдер/спиннер/холд"))
        return out
    if typ & SLIDER:
        if len(parts) < 8:
            out.append(("err", n, "слайдер: нужны поля кривой, повторов и длины"))
            return out
        curve = parts[5].split("|")[0]
        if curve not in CURVE_TYPES:
            out.append(("err", n, f"слайдер: неизвестный тип кривой «{curve}»"))
        try:
            repeats, length = int(parts[6]), float(parts[7])
        except ValueError:
            out.append(("err", n, "слайдер: повторы или длина не число"))
        else:
            if repeats < 1:
                out.append(("err", n, f"слайдер: повторов {repeats}, должно быть не меньше 1"))
            if length <= 0:
                out.append(("err", n, f"слайдер нулевой или отрицательной длины ({length})"))
    if typ & SPINNER:
        try:
            end = int(parts[5])
        except (IndexError, ValueError):
            out.append(("err", n, "спиннер: нет времени окончания"))
        else:
            if end <= t:
                out.append(("err", n, f"спиннер заканчивается раньше, чем начинается ({end} ≤ {t})"))
    return out
