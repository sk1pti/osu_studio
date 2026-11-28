# -*- coding: utf-8 -*-
"""Плагины: свои проверки (lint) и преобразования карты (transform).

Файл плагина — обычный .py в папке plugins/ в данных программы. Формат описан в PLUGINS.md.

Безопасность:
* метаданные читаются через разбор кода (ast), плагин НЕ выполняется, пока его не включили;
* первое включение требует подтверждения; доверие привязано к SHA-256 файла;
* если файл изменился, доверие сбрасывается и подтверждение нужно снова;
* ошибка внутри плагина не роняет программу, а попадает в лог.
"""
import ast
import hashlib
import importlib.util
from dataclasses import dataclass, field
from pathlib import Path

from .parser import parse_osu

PLUGIN_API = 1
META_KEYS = ("name", "version", "author", "description", "api")


@dataclass
class PluginInfo:
    file: str
    name: str = ""
    version: str = ""
    author: str = ""
    description: str = ""
    api: int = 0
    error: str = ""
    sha256: str = ""
    has_lint: bool = False
    has_transform: bool = False
    trusted: bool = False
    enabled: bool = False
    extra: dict = field(default_factory=dict)

    @property
    def stem(self):
        return Path(self.file).stem


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def read_meta(path):
    """Читает PLUGIN и наличие функций без выполнения кода файла."""
    src = Path(path).read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(path))
    meta, has_lint, has_transform = None, False, False
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "PLUGIN" for t in node.targets):
            meta = ast.literal_eval(node.value)
        elif isinstance(node, ast.FunctionDef):
            has_lint |= node.name == "lint"
            has_transform |= node.name == "transform"
    if not isinstance(meta, dict):
        raise ValueError("нет словаря PLUGIN = {...}")
    missing = [k for k in META_KEYS if k not in meta]
    if missing:
        raise ValueError("в PLUGIN нет полей: " + ", ".join(missing))
    if meta["api"] != PLUGIN_API:
        raise ValueError(f"плагин для API {meta['api']}, а программа поддерживает {PLUGIN_API}")
    if not (has_lint or has_transform):
        raise ValueError("плагин должен содержать функцию lint(text) и/или transform(text)")
    return meta, has_lint, has_transform


def describe(info, max_desc=110):
    """Строки для таблицы плагинов: заголовок с версией и автором, описание, ошибка (если есть)."""
    if info.error:
        return f"{info.stem}  — ошибка", f"Не включится: {info.error}"
    head = f"{info.name} {info.version}".strip()
    if info.author:
        head += f"  ·  {info.author}"
    desc = " ".join(str(info.description or "").split())
    if len(desc) > max_desc:
        desc = desc[: max_desc - 1].rstrip() + "…"
    return head, desc or "описание не указано"


PLUGIN_TIMEOUT_S = 8.0   # сколько ждать ответа одного плагина, прежде чем сказать «не ответил»


def discover(folder, trusted, enabled):
    """trusted: {stem: sha256}, enabled: set(stem). Возвращает PluginInfo для каждого .py.

    Два плагина с одним именем — второй не включается: иначе непонятно, чей результат в отчёте.
    """
    out, names_taken = [], {}
    folder = Path(folder)
    if not folder.is_dir():
        return out
    for f in sorted(folder.glob("*.py")):
        info = PluginInfo(file=str(f))
        info.sha256 = sha256_file(f)
        try:
            meta, info.has_lint, info.has_transform = read_meta(f)
            info.name, info.version = str(meta["name"]), str(meta["version"])
            info.author, info.description = str(meta["author"]), str(meta["description"])
            info.api = meta["api"]
        except (SyntaxError, ValueError, OSError) as e:
            info.error = str(e)
            info.name = f.stem
        if not info.error and info.name in names_taken:
            info.error = f"имя «{info.name}» уже занято плагином {names_taken[info.name]}"
        elif not info.error:
            names_taken[info.name] = info.stem
        info.trusted = trusted.get(info.stem) == info.sha256
        info.enabled = info.stem in enabled and info.trusted and not info.error
        out.append(info)
    return out


def load_module(info):
    """Загружает плагин. Требует доверия и совпадения хеша — иначе не выполняет."""
    if not info.trusted:
        raise PermissionError("плагин не подтверждён")
    if sha256_file(info.file) != info.sha256:
        raise PermissionError("файл плагина изменился после подтверждения — подтвердите снова")
    spec = importlib.util.spec_from_file_location(f"osu_plugin_{info.stem}", info.file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _call_with_timeout(fn, arg, timeout=None):
    """Вызывает функцию плагина с ограничением по времени. Зависший плагин не блокирует программу.

    Поток плагина нельзя остановить принудительно: он может продолжать работать в фоне, но интерфейс
    не ждёт его. Поэтому такой плагин помечается и его результат отбрасывается.
    """
    from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
    limit = PLUGIN_TIMEOUT_S if timeout is None else timeout
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        return pool.submit(fn, arg).result(timeout=limit)
    except FuturesTimeout:
        raise TimeoutError(f"плагин не ответил за {limit:g} с") from None
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def run_lint(modules, text, timeout=None):
    """modules: [(name, module)]. Возвращает [{level, msg}]. Ошибка или зависание одного плагина
    не влияет на остальные: каждый даёт свою строку в отчёте."""
    out = []
    for name, mod in modules:
        fn = getattr(mod, "lint", None)
        if fn is None:
            continue
        try:
            for item in _call_with_timeout(fn, text, timeout) or []:
                level = item.get("level", "warn")
                if level not in ("ok", "warn", "err"):
                    level = "warn"
                out.append({"level": level, "msg": f"[{name}] {item.get('msg', '')}"})
        except Exception as e:  # noqa: BLE001 — ошибка плагина не должна ронять программу
            out.append({"level": "err", "msg": f"[{name}] ошибка плагина: {e}"})
    return out


def run_transform(modules, text, timeout=None):
    """Применяет transform по очереди. Результат, ломающий карту, отбрасывается.

    Возвращает (новый_текст, [применённые], [сообщения_об_ошибках]).
    """
    applied, errors = [], []
    had_objects = bool(parse_osu(text)["objs"])
    for name, mod in modules:
        fn = getattr(mod, "transform", None)
        if fn is None:
            continue
        try:
            new_text = _call_with_timeout(fn, text, timeout)
            if not isinstance(new_text, str):
                raise TypeError("transform должен вернуть строку")
            if had_objects and not parse_osu(new_text)["objs"]:
                raise ValueError("результат не содержит объектов — изменение отброшено")
            text = new_text
            applied.append(name)
        except Exception as e:  # noqa: BLE001
            errors.append(f"[{name}] {e}")
    return text, applied, errors


# ── Примеры: пишутся в папку плагинов, но НЕ включаются сами ─────────
EXAMPLES = {
    "example_bpm_warning.py": '''# -*- coding: utf-8 -*-
"""Пример: предупреждение, если BPM из первой точки тайминга выглядит подозрительно."""
PLUGIN = {
    "name": "Пример: предупреждение о BPM",
    "version": "1.0",
    "author": "osu! Studio",
    "description": "Предупреждает, если BPM выше 300 или ниже 60.",
    "api": 1,
}

def lint(text):
    in_timing = False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("["):
            in_timing = s == "[TimingPoints]"
            continue
        if in_timing and s and not s.startswith("//"):
            parts = s.split(",")
            try:
                beat_len = float(parts[1])
            except (IndexError, ValueError):
                continue
            if beat_len <= 0:
                return []
            bpm = 60000.0 / beat_len
            if bpm > 300:
                return [{"level": "warn", "msg": f"BPM {bpm:.0f} выше 300 — проверьте timing point"}]
            if bpm < 60:
                return [{"level": "warn", "msg": f"BPM {bpm:.0f} ниже 60 — проверьте timing point"}]
            return [{"level": "ok", "msg": f"BPM {bpm:.0f} в норме"}]
    return []
''',
    "example_shift_hitobjects.py": '''# -*- coding: utf-8 -*-
"""Пример трансформации: сдвигает все объекты [HitObjects] на SHIFT_MS миллисекунд.

Измените SHIFT_MS. 0 — ничего не делать. Тайминговые точки не трогаются.
"""
PLUGIN = {
    "name": "Пример: сдвиг объектов",
    "version": "1.0",
    "author": "osu! Studio",
    "description": "Сдвигает время всех объектов на SHIFT_MS мс.",
    "api": 1,
}

SHIFT_MS = 0

def transform(text):
    if SHIFT_MS == 0:
        return text
    out, in_hits = [], False
    for line in text.split("\\n"):
        s = line.strip()
        if s.startswith("["):
            in_hits = s == "[HitObjects]"
        elif in_hits and s and "," in s:
            parts = s.split(",")
            if len(parts) >= 3:
                parts[2] = str(max(0, int(parts[2]) + SHIFT_MS))
                line = ",".join(parts)
        out.append(line)
    return "\\n".join(out)
''',
}


EXAMPLES["example_difficulty_zones.py"] = """# -*- coding: utf-8 -*-
\"\"\"Тестовый плагин: отмечает сложные места карты для выбранного уровня сложности.

Как пользоваться: включите плагин на странице «Плагины», выберите карту и нажмите «Проверить».
Уровень меняется здесь, в переменной LEVEL: easy, normal, hard, insane или expert.
\"\"\"
import math

PLUGIN = {
    "name": "Тестовый: сложные места по уровню",
    "version": "1.0",
    "author": "osu! Studio",
    "description": "Ищет плотные участки (много нот за окно времени) с порогом для выбранного уровня.",
    "api": 1,
}

LEVEL = "hard"
# Порог «плотно» — нот за окно WINDOW_MS, по уровням
THRESHOLDS = {"easy": 5, "normal": 6, "hard": 7, "insane": 8, "expert": 9}
WINDOW_MS = 2000


def _hit_times(text):
    times, in_hits = [], False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("["):
            in_hits = s == "[HitObjects]"
            continue
        if in_hits and s and "," in s:
            parts = s.split(",")
            try:
                times.append(int(parts[2]))
            except (IndexError, ValueError):
                continue
    return sorted(times)


def lint(text):
    limit = THRESHOLDS.get(LEVEL, THRESHOLDS["normal"])
    times = _hit_times(text)
    if not times:
        return []
    out, reported_until = [], -1
    for i, t in enumerate(times):
        window = [u for u in times[i:] if u <= t + WINDOW_MS]
        if len(window) >= limit and t > reported_until:
            out.append({
                "level": "warn",
                "msg": f"Сложное место ({LEVEL}): {len(window)} нот за {WINDOW_MS // 1000} с, порог {limit}, "
                       f"с {t // 60000}:{(t // 1000) % 60:02d}",
            })
            reported_until = t + WINDOW_MS
    if not out:
        out.append({"level": "ok", "msg": f"Плотных участков для уровня {LEVEL} не найдено"})
    return out


def transform(text):
    # Тестовый плагин ничего не меняет в карте: только проверяет.
    return text
"""

GUARD_CODE = """# --- Защита: плагин работает только внутри osu! Studio ---
if __name__ == "__main__":
    raise SystemExit("Это плагин для osu! Studio. Он запускается из программы: раздел «Плагины», галочка.")
# --- конец защиты ---
"""


def with_guard(source):
    """Вставляет защиту перед первым импортом или объявлением PLUGIN. Повторный вызов ничего не меняет."""
    if "Защита: плагин работает только внутри" in source:
        return source
    lines = source.split("\n")
    for i, line in enumerate(lines):
        if line.startswith(("PLUGIN", "from ", "import ")):
            return "\n".join(lines[:i]) + "\n" + GUARD_CODE + "\n".join(lines[i:])
    return source + "\n" + GUARD_CODE


def write_examples(folder):
    """Кладёт примеры в папку плагинов, если их там ещё нет. Не перезаписывает изменённые пользователем."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for name, src in EXAMPLES.items():
        target = folder / name
        if not target.exists():
            target.write_text(with_guard(src), encoding="utf-8")
            written.append(name)
    return written
