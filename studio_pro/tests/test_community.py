# -*- coding: utf-8 -*-

from studio_pro import config
from studio_pro.core.signing import sha256_hex


def test_revoked_installed_plugin_is_disabled_and_renamed(window):
    folder = config.DATA_ROOT / "plugins"
    folder.mkdir(parents=True, exist_ok=True)
    src = 'PLUGIN = {"name": "Bad", "version": "1", "author": "a", "description": "d", "api": 1}\n' \
          "def lint(text):\n    return []\n"
    f = folder / "bad_test.py"
    f.write_text(src, encoding="utf-8")
    data = config.load_settings()
    data["plugins_trusted"] = {"bad_test": sha256_hex(src.encode())}
    data["plugins_enabled"] = ["bad_test"]
    config.save_settings(data)
    page = window.pages["community"]
    page._on_revoked({sha256_hex(src.encode())})
    assert not f.exists() and (folder / "bad_test.py.revoked").exists()
    after = config.load_settings()
    assert "bad_test" not in after["plugins_trusted"] and "bad_test" not in after["plugins_enabled"]


def test_stats_not_sent_when_disabled(window, monkeypatch):
    calls = []
    import studio_pro.ui.pages.community as C
    monkeypatch.setattr(C, "ServerClient", lambda url: calls.append(url) or None)
    data = config.load_settings()
    data["send_stats"] = False
    data["server_url"] = "https://example.com"
    config.save_settings(data)
    window.pages["community"].send_check_stats([{"code": "jump"}])
    assert calls == []


def test_stats_send_only_counts(window, monkeypatch):
    sent = []

    class FakeClient:
        def __init__(self, url):
            pass

        def post_stats(self, counts, version):
            sent.append((counts, version))

    import studio_pro.ui.pages.community as C
    monkeypatch.setattr(C, "ServerClient", FakeClient)
    data = config.load_settings()
    data["send_stats"] = True
    data["server_url"] = "https://example.com"
    config.save_settings(data)
    window.pages["community"].send_check_stats([{"code": "jump"}, {"code": "jump"}, {"code": "slider"}, {"msg": "x"}])
    import time
    for job in window.pages["community"]._jobs:
        t0 = time.time()
        while job.isRunning() and time.time() - t0 < 5:
            from PySide6.QtWidgets import QApplication
            QApplication.processEvents()
            time.sleep(0.01)
    assert sent and sent[-1][0] == {"jump": 2, "slider": 1}
    data["send_stats"] = False
    config.save_settings(data)


def test_settings_section_toggle_saves_and_hides(window):
    """Переключатель раздела в настройках: сохраняет скрытие и сразу применяет его к меню."""
    from studio_pro.ui.pages.settings import Page as SettingsPage
    sp = window.pages["settings"]
    assert isinstance(sp, SettingsPage)
    sp.section_toggles["lint"].setChecked(False)
    assert "lint" in config.load_settings()["hidden_pages"]
    assert not window.tab_visible("lint")
    sp.section_toggles["lint"].setChecked(True)
    assert "lint" not in config.load_settings()["hidden_pages"]
    assert window.tab_visible("lint")


def test_update_setting_keeps_other_keys(window):
    config.save_settings({**config.load_settings(), "keep_me": 42})
    config.update_setting("probe", "x")
    data = config.load_settings()
    assert data["probe"] == "x" and data["keep_me"] == 42
