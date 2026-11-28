# -*- coding: utf-8 -*-
"""Плагин не запускается сам по себе: прямой запуск файла завершается с понятным сообщением и без побочных эффектов."""
import subprocess
import sys

from studio_pro.core import plugins as P
from studio_pro.core.plugin_tools import TEMPLATE, PLUGIN_API
from studio_pro.core.plugin_tools import create_plugin


def _run_directly(path):
    return subprocess.run([sys.executable, str(path)], capture_output=True, text=True, timeout=30)


def test_example_plugins_refuse_direct_run(tmp_path):
    P.write_examples(tmp_path)
    for f in tmp_path.glob("example_*.py"):
        r = _run_directly(f)
        assert r.returncode == 1, f.name
        assert "запускается из программы" in r.stderr, f.name


def test_new_plugin_from_template_refuses_direct_run(tmp_path):
    path = create_plugin(tmp_path, "Тест защиты")
    r = _run_directly(path)
    assert r.returncode == 1 and "запускается из программы" in r.stderr


def test_guard_does_not_break_loading_inside_studio(tmp_path):
    """Внутри программы __name__ не равно __main__, поэтому плагин загружается и работает как раньше."""
    P.write_examples(tmp_path)
    files = {f.stem: P.sha256_file(f) for f in tmp_path.glob("example_*.py")}
    infos = P.discover(tmp_path, files, set(files))
    ok = [i for i in infos if i.stem.startswith("example_") and not i.error]
    assert len(ok) >= 3
    for i in ok:
        mod = P.load_module(i)
        assert hasattr(mod, "PLUGIN")


def test_with_guard_is_idempotent_and_keeps_code():
    src = 'PLUGIN = {"name": "x"}\n'
    once = P.with_guard(src)
    assert P.with_guard(once) == once
    assert 'PLUGIN = {"name": "x"}' in once


def test_template_has_guard_and_api():
    assert "if __name__ == \"__main__\":" in P.with_guard(TEMPLATE.format(title="t", api=PLUGIN_API))
