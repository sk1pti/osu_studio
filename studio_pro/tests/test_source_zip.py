# -*- coding: utf-8 -*-
"""Архив исходников: нет сборки, личных данных и рабочих папок; код и документация на месте."""
import importlib.util
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load():
    spec = importlib.util.spec_from_file_location("make_source_zip", ROOT / "tools" / "make_source_zip.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_source_zip_has_code_and_docs_but_no_user_data():
    mod = _load()
    out = mod.make_zip(tempfile.mkdtemp(), str(ROOT))
    names = zipfile.ZipFile(out).namelist()
    assert any(n.endswith("studio_pro/config.py") for n in names)
    assert any(n.endswith("LICENSE") for n in names)
    assert any(n.endswith("installer/osu_studio.iss") for n in names)
    bad = [n for n in names if any(f"/{d}/" in n or n.endswith(f"/{d}") for d in mod.EXCLUDE_DIRS)
           or n.endswith(mod.EXCLUDE_SUFFIX) or n.split("/")[-1] in mod.EXCLUDE_FILES]
    assert bad == [], bad


def test_source_zip_name_has_version():
    mod = _load()
    out = mod.make_zip(tempfile.mkdtemp(), str(ROOT))
    assert Path(out).name == f"osu_studio_source_{mod.app_version(str(ROOT))}.zip"
