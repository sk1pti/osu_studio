# -*- coding: utf-8 -*-
"""Прямые тесты модулей сервера: проверка исходника, хранилище, вход в сервер."""
import pytest

from studio_server import __main__ as server_main
from studio_server.checks import check_source
from studio_server.store import Store

GOOD = ('PLUGIN = {"name": "A", "version": "1", "author": "x", "description": "d", "api": 1}\n'
        "def lint(text):\n    return []\n")


def test_clean_plugin_has_no_problems():
    assert check_source(GOOD) == []


@pytest.mark.parametrize("bad, needle", [
    ("import socket\n" + GOOD, "socket"),
    ("import urllib.request\n" + GOOD, "urllib"),
    ("from subprocess import run\n" + GOOD, "subprocess"),
    (GOOD + "\ndef lint2(t):\n    eval('1')\n", "eval"),
    (GOOD + "\ndef lint3(t):\n    import os\n    os.system('x')\n", "os.system"),
])
def test_dangerous_constructs_are_flagged(bad, needle):
    problems = check_source(bad)
    assert any(needle in p for p in problems), problems


def test_comment_mentioning_forbidden_name_is_not_flagged():
    """Проверка идёт по дереву разбора, а не по тексту: слово в комментарии — не импорт."""
    src = "# import socket — упоминание в комментарии\n" + GOOD
    assert check_source(src) == []


def test_missing_plugin_dict_and_functions_flagged():
    problems = check_source("x = 1\n")
    assert any("PLUGIN" in p for p in problems)
    assert any("lint" in p or "transform" in p for p in problems)


def test_syntax_error_reported_not_raised():
    problems = check_source("def broken(:\n")
    assert problems and "синтаксическая" in problems[0]


def test_store_roundtrip(tmp_path):
    st = Store(str(tmp_path / "s.sqlite"))
    rid = st.write("INSERT INTO rule_proposals(text, status, created) VALUES(?,?,?)",
                   ("текст правила", "pending", st.now()))
    assert rid >= 1
    assert st.one("SELECT text FROM rule_proposals WHERE id=?", (rid,))["text"] == "текст правила"
    assert len(st.all("SELECT id FROM rule_proposals")) == 1
    assert st.one("SELECT id FROM rule_proposals WHERE id=-1") is None


def test_store_survives_reopen(tmp_path):
    path = str(tmp_path / "s.sqlite")
    Store(path).write("INSERT INTO stats(rule_code, hits) VALUES(?,?)", ("jump", 3))
    assert Store(path).one("SELECT hits FROM stats WHERE rule_code='jump'")["hits"] == 3


def test_server_refuses_short_admin_token(monkeypatch, capsys):
    monkeypatch.setenv("OSU_SERVER_ADMIN_TOKEN", "short")
    assert server_main.main(["--db", "x.sqlite"]) == 2
    assert "OSU_SERVER_ADMIN_TOKEN" in capsys.readouterr().err
