# -*- coding: utf-8 -*-
"""Клиент osu! API v2 (только чтение публичных данных).

Авторизация: client_credentials. Ключи (client_id, client_secret) создаёт пользователь
в настройках аккаунта osu! → OAuth. Секрет хранится в settings.json на его компьютере,
в программу он не вшивается.

Скачивание .osz через API не делается: это отдельная история, и её правила могут меняться.
"""
import json
import time
import urllib.parse
import urllib.request

API_BASE = "https://osu.ppy.sh/api/v2"
TOKEN_URL = "https://osu.ppy.sh/oauth/token"
SITE_URL = "https://osu.ppy.sh/beatmapsets/"
STATUSES = ["ranked", "loved", "qualified", "pending", "graveyard", "any"]
CLIENT_SCHEME = "osu://s/"   # открывает карту в установленном клиенте osu! (скачивает сам клиент)


def client_url(set_id):
    """Ссылка для открытия карты в клиенте osu!. Скачивание делает клиент, не эта программа."""
    if not str(set_id).isdigit():
        raise OsuApiError("ID карты должен быть числом")
    return CLIENT_SCHEME + str(int(set_id))


class OsuApiError(Exception):
    pass


def normalize_user(raw):
    """Поля профиля, нужные карточке. Отсутствующие значения — None, не ошибка."""
    stats = raw.get("statistics") or {}
    country = raw.get("country") or {}
    cover = raw.get("cover") or {}
    def num(v):
        try:
            return float(v) if v is not None else None
        except (TypeError, ValueError):
            return None
    rank = stats.get("global_rank")
    crank = stats.get("country_rank")
    return {
        "id": raw.get("id"),
        "username": str(raw.get("username") or ""),
        "country_code": str(country.get("code") or ""),
        "country_name": str(country.get("name") or ""),
        "cover_url": cover.get("url") or None,
        "pp": num(stats.get("pp")),
        "global_rank": int(rank) if isinstance(rank, int) else None,
        "country_rank": int(crank) if isinstance(crank, int) else None,
        "accuracy": num(stats.get("hit_accuracy")),
        "play_count": int(stats["play_count"]) if isinstance(stats.get("play_count"), int) else None,
    }


def _https(url):
    if not url.startswith("https://"):
        raise OsuApiError("Только HTTPS")
    return url


class OsuApi:
    def __init__(self, client_id, client_secret, opener=None):
        if not client_id or not client_secret:
            raise OsuApiError("Не заданы client_id и client_secret (см. настройки)")
        self.client_id = str(client_id).strip()
        self.client_secret = str(client_secret).strip()
        self._opener = opener or urllib.request.urlopen
        self._token = None
        self._token_expires = 0.0

    # ── HTTP ──────────────────────────────────────────────────────────
    def _request(self, url, data=None, headers=None):
        req = urllib.request.Request(_https(url), data=data, headers=headers or {})
        try:
            with self._opener(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 401:
                self._token = None
                raise OsuApiError("Ключи не подошли (401). Проверьте client_id и client_secret") from e
            raise OsuApiError(f"Ошибка API: HTTP {e.code}") from e
        except (OSError, ValueError) as e:
            raise OsuApiError(f"Нет связи с osu! API: {e}") from e

    def _bearer(self):
        if self._token and time.time() < self._token_expires - 30:
            return self._token
        body = urllib.parse.urlencode({
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "grant_type": "client_credentials",
            "scope": "public",
        }).encode("utf-8")
        data = self._request(TOKEN_URL, data=body,
                             headers={"Content-Type": "application/x-www-form-urlencoded",
                                      "Accept": "application/json"})
        try:
            self._token = data["access_token"]
            self._token_expires = time.time() + float(data.get("expires_in", 3600))
        except (KeyError, TypeError, ValueError) as e:
            raise OsuApiError("Неожиданный ответ при получении токена") from e
        return self._token

    def _get(self, path, params=None):
        url = API_BASE + path
        if params:
            url += "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
        return self._request(url, headers={"Accept": "application/json",
                                           "Authorization": f"Bearer {self._bearer()}"})

    # ── Публичные методы ──────────────────────────────────────────────
    def user(self, name):
        """Публичный профиль игрока по нику. Возвращает нормализованный словарь (см. normalize_user)."""
        name = str(name or "").strip()
        if not name:
            raise OsuApiError("Укажите ник игрока")
        data = self._get(f"/users/{urllib.parse.quote(name)}", {"key": "username"})
        if not isinstance(data, dict) or "id" not in data:
            raise OsuApiError("Игрок не найден")
        return normalize_user(data)

    def search(self, query, status="ranked", limit=20):
        """Поиск карт. Возвращает список словарей с основными полями."""
        if status not in STATUSES:
            raise OsuApiError(f"Неизвестный статус: {status}")
        data = self._get("/beatmapsets/search", {"q": query, "s": status})
        sets = data.get("beatmapsets") or []
        return [normalize_set(s) for s in sets[:max(1, int(limit))]]

def normalize_set(raw):
    """Приводит ответ API к плоскому виду, с которым работает интерфейс."""
    sid = raw.get("id")
    return {
        "id": sid,
        "title": raw.get("title") or "",
        "artist": raw.get("artist") or "",
        "creator": raw.get("creator") or "",
        "status": raw.get("status") or "",
        "bpm": raw.get("bpm"),
        "url": f"{SITE_URL}{sid}" if sid else SITE_URL,
    }
