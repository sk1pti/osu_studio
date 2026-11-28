# -*- coding: utf-8 -*-
"""Чек-лист перед публикацией: то, из-за чего карта обычно возвращается из очереди.

Пункты с None — проверяются вручную (например, хитсаунды): программа этого по файлу не видит.
"""
from .io import get_val
from .playability import analyse
from .parser import parse_osu
from .rules import check_rules

LENGTH_RULE = "length"


def publish_checklist(text, audio_exists, level="normal"):
    """Возвращает список пунктов: {title, ok (True/False/None), detail}."""
    info = parse_osu(text)
    items = []

    def add(title, ok, detail=""):
        items.append({"title": title, "ok": ok, "detail": detail})

    audio_name = get_val(text, "AudioFilename")
    add("Указан аудиофайл", bool(audio_name) and audio_exists,
        "" if audio_name and audio_exists else "аудио не найдено рядом с картой")
    for key, label in (("Title", "Название"), ("Artist", "Исполнитель"), ("Creator", "Маппер")):
        add(f"Заполнено поле: {label}", bool(get_val(text, key)), "")
    add("Заполнены теги", bool(get_val(text, "Tags")),
        "" if get_val(text, "Tags") else "добавьте участников, жанр и язык")

    play = analyse(info["objs"], info["tp"], info.get("sm", 1.4),
                   float(get_val(text, "CircleSize") or 4), level)
    overlaps = play["counts"].get("overlap", 0)
    add("Нет одновременных нот", overlaps == 0, f"найдено: {overlaps}" if overlaps else "")
    errors = [i for i in play["issues"] if i["level"] == "err"]
    add("Нет критичных ошибок играбельности", not errors,
        errors[0]["msg"] if errors else "")

    length = next((r for r in check_rules(text) if r["id"] == LENGTH_RULE), None)
    add("Длительность не меньше 30 с", length is not None and length["status"] == "ok",
        length["detail"] if length else "")
    rule_errors = [r for r in check_rules(text) if r["status"] == "err"]
    add("Правила рейта: нет ошибок авто-проверок", not rule_errors,
        f"{rule_errors[0]['text']}: {rule_errors[0]['detail']}" if rule_errors else "")
    add("Хитсаунды и звуки", None, "проверьте вручную: авто-проверка их не видит")
    return items


def checklist_to_report_items(items):
    """Переводит пункты в формат отчёта: ✓, ✗ или ○ для ручных."""
    out = []
    for it in items:
        if it["ok"] is None:
            level = "manual"
        else:
            level = "ok" if it["ok"] else "err"
        text = it["title"] + (f" — {it['detail']}" if it["detail"] else "")
        out.append((level, text))
    return out
