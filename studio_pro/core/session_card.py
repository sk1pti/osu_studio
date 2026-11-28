# -*- coding: utf-8 -*-
"""Данные для карточки итогов сессии. Только то, что передали: без путей, имён файлов и личных данных."""
REPO_URL = "https://github.com/sk1pti/osu_studio"
FOOTER = "osu! Studio PRO · " + REPO_URL.replace("https://", "")
MAX_ROWS = 6


def build_card(title, metrics, mode=None):
    """metrics — список пар (подпись, значение). Значения приводятся к строке и обрезаются."""
    rows = []
    for label, value in list(metrics)[:MAX_ROWS]:
        rows.append((str(label)[:40], str(value)[:60]))
    badge = str(mode).strip()[:40] if mode else None
    return {"title": str(title).strip()[:80] or "Сессия", "rows": rows, "footer": FOOTER, "mode": badge,
            "width": 1200, "height": 630}
