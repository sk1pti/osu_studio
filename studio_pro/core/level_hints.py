# -*- coding: utf-8 -*-
"""Подсказки по уровню сложности: на какой уровень карта проходит и что мешает более лёгкому."""
from .playability import LEVELS, check

ORDER = ["easy", "normal", "hard", "insane", "expert"]
NAMES = {"jump": "резкие прыжки", "short_gap": "короткие интервалы", "cluster": "скопления",
         "overlap": "одновременные объекты", "bounds": "выход за поле"}


def issue_counts(text):
    """Число замечаний по каждому уровню: {уровень: n}."""
    return {lvl: sum(check(text, lvl)["counts"].values()) for lvl in ORDER}


def fit_level(text):
    """Самый лёгкий уровень, на котором карта без замечаний. None, если нет и на экспертном."""
    counts = issue_counts(text)
    for lvl in ORDER:
        if counts[lvl] == 0:
            return lvl
    return None


def hint(text, level):
    """Текст подсказки для выбранного уровня: что именно мешает и где можно поправить."""
    res = check(text, level)
    fit = fit_level(text)
    if not res["issues"]:
        return f"Карта проходит уровень «{LEVELS[level]['title']}» без замечаний."
    parts = []
    for code, n in sorted(res["counts"].items(), key=lambda kv: -kv[1]):
        parts.append(f"{NAMES.get(code, code)}: {n}")
    head = f"Уровень «{LEVELS[level]['title']}»: мешают — " + "; ".join(parts) + "."
    if fit is None:
        return head + " Карта не проходит даже экспертный уровень, поправьте замечания из отчёта."
    if fit == level:
        return head
    return head + f" Без замечаний карта начинается с уровня «{LEVELS[fit]['title']}»."
