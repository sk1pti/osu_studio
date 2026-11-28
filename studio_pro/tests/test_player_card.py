# -*- coding: utf-8 -*-
"""Карточка игрока: разбор профиля, фон (профиль/свой/без), HTTPS-only обложка, ручной ввод, отрисовка."""
import io

import pytest
from PIL import Image

from studio_pro.core import player_card as PC
from studio_pro.osu_api import OsuApi, OsuApiError, normalize_user

RAW = {
    "id": 2,
    "username": "peppy",
    "country": {"code": "AU", "name": "Australia"},
    "cover": {"url": "https://assets.ppy.sh/cover.jpg"},
    "statistics": {"pp": 12345.6, "global_rank": 2, "country_rank": 1, "hit_accuracy": 97.123, "play_count": 5000},
}


def _png(color=(120, 60, 160)):
    buf = io.BytesIO()
    Image.new("RGB", (64, 36), color).save(buf, "PNG")
    return buf.getvalue()


def test_normalize_user_reads_profile_fields():
    p = normalize_user(RAW)
    assert p["username"] == "peppy" and p["country_code"] == "AU"
    assert p["global_rank"] == 2 and p["country_rank"] == 1 and p["pp"] == pytest.approx(12345.6)
    assert p["cover_url"] == "https://assets.ppy.sh/cover.jpg"


def test_missing_fields_become_none_not_errors():
    p = normalize_user({"id": 1, "username": "x", "statistics": {}})
    assert p["pp"] is None and p["global_rank"] is None and p["cover_url"] is None


def test_user_request_uses_username_lookup(monkeypatch):
    api = OsuApi("id", "secret")
    seen = {}
    monkeypatch.setattr(api, "_get", lambda path, params=None: seen.update(path=path, params=params) or RAW)
    p = api.user("pep py")
    assert seen["path"] == "/users/pep%20py" and seen["params"] == {"key": "username"}
    assert p["username"] == "peppy"


def test_no_keys_is_clear_error():
    with pytest.raises(OsuApiError, match="client_id"):
        OsuApi("", "")


def test_cover_download_is_https_only():
    assert PC.fetch_cover("http://example.com/x.jpg") is None
    assert PC.fetch_cover(None) is None


def test_background_profile_custom_none(monkeypatch):
    monkeypatch.setattr(PC, "fetch_cover", lambda url: b"cover-bytes")
    data, label = PC.choose_background("profile", normalize_user(RAW))
    assert data == b"cover-bytes" and label == "обложка профиля"
    assert PC.choose_background("custom", None, b"mine") == (b"mine", "свой фон")
    assert PC.choose_background("none") == (None, "без фона")


def test_profile_without_cover_says_so(monkeypatch):
    raw = dict(RAW, cover={})
    data, label = PC.choose_background("profile", normalize_user(raw))
    assert data is None and "обложки нет" in label


def test_card_data_has_only_shown_fields_and_no_secrets():
    data = PC.build_player_card(normalize_user(RAW), background_source="обложка профиля")
    text = repr(data)
    assert "id" not in data and "token" not in text.lower() and "secret" not in text.lower()
    labels = [label for label, _ in data["stats"]]
    assert "PP" in labels and "Мировой ранг" in labels and "Ранг в AU" in labels


def test_manual_profile_works_offline():
    p = PC.manual_profile("Игрок", pp="500", global_rank="1200", country_rank="90", country_code="ru")
    data = PC.build_player_card(p)
    assert data["country"] == "RU"
    assert ("PP", "500") in data["stats"]


def test_card_needs_a_username():
    with pytest.raises(OsuApiError):
        PC.build_player_card({"username": "", "country_code": ""})


def test_card_renders_png_size(tmp_path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from studio_pro.ui.player_card import render_player_card
    data = PC.build_player_card(normalize_user(RAW), background_source="обложка профиля", badge="Игрок")
    img = render_player_card(data, _png())
    assert not img.isNull() and img.width() == 1200 and img.height() == 630
    img2 = render_player_card(data, None)
    assert not img2.isNull()
