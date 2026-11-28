# -*- coding: utf-8 -*-
"""Клиент osu! API на подменённых ответах (живой API в тестах не вызывается)."""
import io
import json

import pytest

from studio_pro.osu_api import OsuApi, OsuApiError, normalize_set, client_url


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Router:
    """Имитирует osu! API: отдаёт токен и результаты поиска, считает запросы."""

    def __init__(self, search_payload=None, token_status=200, search_status=200):
        self.calls = []
        self.search_payload = search_payload if search_payload is not None else {"beatmapsets": []}
        self.token_status = token_status
        self.search_status = search_status

    def __call__(self, req, timeout=None):
        url = req.full_url
        self.calls.append((url, req.get_method(), req.get_header("Authorization")))
        import urllib.error
        if url.endswith("/oauth/token"):
            if self.token_status != 200:
                raise urllib.error.HTTPError(url, self.token_status, "err", {}, None)
            return FakeResp(json.dumps({"access_token": "TOK", "expires_in": 3600}).encode())
        if "/beatmapsets/search" in url:
            if self.search_status != 200:
                raise urllib.error.HTTPError(url, self.search_status, "err", {}, None)
            return FakeResp(json.dumps(self.search_payload).encode())
        raise AssertionError("неожиданный URL: " + url)


SAMPLE = {"beatmapsets": [
    {"id": 123, "title": "Song", "artist": "Artist", "creator": "Mapper", "status": "ranked", "bpm": 180.0},
    {"id": 456, "title": "Other", "artist": "A2", "creator": "M2", "status": "loved", "bpm": None},
]}


def test_search_returns_normalized_items():
    api = OsuApi("1", "secret", opener=Router(SAMPLE))
    items = api.search("artist", "ranked")
    assert [i["id"] for i in items] == [123, 456]
    assert items[0]["url"] == "https://osu.ppy.sh/beatmapsets/123"
    assert items[1]["bpm"] is None


def test_token_is_requested_once_and_sent_as_bearer():
    router = Router(SAMPLE)
    api = OsuApi("1", "secret", opener=router)
    api.search("a")
    api.search("b")
    token_calls = [c for c in router.calls if c[0].endswith("/oauth/token")]
    assert len(token_calls) == 1
    search_auth = [c[2] for c in router.calls if "search" in c[0]]
    assert search_auth == ["Bearer TOK", "Bearer TOK"]


def test_bad_keys_give_clear_message():
    api = OsuApi("1", "wrong", opener=Router(token_status=401))
    with pytest.raises(OsuApiError, match="Ключи не подошли"):
        api.search("x")


def test_http_error_on_search():
    api = OsuApi("1", "secret", opener=Router(search_status=500))
    with pytest.raises(OsuApiError, match="HTTP 500"):
        api.search("x")


def test_missing_keys_rejected_before_any_request():
    with pytest.raises(OsuApiError):
        OsuApi("", "")


def test_unknown_status_rejected():
    api = OsuApi("1", "secret", opener=Router(SAMPLE))
    with pytest.raises(OsuApiError):
        api.search("x", status="hacked")


def test_limit_applies():
    api = OsuApi("1", "secret", opener=Router(SAMPLE))
    assert len(api.search("x", limit=1)) == 1


def test_normalize_handles_missing_fields():
    n = normalize_set({"id": 7})
    assert n["title"] == "" and n["url"].endswith("/7") and n["bpm"] is None


def test_client_url_builds_scheme_link():
    assert client_url(123) == "osu://s/123"
    assert client_url("456") == "osu://s/456"


def test_client_url_rejects_non_numeric():
    with pytest.raises(OsuApiError):
        client_url("123; rm -rf")
