# -*- coding: utf-8 -*-
"""Карточка игрока: данные из профиля osu! (или введённые вручную), фон — свой файл, обложка профиля или без фона."""
import urllib.request

from ..osu_api import OsuApiError

MAX_COVER = 8 * 1024 * 1024
BG_MODES = ("profile", "custom", "none")


def fetch_cover(url):
    """Скачивает обложку профиля. Только HTTPS и не больше MAX_COVER. Ошибка сети — None, карточка без фона."""
    if not url or not str(url).startswith("https://"):
        return None
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = resp.read(MAX_COVER + 1)
    except OSError:
        return None
    return data if 0 < len(data) <= MAX_COVER else None


def choose_background(mode, profile=None, custom_bytes=None):
    """Возвращает (байты фона или None, подпись источника). Неизвестный режим — без фона."""
    if mode == "custom" and custom_bytes:
        return custom_bytes, "свой фон"
    if mode == "profile" and profile:
        if not profile.get("cover_url"):
            return None, "у профиля обложки нет"
        data = fetch_cover(profile["cover_url"])
        if data:
            return data, "обложка профиля"
        return None, "обложка профиля не загрузилась"
    return None, "без фона"


def manual_profile(username, pp=None, global_rank=None, country_rank=None, country_code="", accuracy=None,
                   play_count=None):
    """Профиль, введённый вручную: работает без сети и без ключей API."""
    return {"id": None, "username": str(username or "").strip(), "country_code": str(country_code or "").upper()[:3],
            "country_name": "", "cover_url": None, "pp": _f(pp), "global_rank": _i(global_rank),
            "country_rank": _i(country_rank), "accuracy": _f(accuracy), "play_count": _i(play_count)}


def build_player_card(profile, background_source="", badge=None):
    """Данные для отрисовки. В карточке только то, что показываем: без id, токенов и путей."""
    if not profile.get("username"):
        raise OsuApiError("у карточки должен быть ник")
    stats = []
    if profile.get("pp") is not None:
        stats.append(("PP", f"{profile['pp']:.0f}"))
    if profile.get("global_rank") is not None:
        stats.append(("Мировой ранг", f"#{profile['global_rank']:,}".replace(",", " ")))
    if profile.get("country_rank") is not None:
        stats.append((f"Ранг в {profile.get('country_code') or 'стране'}", f"#{profile['country_rank']}"))
    if profile.get("accuracy") is not None:
        stats.append(("Точность", f"{profile['accuracy']:.2f}%"))
    if profile.get("play_count") is not None:
        stats.append(("Игр", f"{profile['play_count']:,}".replace(",", " ")))
    return {"username": profile["username"][:40], "country": profile.get("country_code", "")[:3],
            "country_name": profile.get("country_name", "")[:60], "stats": stats[:5],
            "background": background_source, "badge": badge, "width": 1200, "height": 630}


def _f(v):
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _i(v):
    try:
        return int(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None
