# -*- coding: utf-8 -*-
"""Режимы работы студии: какие разделы показывать и какие шаги рекомендовать.

Режим не удаляет страницы: он задаёт, какие вкладки видны. Скрытые разделы работают как раньше,
их можно вернуть в настройках. Смена режима заменяет список скрытых разделов (hidden_pages).
"""

DEFAULT_MODE = "pro"

# Все вкладки (листья меню). Проверяется тестом против ui/app.py, чтобы список не разъехался.
ALL_LEAF = ["humanize", "cube", "lint", "rules", "analysis", "diff", "build", "tags", "ref",
            "tracks", "draw", "lazer", "wizard", "plugins", "search", "community", "skins", "presets", "settings"]

MODES = {
    "player": {
        "title_key": "mode.player",
        "visible": ["lazer", "tracks", "wizard", "build", "presets", "settings"],
        "steps": ["Извлечь файлы из lazer", "Rate или нарезка фрагмента", "Собрать тренировочный .osz",
                  "Карточка итогов"],
    },
    "mapper": {
        "title_key": "mode.mapper",
        "visible": ["humanize", "lint", "rules", "analysis", "diff", "build", "tags", "ref", "presets", "settings"],
        "steps": ["Открыть карту", "Проверить линтером и правилами", "Поправить хуманизацией",
                  "Сравнить версии", "Собрать .osz"],
    },
    "challenge": {
        "title_key": "mode.challenge",
        "visible": ["cube", "draw", "skins", "wizard", "settings"],
        "steps": ["Выбрать поле 1:1", "Нарисовать или подогнать", "Быстрый экспорт", "Карточка"],
    },
    "pro": {
        "title_key": "mode.pro",
        "visible": None,          # все разделы
        "steps": ["Карта", "Настройка", "Сборка", "Итог"],
    },
}


def normalize_mode(value):
    """Неизвестный или пустой режим — полный комбайн, как было раньше."""
    return value if value in MODES else DEFAULT_MODE


def mode_hidden(mode, default_hidden=()):
    """Множество скрытых вкладок для режима."""
    mode = normalize_mode(mode)
    visible = MODES[mode]["visible"]
    if visible is None:
        return set(default_hidden)
    return (set(ALL_LEAF) - set(visible)) - {"settings"}


def recommended_steps(mode):
    return list(MODES[normalize_mode(mode)]["steps"])
