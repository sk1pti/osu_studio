# -*- coding: utf-8 -*-
"""Инструменты для новичков: создать плагин из шаблона, проверить файл, запустить на карте из командной строки."""
import re
import sys
from pathlib import Path

from .plugins import PLUGIN_API, read_meta

TEMPLATE = '''# -*- coding: utf-8 -*-
"""{title}: что этот плагин делает.

Пример использования: положите файл в папку плагинов, включите его на странице «Плагины»,
откройте карту на странице «Линтер» и нажмите «Проверить».
"""
from studio_pro.core.plugin_sdk import bpm, objects, result

PLUGIN = {{
    "name": "{title}",
    "version": "1.0",
    "author": "ваш ник",
    "description": "Коротко, что проверяет плагин.",
    "api": {api},
}}


def lint(text):
    """Вызывается при проверке карты. Верните список замечаний через result(уровень, текст).

    Уровни: "ok" — всё хорошо, "warn" — предупреждение, "err" — ошибка.
    """
    found = []
    value = bpm(text)
    if value is None:
        found.append(result("warn", "не найдена красная тайминговая точка"))
    elif not 60 <= value <= 300:
        found.append(result("warn", f"BPM {{value}} вне диапазона 60–300"))
    notes = [o for o in objects(text) if o["kind"] != "spinner"]
    if len(notes) < 10:
        found.append(result("warn", f"слишком мало нот: {{len(notes)}}"))
    if not found:
        found.append(result("ok", "плагин: замечаний нет"))
    return found


def transform(text):
    """Вызывается при применении трансформаций. Верните текст карты, если ничего не меняете."""
    return text
'''

PLUGIN_API_LINE = PLUGIN_API


def safe_stem(title):
    """Имя файла из названия: латиница, цифры, подчёркивания; кириллица переводится в транслит-подобно «_»."""
    stem = re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_").lower()
    return stem or "my_plugin"


def create_plugin(folder, title):
    """Создаёт файл плагина по шаблону. Возвращает путь. Существующий файл не перезаписывает."""
    title = title.strip()
    if not title:
        raise ValueError("укажите название плагина")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{safe_stem(title)}.py"
    if path.exists():
        raise FileExistsError(f"файл {path.name} уже есть в папке плагинов")
    from .plugins import with_guard
    path.write_text(with_guard(TEMPLATE.format(title=title.replace('"', "'"), api=PLUGIN_API)), encoding="utf-8")
    return path


def check_plugin(path):
    """Проверяет файл плагина без запуска карты. Возвращает список проблем (пустой — всё в порядке)."""
    problems = []
    try:
        meta, has_lint, has_transform = read_meta(path)
    except (SyntaxError, ValueError, OSError) as e:
        return [f"не удалось прочитать PLUGIN: {e}"]
    if not (has_lint or has_transform):
        problems.append("нет функций lint(text) и transform(text) — плагин ничего не сделает")
    if meta.get("api") != PLUGIN_API:
        problems.append(f"api должен быть {PLUGIN_API}")
    if not str(meta.get("name", "")).strip():
        problems.append("name пустой")
    return problems


def run_on_map(path, map_path):
    """Запускает плагин на карте и возвращает список замечаний (для командной строки и тестов)."""
    from .plugins import discover, load_module, run_lint, sha256_file
    p = Path(path)
    info = discover(p.parent, {p.stem: sha256_file(p)}, {p.stem})[0]
    if info.error:
        raise ValueError(info.error)
    mod = load_module(info)
    text = Path(map_path).read_text(encoding="utf-8-sig")
    return run_lint([(info.name, mod)], text)


def main(argv=None):
    """python -m studio_pro.core.plugin_tools check файл.py [карта.osu]"""
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < 2 or args[0] != "check":
        print("Использование: python -m studio_pro.core.plugin_tools check <плагин.py> [карта.osu]")
        return 2
    plugin = args[1]
    problems = check_plugin(plugin)
    if problems:
        print("Проблемы в плагине:")
        for p in problems:
            print("  -", p)
        return 1
    print("Файл плагина в порядке.")
    if len(args) > 2:
        for r in run_on_map(plugin, args[2]):
            print(f"[{r['level']}] {r['msg']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
