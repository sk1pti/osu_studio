# -*- coding: utf-8 -*-
"""Инструмент автора должен создавать ключ, который сервер принимает."""
import os
import sys


sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "tools")))
import author_tool  # noqa: E402

SRC = ('PLUGIN = {"name": "ToolMade", "version": "1", "author": "a", "description": "d", "api": 1}\n'
       "def lint(text):\n    return []\n")


def test_keygen_register_submit_roundtrip(server, tmp_path, capsys):
    key = str(tmp_path / "k.json")
    author_tool.keygen(key)
    base = server["url"].rsplit("/api/v1", 1)[0]
    author_tool.register(base, key, "Tool Author")
    plugin = tmp_path / "p.py"
    plugin.write_text(SRC, encoding="utf-8")
    author_tool.submit(base, key, str(plugin), "ToolMade", "1")
    out = capsys.readouterr().out
    assert "pending" in out
    assert server["api"].db.one("SELECT status FROM plugins WHERE name='ToolMade'")["status"] == "pending"
