# -*- coding: utf-8 -*-
from studio_pro.utils import fs


def test_open_dir_calls_platform_opener(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(fs.subprocess, "run", lambda args, **kw: calls.append(args))
    monkeypatch.setattr(fs.sys, "platform", "linux")
    fs.open_dir(str(tmp_path))
    assert calls and calls[0][0] == "xdg-open" and calls[0][1] == str(tmp_path)


def test_open_dir_macos_uses_open(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(fs.subprocess, "run", lambda args, **kw: calls.append(args))
    monkeypatch.setattr(fs.sys, "platform", "darwin")
    fs.open_dir(str(tmp_path))
    assert calls[0][0] == "open"
