# -*- coding: utf-8 -*-
"""Ключи osu! API (client_id и client_secret): хранение в настройках и проверка запросом токена.

Хранятся в settings.json в папке данных пользователя. Файл не попадает в релиз и в репозиторий.
Секрет в файле лежит открытым текстом: защищайте учётную запись Windows, а не полагайтесь на шифрование.
"""
from ..config import load_settings, update_setting
from ..osu_api import OsuApi, OsuApiError

KEY = "osu_api"


def load_credentials():
    data = load_settings().get(KEY) or {}
    return {"client_id": str(data.get("client_id", "") or "").strip(),
            "client_secret": str(data.get("client_secret", "") or "").strip()}


def save_credentials(client_id, client_secret):
    cid, secret = str(client_id or "").strip(), str(client_secret or "").strip()
    if not cid or not secret:
        raise ValueError("нужны и client_id, и client_secret")
    update_setting(KEY, {"client_id": cid, "client_secret": secret})


def clear_credentials():
    update_setting(KEY, {})


def has_credentials():
    c = load_credentials()
    return bool(c["client_id"] and c["client_secret"])


def check_credentials(client_id, client_secret, opener=None):
    """Проверка: запрашивает токен. Возвращает (True, сообщение) или (False, причина). Не сохраняет ничего."""
    try:
        api = OsuApi(client_id, client_secret, opener=opener)
        api._bearer()
    except OsuApiError as e:
        return False, str(e)
    except OSError as e:
        return False, f"нет связи с osu! API: {e}"
    return True, "ключи работают: токен получен"
