# -*- coding: utf-8 -*-
"""Отчёт в Markdown: удобно вставить в описание карты или отправить модератору."""
import datetime

LEVEL_MARK = {"ok": "✅", "warn": "⚠️", "err": "❌", "manual": "🔘", "info": "ℹ️"}


def to_markdown(title, items, source=""):
    """items: [(level, text)]. Возвращает текст Markdown."""
    stamp = datetime.date.today().isoformat()
    lines = [f"# {title}", "", f"- Дата: {stamp}"]
    if source:
        lines.append(f"- Файл: `{source}`")
    lines += ["", "| | Проверка |", "|---|---|"]
    for level, text in items:
        mark = LEVEL_MARK.get(level, "•")
        lines.append(f"| {mark} | {text.replace('|', '/')} |")
    if not items:
        lines.append("| ✅ | Замечаний нет |")
    lines += ["", "_Сформировано osu! Studio. Авто-проверки приближённые, см. официальные критерии._", ""]
    return "\n".join(lines)


def combined_markdown(title, sections, source=""):
    """Отчёт из нескольких разделов: [(заголовок, [(уровень, текст)])]. Один файл — вся картина."""
    stamp = datetime.date.today().isoformat()
    lines = [f"# {title}", "", f"- Дата: {stamp}"]
    if source:
        lines.append(f"- Файл: `{source}`")
    for heading, items in sections:
        lines += ["", f"## {heading}", "", "| | Проверка |", "|---|---|"]
        if not items:
            lines.append("| ✅ | Замечаний нет |")
        for level, text in items:
            lines.append(f"| {LEVEL_MARK.get(level, '•')} | {text.replace('|', '/')} |")
    lines += ["", "_Сформировано osu! Studio. Авто-проверки приближённые, см. официальные критерии._", ""]
    return "\n".join(lines)
