# -*- coding: utf-8 -*-
"""Переводы интерфейса. Язык выбирается в настройках и применяется при следующем запуске.

Сейчас переведены навигация, боковая панель, статус-бар и страница настроек.
Остальные страницы пока на русском: их строки можно переводить постепенно, добавляя ключи сюда.
"""
LANGS = {"ru": "Русский", "en": "English"}

_STR = {
    "ru": {
        "ui.workspace": "РАБОЧАЯ ОБЛАСТЬ",
        "ui.recent": "НЕДАВНИЕ",
        "ui.history": "История…",
        "ui.recent_empty": "пока пусто",
        "ui.check_updates": "Проверить обновления",
        "ui.theme_to_light": "Светлая тема",
        "ui.theme_to_dark": "Тёмная тема",
        "ui.theme_saved": "Тема сохранена. Перезапустите программу, чтобы применить",
        "ui.ready": "Готово к работе",
        "ui.no_track": "нет трека",
        "ui.folders": "Папки",
        "nav.humanize": "Хуманизатор ИИ", "sub.humanize": "Очеловечить .osu / .osz",
        "nav.cube": "Лвл-Куб 1:1", "sub.cube": "Квадратное поле 384×384",
        "nav.build": "Сборщик сета", "sub.build": "Упаковка в .osz",
        "nav.search": "Поиск карт", "sub.search": "osu! API · каталог",
        "nav.plugins": "Плагины", "sub.plugins": "Свои проверки и правки",
        "nav.diff": "Сравнение карт", "sub.diff": "Что изменилось между версиями",
        "nav.presets": "Пресеты", "sub.presets": "Настройки одним кликом",
        "nav.analysis": "Анализ карты", "sub.analysis": "Сетка, участки, ритм",
        "nav.tracks": "Треки", "sub.tracks": "Музыка из ваших карт",
        "nav.draw": "Рисовать карту", "sub.draw": "Ведите мышкой — карта по биту",
        "nav.skins": "Скины", "sub.skins": "Коллекция .osk, превью",
        "nav.lazer": "Лазер", "sub.lazer": "Свои файлы из lazer, Rate, карточка",
        "nav.wizard": "Мастер", "sub.wizard": "Карта → настройка → .osz → итог",
        "nav.community": "Сообщество", "sub.community": "Плагины, пресеты, правила",
        "nav.lint": "Линтер", "sub.lint": "Проверка ошибок",
        "nav.ref": "Референсы", "sub.ref": "Извлечь .osu из .osz",
        "nav.tags": "Теги", "sub.tags": "Метаданные и описание",
        "nav.rules": "Рейт-правила", "sub.rules": "Упрощённые критерии osu!",
        "nav.settings": "Настройки", "sub.settings": "Язык, разделы, запуск",
        "nav.check": "Проверка", "sub.check": "Линтер, правила, анализ, сравнение",
        "nav.music": "Музыка", "sub.music": "Треки и рисование карты",
        "nav.ext": "Расширения", "sub.ext": "Плагины, поиск, сообщество",
        "settings.title": "Настройки",
        "settings.subtitle": "Язык, видимость разделов и поведение при запуске",
        "settings.language": "Язык",
        "settings.language_hint": "Применится после перезапуска программы",
        "settings.save": "Сохранить язык",
        "settings.sections": "Разделы в меню",
        "settings.sections_hint": "Скрытые разделы не удаляются, их можно вернуть здесь",
        "settings.startup": "Запуск",
        "settings.splash": "Заставка при запуске",
        "settings.music": "Включать музыку после заставки",
        "settings.updates": "Проверять обновления при запуске",
        "settings.saved": "Настройки сохранены",
        "settings.restart_needed": "Язык сохранён. Перезапустите программу, чтобы применить",
        "settings.mode": "Режим работы",
        "settings.api_title": "Ключи osu! API",
        "settings.api_hint": "client_id и client_secret из настроек вашего OAuth-приложения на osu.ppy.sh",
        "settings.api_save": "Сохранить ключи",
        "settings.api_check": "Проверить",
        "settings.api_clear": "Удалить ключи",
        "settings.api_saved": "Ключи сохранены",
        "settings.api_cleared": "Ключи удалены",
        "settings.api_need_both": "Нужны и client_id, и client_secret",
        "settings.mode_hint": "Какие разделы показывать. Смена режима заменяет ручной выбор разделов",
        "mode.player": "Игрок / Тренировка",
        "mode.mapper": "Маппер / Полировка",
        "mode.challenge": "Челленджи / Куб и Арт",
        "mode.pro": "Полный комбайн",
    },
    "en": {
        "ui.workspace": "WORKSPACE",
        "ui.recent": "RECENT",
        "ui.history": "History…",
        "ui.recent_empty": "nothing yet",
        "ui.check_updates": "Check for updates",
        "ui.theme_to_light": "Light theme",
        "ui.theme_to_dark": "Dark theme",
        "ui.theme_saved": "Theme saved. Restart the app to apply it",
        "ui.ready": "Ready",
        "ui.no_track": "no track",
        "ui.folders": "Folders",
        "nav.humanize": "Humanizer", "sub.humanize": "Make .osu / .osz less robotic",
        "nav.cube": "Cube 1:1", "sub.cube": "Square playfield 384×384",
        "nav.build": "Set builder", "sub.build": "Pack into .osz",
        "nav.search": "Map search", "sub.search": "osu! API · catalogue",
        "nav.plugins": "Plugins", "sub.plugins": "Your own checks and edits",
        "nav.diff": "Map diff", "sub.diff": "What changed between versions",
        "nav.presets": "Presets", "sub.presets": "Settings in one click",
        "nav.analysis": "Map analysis", "sub.analysis": "Grid, hotspots, rhythm",
        "nav.tracks": "Tracks", "sub.tracks": "Music from your maps",
        "nav.draw": "Draw a map", "sub.draw": "Move the mouse — the map follows the beat",
        "nav.skins": "Skins", "sub.skins": "Collection of .osk, preview",
        "nav.lazer": "Lazer", "sub.lazer": "Your lazer files, Rate, session card",
        "nav.wizard": "Wizard", "sub.wizard": "Map → tune → .osz → result",
        "nav.community": "Community", "sub.community": "Plugins, presets, rules",
        "nav.lint": "Linter", "sub.lint": "Find errors",
        "nav.ref": "References", "sub.ref": "Extract .osu from .osz",
        "nav.tags": "Tags", "sub.tags": "Metadata and description",
        "nav.rules": "Rank rules", "sub.rules": "Simplified osu! criteria",
        "nav.settings": "Settings", "sub.settings": "Language, sections, startup",
        "nav.check": "Checks", "sub.check": "Linter, rules, analysis, comparison",
        "nav.music": "Music", "sub.music": "Tracks and drawing",
        "nav.ext": "Extensions", "sub.ext": "Plugins, search, community",
        "settings.title": "Settings",
        "settings.subtitle": "Language, section visibility and startup behaviour",
        "settings.language": "Language",
        "settings.language_hint": "Applied after restarting the app",
        "settings.save": "Save language",
        "settings.sections": "Sections in the menu",
        "settings.sections_hint": "Hidden sections are not deleted, you can show them again here",
        "settings.startup": "Startup",
        "settings.splash": "Splash screen on start",
        "settings.music": "Play music after the splash",
        "settings.updates": "Check for updates on start",
        "settings.saved": "Settings saved",
        "settings.restart_needed": "Language saved. Restart the app to apply it",
        "settings.mode": "Work mode",
        "settings.api_title": "osu! API keys",
        "settings.api_hint": "client_id and client_secret from your OAuth application on osu.ppy.sh",
        "settings.api_save": "Save keys",
        "settings.api_check": "Check",
        "settings.api_clear": "Delete keys",
        "settings.api_saved": "Keys saved",
        "settings.api_cleared": "Keys deleted",
        "settings.api_need_both": "Both client_id and client_secret are needed",
        "settings.mode_hint": "Which sections to show. Changing the mode replaces manual section choices",
        "mode.player": "Player / Training",
        "mode.mapper": "Mapper / Polish",
        "mode.challenge": "Challenges / Cube & Art",
        "mode.pro": "Full toolkit",
    },
}

_current = "ru"


def set_lang(code):
    global _current
    _current = code if code in _STR else "ru"


def current():
    return _current


def t(key):
    """Строка на текущем языке; если перевода нет — русский; если и его нет — сам ключ."""
    return _STR.get(_current, {}).get(key) or _STR["ru"].get(key) or key


def missing(lang):
    """Ключи, которых нет в языке относительно русского (для проверки полноты)."""
    return sorted(set(_STR["ru"]) - set(_STR.get(lang, {})))
