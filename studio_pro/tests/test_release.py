# -*- coding: utf-8 -*-
"""Проверка релиза: сам репозиторий чистый, а проверка действительно находит плохие случаи."""
import importlib.util
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def rc():
    spec = importlib.util.spec_from_file_location("release_check", ROOT / "tools" / "release_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_repository_is_release_clean(rc):
    assert rc.run(str(ROOT)) == []


def test_versions_must_match(rc):
    same = {"a": "1.0.0", "b": "1.0.0"}
    assert rc.check_versions(same) == []
    assert any("не совпадают" in p for p in rc.check_versions({"a": "1.0.0", "b": "0.9.0"}))


def test_missing_version_is_reported(rc):
    assert any("не найдена версия" in p for p in rc.check_versions({"a": None, "b": "1.0.0"}))


def test_personal_path_is_found(rc, tmp_path):
    (tmp_path / "doc.md").write_text("Файл лежит в C:\\Users\\Ivan Petrov\\osu\\x.txt\n", encoding="utf-8")
    hits = rc.scan_personal(str(tmp_path))
    assert any("Windows-пользователя" in label for _, _, label in hits)


def test_email_and_secret_are_found_but_public_owner_is_not(rc, tmp_path):
    (tmp_path / "a.md").write_text("Пишите: someone@mail.ru\n", encoding="utf-8")
    (tmp_path / "b.md").write_text("client_secret = abcdef1234567890XYZ\n", encoding="utf-8")
    (tmp_path / "c.md").write_text("https://github.com/sk1pti/osu_studio\nsupport@example.com\n", encoding="utf-8")
    labels = {label for _, _, label in rc.scan_personal(str(tmp_path))}
    assert "e-mail" in labels and "непустой секрет" in labels
    assert not any(rel == os.path.join("c.md") for rel, _, _ in rc.scan_personal(str(tmp_path)))


def test_forbidden_user_data_is_reported(rc, tmp_path):
    (tmp_path / "utils").mkdir()
    (tmp_path / "utils" / "settings.json").write_text("{}", encoding="utf-8")
    assert any("utils" in p for p in rc.check_forbidden(str(tmp_path)))


def test_required_files_checked(rc, tmp_path):
    assert any("LICENSE" in p for p in rc.check_required(str(tmp_path)))
