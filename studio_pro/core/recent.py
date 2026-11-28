# -*- coding: utf-8 -*-
"""История открытых файлов: путь, время открытия, поиск. Чистая логика, хранение делает вызывающий код.

Формат записи: {"path": str, "opened": unix_time}. Старый формат (голые строки путей) читается и превращается
в новый при первом сохранении.
"""
import os
import time

MAX_RECENT = 50          # в истории больше, чем показывает боковая панель
SIDEBAR_SHOWN = 10       # сколько показывать в выпадающем списке


def normalize(recent):
    """Приводит историю к списку словарей. Старые строки получают время 0 (неизвестно)."""
    out = []
    for item in recent or []:
        if isinstance(item, str):
            out.append({"path": item, "opened": 0})
        elif isinstance(item, dict) and item.get("path"):
            out.append({"path": str(item["path"]), "opened": float(item.get("opened", 0) or 0)})
    return out


def push(recent, path, now=None):
    """Ставит путь первым с текущим временем, убирает дубликат, обрезает до MAX_RECENT."""
    path = str(path)
    stamp = time.time() if now is None else now
    rest = [e for e in normalize(recent) if e["path"] != path]
    return ([{"path": path, "opened": stamp}] + rest)[:MAX_RECENT]


def search(entries, query):
    """Поиск без учёта регистра по имени файла и по пути. Пустой запрос — вся история."""
    q = (query or "").strip().lower()
    if not q:
        return list(entries)
    return [e for e in entries if q in os.path.basename(e["path"]).lower() or q in e["path"].lower()]


def format_date(stamp):
    """Дата открытия в виде «дд.мм.гггг чч:мм». Для старых записей без времени — прочерк."""
    if not stamp:
        return "—"
    return time.strftime("%d.%m.%Y %H:%M", time.localtime(stamp))


def remember(path):
    """Добавляет файл в сохранённую историю (settings.json)."""
    from ..config import load_settings, save_settings
    data = load_settings()
    data["recent_files"] = push(data.get("recent_files") or [], path)
    save_settings(data)
    return data["recent_files"]
