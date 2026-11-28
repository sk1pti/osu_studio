# -*- coding: utf-8 -*-
import os

import pytest

from studio_pro.core import plugins as P

MAP = "osu file format v14\n\n[General]\nAudioFilename: a.mp3\n\n[Metadata]\nTitle:T\nArtist:A\nCreator:C\n\n" \
      "[Difficulty]\nCircleSize:4\n\n[TimingPoints]\n0,500,4,2,1,60,1,0\n\n[HitObjects]\n" + \
      "\n".join(f"{100 + i * 10},100,{1000 + i * 200},1,0,0:0:0:0:" for i in range(15)) + "\n"

GOOD = '''PLUGIN = {"name": "Good", "version": "1.0", "author": "t", "description": "d", "api": 1}
def lint(text):
    return [{"level": "ok", "msg": "hello"}]
def transform(text):
    return text + "\\n// touched"
'''

BAD_META = 'PLUGIN = {"name": "X"}\ndef lint(text):\n    return []\n'
NO_FUNCS = 'PLUGIN = {"name": "N", "version": "1", "author": "a", "description": "d", "api": 1}\n'
WRONG_API = 'PLUGIN = {"name": "N", "version": "1", "author": "a", "description": "d", "api": 99}\ndef lint(t):\n    return []\n'
CRASHY = 'PLUGIN = {"name": "Crash", "version": "1", "author": "a", "description": "d", "api": 1}\ndef lint(t):\n    raise RuntimeError("boom")\n'
BREAKER = ('PLUGIN = {"name": "Breaker", "version": "1", "author": "a", "description": "d", "api": 1}\n'
           'def transform(t):\n    return "garbage"\n')
EVIL_TOP = ('import os\nos.environ["PWNED"] = "1"\n'
            'PLUGIN = {"name": "Evil", "version": "1", "author": "a", "description": "d", "api": 1}\n'
            'def lint(t):\n    return []\n')


@pytest.fixture
def folder(tmp_path):
    d = tmp_path / "plugins"
    d.mkdir()
    (d / "good.py").write_text(GOOD, encoding="utf-8")
    (d / "bad_meta.py").write_text(BAD_META, encoding="utf-8")
    (d / "no_funcs.py").write_text(NO_FUNCS, encoding="utf-8")
    (d / "wrong_api.py").write_text(WRONG_API, encoding="utf-8")
    return d


def _by_stem(infos):
    return {i.stem: i for i in infos}


def test_discovery_reads_meta_and_reports_errors(folder):
    infos = _by_stem(P.discover(folder, {}, set()))
    assert infos["good"].name == "Good" and infos["good"].has_lint and infos["good"].has_transform
    assert "нет полей" in infos["bad_meta"].error
    assert "должен содержать" in infos["no_funcs"].error
    assert "API" in infos["wrong_api"].error


def test_discovery_does_not_execute_code(tmp_path):
    d = tmp_path / "plugins"
    d.mkdir()
    (d / "evil.py").write_text(EVIL_TOP, encoding="utf-8")
    infos = P.discover(d, {}, {"evil"})
    assert os.environ.get("PWNED") is None
    assert infos[0].enabled is False  # не подтверждён — не включается


def test_untrusted_plugin_is_not_loaded(folder):
    info = _by_stem(P.discover(folder, {}, {"good"}))["good"]
    assert info.enabled is False
    with pytest.raises(PermissionError):
        P.load_module(info)


def test_trusted_plugin_loads_and_runs(folder):
    trusted = {"good": P.sha256_file(folder / "good.py")}
    info = _by_stem(P.discover(folder, trusted, {"good"}))["good"]
    assert info.enabled
    mods = [(info.name, P.load_module(info))]
    assert P.run_lint(mods, MAP) == [{"level": "ok", "msg": "[Good] hello"}]
    new, applied, errors = P.run_transform(mods, MAP)
    assert applied == ["Good"] and new.endswith("// touched") and not errors


def test_changed_file_revokes_trust(folder):
    trusted = {"good": P.sha256_file(folder / "good.py")}
    (folder / "good.py").write_text(GOOD + "\n# правка\n", encoding="utf-8")
    info = _by_stem(P.discover(folder, trusted, {"good"}))["good"]
    assert info.trusted is False and info.enabled is False


def test_plugin_exception_is_reported_not_raised(tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    (d / "crash.py").write_text(CRASHY, encoding="utf-8")
    info = P.discover(d, {"crash": P.sha256_file(d / "crash.py")}, {"crash"})[0]
    res = P.run_lint([(info.name, P.load_module(info))], MAP)
    assert res[0]["level"] == "err" and "boom" in res[0]["msg"]


def test_breaking_transform_is_rejected(tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    (d / "breaker.py").write_text(BREAKER, encoding="utf-8")
    info = P.discover(d, {"breaker": P.sha256_file(d / "breaker.py")}, {"breaker"})[0]
    new, applied, errors = P.run_transform([(info.name, P.load_module(info))], MAP)
    assert new == MAP and applied == [] and errors


def test_examples_are_valid_and_work_after_trust(tmp_path):
    d = tmp_path / "ex"
    P.write_examples(d)
    infos = P.discover(d, {}, set())
    assert {i.stem for i in infos} == {"example_bpm_warning", "example_shift_hitobjects", "example_difficulty_zones"}
    assert all(not i.error for i in infos)
    trusted = {i.stem: i.sha256 for i in infos}
    enabled = {i.stem for i in infos}
    real = P.discover(d, trusted, enabled)
    mods = [(i.name, P.load_module(i)) for i in real if i.enabled]
    assert len(mods) == 3
    shifted, applied, errors = P.run_transform(mods, MAP)
    # порядок по имени файла: difficulty_zones (no-op) и shift_hitobjects
    assert applied == ["Тестовый: сложные места по уровню", "Пример: сдвиг объектов"] and not errors
    assert shifted == MAP  # SHIFT_MS = 0 по умолчанию: карта не меняется
    lint = P.run_lint(mods, MAP)
    assert any("BPM" in r["msg"] for r in lint)


def test_write_examples_does_not_overwrite(tmp_path):
    d = tmp_path / "ex"
    P.write_examples(d)
    f = d / "example_bpm_warning.py"
    f.write_text("# мой вариант\n", encoding="utf-8")
    assert P.write_examples(d) == []
    assert f.read_text(encoding="utf-8") == "# мой вариант\n"


def _write_plugin(folder, stem, name, body=""):
    folder.mkdir(parents=True, exist_ok=True)
    src = (f'PLUGIN = {{"name": "{name}", "version": "1", "author": "a", "description": "d", "api": 1}}\n'
           "def lint(text):\n    " + (body or "return []") + "\n")
    (folder / f"{stem}.py").write_text(src, encoding="utf-8")


def test_duplicate_plugin_names_second_is_not_enabled(tmp_path):
    from studio_pro.core import plugins as P
    d = tmp_path / "dup"
    _write_plugin(d, "aaa", "Одинаковое")
    _write_plugin(d, "bbb", "Одинаковое")
    infos = P.discover(d, {"aaa": P.sha256_file(d / "aaa.py"), "bbb": P.sha256_file(d / "bbb.py")},
                       {"aaa", "bbb"})
    by_stem = {i.stem: i for i in infos}
    assert by_stem["aaa"].enabled
    assert not by_stem["bbb"].enabled and "уже занято" in by_stem["bbb"].error


def test_hanging_plugin_times_out_and_others_still_report(tmp_path):
    from studio_pro.core import plugins as P
    d = tmp_path / "hang"
    _write_plugin(d, "slow", "Зависший", body="import time\n    time.sleep(3)\n    return []")
    _write_plugin(d, "fast", "Быстрый", body='return [{"level": "ok", "msg": "готово"}]')
    infos = {i.stem: i for i in P.discover(d, {"slow": P.sha256_file(d / "slow.py"),
                                              "fast": P.sha256_file(d / "fast.py")}, {"slow", "fast"})}
    mods = [(infos[k].name, P.load_module(infos[k])) for k in ("fast", "slow")]
    res = P.run_lint(mods, "x", timeout=0.3)
    msgs = [r["msg"] for r in res]
    assert any("[Быстрый] готово" in m for m in msgs)
    assert any("Зависший" in m and "не ответил" in m for m in msgs), msgs


def test_describe_shows_name_author_and_description(tmp_path):
    from studio_pro.core import plugins as P
    d = tmp_path / "desc"
    d.mkdir()
    (d / "shown.py").write_text(
        'PLUGIN = {"name": "Мой плагин", "version": "2.1", "author": "ник", "description": "Проверяет   BPM", "api": 1}\n'
        "def lint(text):\n    return []\n", encoding="utf-8")
    info = P.discover(d, {}, set())[0]
    head, desc = P.describe(info)
    assert head == "Мой плагин 2.1  ·  ник"
    assert desc == "Проверяет BPM"


def test_describe_truncates_and_marks_errors(tmp_path):
    from studio_pro.core import plugins as P
    from studio_pro.core.plugins import PluginInfo
    long_info = PluginInfo(file="x.py", name="n", description="а" * 300)
    _, desc = P.describe(long_info, max_desc=50)
    assert len(desc) == 50 and desc.endswith("…")
    bad = PluginInfo(file="bad.py", error="нет PLUGIN")
    head, desc = P.describe(bad)
    assert "ошибка" in head and "нет PLUGIN" in desc
