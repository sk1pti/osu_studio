# -*- coding: utf-8 -*-
"""Каталог без сервера: программа читает catalog.json из репозитория на GitHub (только HTTPS).

Тот же интерфейс, что у ServerClient для каталога и отзывов, поэтому установка плагина работает без изменений.
Всё, что требует сервера (оценки, статистика, правила, публикация), здесь недоступно и говорит об этом.
"""
import json
import urllib.request

from .server import ServerError
from .signing import sha256_hex

DEFAULT_CATALOG_URL = "https://raw.githubusercontent.com/sk1pti/osu_studio/main/community/catalog.json"
MAX_CATALOG = 2 * 1024 * 1024
MAX_SOURCE = 512 * 1024
NOT_IN_STATIC = "недоступно без сервера: эта функция работает только с адресом сервера"


class StaticCatalogClient:
    def __init__(self, url=DEFAULT_CATALOG_URL, opener=None, timeout=15):
        if not str(url).startswith("https://"):
            raise ServerError("адрес каталога должен начинаться с https://")
        self.url = url
        self._opener = opener or urllib.request.urlopen
        self._timeout = timeout
        self._data = None

    def _get(self, url, limit):
        try:
            with self._opener(url, timeout=self._timeout) as resp:
                raw = resp.read(limit + 1)
        except OSError as e:
            raise ServerError(f"каталог не загрузился: {e}") from e
        if len(raw) > limit:
            raise ServerError("файл слишком большой")
        return raw

    def _load(self):
        if self._data is None:
            try:
                data = json.loads(self._get(self.url, MAX_CATALOG).decode("utf-8"))
            except ValueError as e:
                raise ServerError(f"каталог повреждён: {e}") from e
            if not isinstance(data, dict) or data.get("schema") != 1 or not isinstance(data.get("plugins"), list):
                raise ServerError("неизвестный формат каталога (нужна схема 1)")
            self._data = data
        return self._data

    def catalog(self):
        data = self._load()
        revoked = set(data.get("revoked") or [])
        out = []
        for i, p in enumerate(data["plugins"]):
            if p.get("sha256") in revoked:
                continue
            out.append({"id": i, "name": p.get("name", ""), "version": p.get("version", ""),
                        "author": p.get("author", ""), "description": p.get("description", ""),
                        "pubkey": p.get("pubkey", ""), "signature": p.get("signature", ""),
                        "sha256": p.get("sha256", "")})
        return out

    def revocations(self):
        return set(self._load().get("revoked") or [])

    def fetch_source(self, pid):
        plugins = self._load()["plugins"]
        try:
            p = plugins[int(pid)]
        except (IndexError, ValueError, TypeError) as e:
            raise ServerError("такого плагина нет в каталоге") from e
        url = str(p.get("source_url", ""))
        if not url.startswith("https://"):
            raise ServerError("ссылка на исходник не HTTPS")
        raw = self._get(url, MAX_SOURCE)
        return {"source": raw.decode("utf-8"), "sha256": sha256_hex(raw)}

    def version(self):
        raise ServerError(NOT_IN_STATIC)

    def presets(self):
        raise ServerError(NOT_IN_STATIC)

    def rate_preset(self, *a, **k):
        raise ServerError(NOT_IN_STATIC)

    def submit_preset(self, *a, **k):
        raise ServerError(NOT_IN_STATIC)

    def rules(self):
        raise ServerError(NOT_IN_STATIC)

    def propose_rule(self, *a, **k):
        raise ServerError(NOT_IN_STATIC)

    def post_stats(self, *a, **k):
        raise ServerError(NOT_IN_STATIC)
