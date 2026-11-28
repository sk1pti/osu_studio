# -*- coding: utf-8 -*-
"""Журнал правок: что делали с картой и когда. В записи только имя файла, без полного пути и содержимого карты."""
import json
import re
import time
from datetime import datetime

from ..config import DATA_ROOT


def _folder():
    return DATA_ROOT / "journal"


def _safe(name):
    return re.sub(r"[^\w\- ]+", "_", str(name)).strip()[:80] or "карта"


def record(map_name, action, details="", now=None):
    """Добавляет запись в журнал карты. Возвращает словарь записи."""
    folder = _folder()
    folder.mkdir(parents=True, exist_ok=True)
    entry = {"ts": int(time.time() if now is None else now), "action": str(action),
             "details": str(details)[:300]}
    with open(folder / f"{_safe(map_name)}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def read(map_name):
    path = _folder() / f"{_safe(map_name)}.jsonl"
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def to_markdown(map_name, entries):
    """Короткий changelog для описания карты: записи сгруппированы по дням, новые сверху."""
    lines = [f"# Журнал правок: {map_name}", ""]
    if not entries:
        lines.append("Правок пока нет.")
        return "\n".join(lines) + "\n"
    by_day = {}
    for e in entries:
        day = datetime.fromtimestamp(e["ts"]).strftime("%d.%m.%Y")
        by_day.setdefault(day, []).append(e)
    for day in sorted(by_day, key=lambda d: datetime.strptime(d, "%d.%m.%Y"), reverse=True):
        lines.append(f"## {day}")
        for e in sorted(by_day[day], key=lambda x: x["ts"], reverse=True):
            when = datetime.fromtimestamp(e["ts"]).strftime("%H:%M")
            tail = f" — {e['details']}" if e["details"] else ""
            lines.append(f"- {when} {e['action']}{tail}")
        lines.append("")
    return "\n".join(lines)
