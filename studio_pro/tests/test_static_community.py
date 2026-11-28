# -*- coding: utf-8 -*-
"""Каталог на GitHub: подпись автора, сборка каталога, загрузка клиентом, установка, отказы и отзыв."""
import importlib.util
import io
import json
import sys
from pathlib import Path

import pytest

from studio_pro.core.server import install_plugin
from studio_pro.core.static_catalog import StaticCatalogClient

ROOT = Path(__file__).resolve().parents[2]
GOOD = ('PLUGIN = {"name": "Мой", "version": "1.0", "author": "a", "description": "d", "api": 1}\n'
        "def lint(text):\n    return []\n")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def author_tool():
    sys.path.insert(0, str(ROOT / "tools"))
    return _load(ROOT / "tools" / "author_tool.py", "author_tool_t")


@pytest.fixture
def build_catalog():
    return _load(ROOT / "tools" / "build_catalog.py", "build_catalog_t")


def _make_plugin(tmp, author_tool, name="Мой плагин", source=GOOD):
    key = tmp / "key.json"
    author_tool.keygen(str(key))
    src = tmp / "src.py"
    src.write_text(source, encoding="utf-8")
    folder = author_tool.make_manifest(str(key), str(src), name, "1.0", "Тестовый", "автор",
                                       str(tmp / "community" / "plugins" / "moi"))
    return folder


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _fake_opener(files):
    """files: {url: bytes} — имитирует сеть для StaticCatalogClient."""
    def opener(url, timeout=None):
        if isinstance(url, str):
            key = url
        else:
            key = url.full_url
        if key not in files:
            raise OSError(f"нет такого адреса: {key}")
        return _Resp(files[key])
    return opener


def test_signed_plugin_goes_through_catalog_and_installs(tmp_path, author_tool, build_catalog):
    _make_plugin(tmp_path, author_tool)
    catalog, errors = build_catalog.build(str(tmp_path / "community"))
    assert errors == [] and len(catalog["plugins"]) == 1
    entry = catalog["plugins"][0]
    files = {
        "https://example.test/catalog.json": json.dumps(catalog).encode("utf-8"),
        entry["source_url"]: GOOD.encode("utf-8"),
    }
    client = StaticCatalogClient("https://example.test/catalog.json", opener=_fake_opener(files))
    listed = client.catalog()
    assert listed[0]["name"] == "Мой плагин" and listed[0]["id"] == 0
    dest = tmp_path / "installed"
    path = install_plugin(listed[0], client, dest, revoked=client.revocations())
    assert Path(path).read_text(encoding="utf-8") == GOOD


def test_tampered_file_is_rejected_by_builder(tmp_path, author_tool, build_catalog):
    folder = _make_plugin(tmp_path, author_tool)
    (folder / "plugin.py").write_text(GOOD + "# подмена\n", encoding="utf-8")
    catalog, errors = build_catalog.build(str(tmp_path / "community"))
    assert catalog["plugins"] == [] and any("sha256" in e or "подпись" in e for e in errors)


def test_dangerous_code_is_rejected_by_builder(tmp_path, author_tool, build_catalog):
    evil = GOOD + "import subprocess\n"
    _make_plugin(tmp_path, author_tool, source=evil)
    catalog, errors = build_catalog.build(str(tmp_path / "community"))
    assert catalog["plugins"] == [] and any("опасный код" in e for e in errors)


def test_revoked_version_is_hidden_and_refused(tmp_path, author_tool, build_catalog):
    _make_plugin(tmp_path, author_tool)
    catalog, _ = build_catalog.build(str(tmp_path / "community"))
    digest = catalog["plugins"][0]["sha256"]
    (tmp_path / "community" / "revoked.json").write_text(json.dumps({"revoked": [digest]}), encoding="utf-8")
    catalog2, errors = build_catalog.build(str(tmp_path / "community"))
    assert errors == [] and catalog2["revoked"] == [digest]
    files = {"https://example.test/c.json": json.dumps(catalog2).encode("utf-8")}
    client = StaticCatalogClient("https://example.test/c.json", opener=_fake_opener(files))
    assert client.catalog() == []


def test_bad_revocation_file_is_reported(tmp_path, build_catalog):
    (tmp_path / "community").mkdir()
    (tmp_path / "community" / "revoked.json").write_text(json.dumps({"revoked": ["не-хеш"]}), encoding="utf-8")
    _, errors = build_catalog.build(str(tmp_path / "community"))
    assert errors and "revoked.json" in errors[0]


def test_static_client_refuses_http_and_server_only_functions():
    with pytest.raises(Exception):
        StaticCatalogClient("http://example.test/catalog.json")
    client = StaticCatalogClient("https://example.test/c.json", opener=_fake_opener({}))
    with pytest.raises(Exception, match="недоступно без сервера"):
        client.rules()


def test_repository_community_folder_builds_clean(build_catalog):
    catalog, errors = build_catalog.build(str(ROOT / "community"))
    assert errors == []
