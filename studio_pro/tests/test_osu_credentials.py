# -*- coding: utf-8 -*-
"""Ключи osu! API: ввод в настройках, сохранение, проверка запросом токена, видимость для других вкладок."""
import io
import json
import urllib.error

import pytest

from studio_pro.config import load_settings, save_settings
from studio_pro.core import osu_credentials as C


def _reset():
    data = load_settings()
    data.pop("osu_api", None)
    save_settings(data)


@pytest.fixture(autouse=True)
def clean_keys():
    _reset()
    yield
    _reset()


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _ok_opener(req, timeout=None):
    return _Resp(json.dumps({"access_token": "tok", "expires_in": 3600}).encode())


def _denied_opener(req, timeout=None):
    raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(b'{"error":"invalid_client"}'))


def _offline_opener(req, timeout=None):
    raise OSError("сеть недоступна")


def test_save_then_load_roundtrip():
    C.save_credentials("  12345 ", " secret-value ")
    assert C.load_credentials() == {"client_id": "12345", "client_secret": "secret-value"}
    assert C.has_credentials()


def test_empty_keys_are_refused():
    with pytest.raises(ValueError):
        C.save_credentials("", "x")
    with pytest.raises(ValueError):
        C.save_credentials("1", "   ")
    assert not C.has_credentials()


def test_clear_removes_keys():
    C.save_credentials("1", "two")
    C.clear_credentials()
    assert not C.has_credentials()


def test_check_success_reports_token():
    ok, msg = C.check_credentials("1", "two", opener=_ok_opener)
    assert ok is True and "токен" in msg


def test_check_refused_reports_reason_and_saves_nothing():
    ok, msg = C.check_credentials("1", "wrong", opener=_denied_opener)
    assert ok is False and msg
    assert not C.has_credentials()


def test_check_offline_is_clear_not_a_crash():
    ok, msg = C.check_credentials("1", "two", opener=_offline_opener)
    assert ok is False and "связи" in msg


def test_search_and_player_card_read_the_same_keys():
    from studio_pro.osu_api import OsuApi
    C.save_credentials("77", "shh")
    cred = load_settings().get("osu_api") or {}
    api = OsuApi(cred.get("client_id", ""), cred.get("client_secret", ""))
    assert api.client_id == "77"


@pytest.fixture(scope="module")
def window():
    from PySide6.QtWidgets import QApplication
    from studio_pro.ui.theme import apply_theme
    from studio_pro.ui.app import App
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    win = App()
    win.show()
    yield win
    win.close()


def test_settings_page_saves_and_hides_secret(window):
    from PySide6.QtWidgets import QLineEdit
    page = window.pages["settings"]
    assert page.api_secret.echoMode() == QLineEdit.EchoMode.Password
    page.api_id.setText("99")
    page.api_secret.setText("hidden")
    page.api_save()
    assert C.load_credentials() == {"client_id": "99", "client_secret": "hidden"}
    page.api_clear()
    assert not C.has_credentials()
    assert page.api_id.text() == ""


def test_settings_check_refuses_empty_fields(window):
    page = window.pages["settings"]
    page.api_id.setText("")
    page.api_secret.setText("")
    page.api_check()   # не должно падать и не должно ничего сохранять
    assert not C.has_credentials()
