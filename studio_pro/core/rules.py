# -*- coding: utf-8 -*-
"""Упрощённые критерии рейта osu! и автоматические проверки там, где это возможно.

Тексты взяты из официальной вики (упрощённые критерии). Это сокращение: полные критерии
содержат больше правил и исключений. При сомнениях смотрите первоисточник по ссылке.
Авто-проверки — приближённые: они ловят очевидные проблемы, но не заменяют Mapset Verifier.
"""
from .io import get_val
from .parser import parse_osu, fmt_t

SOURCE_URL = "https://osu.ppy.sh/wiki/Ranking_criteria/Simplified_ranking_criteria"
FULL_URL = "https://osu.ppy.sh/wiki/Ranking_criteria"
PLAYFIELD_W, PLAYFIELD_H = 512, 384

# (id, текст правила, режим: auto | manual)
RULES = [
    ("length", "Карта должна быть не короче 30 секунд", "auto"),
    ("hitsounds", "Карта должна иметь хитсаунды; каждый кликабельный объект издаёт звук (кроме mania)", "manual"),
    ("timing", "Тайминг корректный, включая BPM и размер такта", "manual"),
    ("one_per_tick", "Один объект на тик таймлайна (кроме mania)", "auto"),
    ("snap", "Объекты привязаны к тикам таймлайна; тайминг не меняется ради слайдер-велосити", "manual"),
    ("offscreen", "Нет объектов за пределами поля (проверка для 4:3, 1280×960)", "auto"),
    ("combo_colours", "Минимум два цвета комбо", "manual"),
    ("tags", "В тегах — участники карты, жанр и язык песни", "auto"),
    ("metadata_titles", "Суффиксы в названии: (TV Size), (Game Ver.), (Short Ver.), (Cut Ver.)", "manual"),
    ("spread", "Названия дифов с прогрессией (Easy → Normal → Hard → Insane → Expert); без пропусков уровней", "manual"),
    ("ending", "Карта заканчивается примерно на 80% песни (рекомендация)", "manual"),
    ("permissions", "Все материалы (музыка, фон, сэмплы) разрешены к использованию", "manual"),
]


def _item(rule_id, status, detail=""):
    text = next(t for i, t, _ in RULES if i == rule_id)
    return {"id": rule_id, "text": text, "status": status, "detail": detail}


def _mode(text):
    try:
        return int(get_val(text, "Mode") or 0)
    except (TypeError, ValueError):
        return 0


def check_rules(text):
    """Возвращает список результатов по всем правилам.

    status: ok | warn | err | auto_na (проверка не применима) | manual
    """
    info = parse_osu(text)
    objs = info["objs"]
    mode = _mode(text)
    results = []

    # Длина: от первого объекта до конца последнего (приближение к drain time без пауз)
    if objs:
        span_ms = max(o.get("end", o["t"]) for o in objs) - objs[0]["t"]
        if span_ms < 30000:
            results.append(_item("length", "err", f"Длительность {span_ms / 1000:.1f} с — меньше 30 с"))
        else:
            results.append(_item("length", "ok", f"Длительность {span_ms / 1000:.0f} с"))
    else:
        results.append(_item("length", "err", "В карте нет объектов"))

    # Один объект на тик (в osu!/taiko/catch) — приближённо: совпадение времени
    if mode == 3:
        results.append(_item("one_per_tick", "auto_na", "Режим mania — правило не применяется"))
    else:
        same = [b for a, b in zip(objs, objs[1:]) if a["t"] == b["t"]]
        if same:
            results.append(_item("one_per_tick", "err",
                                 f"{len(same)} совпадений по времени, первое на {fmt_t(same[0]['t'])}"))
        else:
            results.append(_item("one_per_tick", "ok", "Совпадений по времени нет"))

    # Выход за пределы поля
    outside = []
    for o in objs:
        for px, py in ((o["x"], o["y"]), (o.get("ex", o["x"]), o.get("ey", o["y"]))):
            if not (0 <= px <= PLAYFIELD_W and 0 <= py <= PLAYFIELD_H):
                outside.append(o["t"])
                break
    if outside:
        results.append(_item("offscreen", "warn", f"{len(outside)} объектов за пределами поля, первый на {fmt_t(outside[0])}"))
    else:
        results.append(_item("offscreen", "ok", "Все объекты в пределах поля"))

    # Теги с участниками, жанром и языком — приближённо: поле Tags не пустое
    tags = get_val(text, "Tags")
    if not tags or not tags.strip():
        results.append(_item("tags", "warn", "Поле Tags пустое: добавьте участников, жанр и язык"))
    else:
        results.append(_item("tags", "ok", "Теги заполнены (проверьте состав вручную)"))

    # Ручные пункты
    for rid, _, mode_ in RULES:
        if mode_ == "manual" and rid not in {r["id"] for r in results}:
            results.append(_item(rid, "manual", "Проверьте вручную"))
    return results


def summary(results):
    levels = {r["status"] for r in results}
    if "err" in levels:
        return "err"
    if "warn" in levels:
        return "warn"
    return "ok"
