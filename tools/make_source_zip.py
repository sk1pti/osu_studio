# -*- coding: utf-8 -*-
"""Архив с исходным кодом для отдельной загрузки: без сборки, личных данных, кэшей и рабочих папок.

Запуск: python tools/make_source_zip.py <папка_назначения>
Имя файла: osu_studio_source_<версия>.zip. Список исключений — здесь же, проверяется тестом.
"""
import os
import re
import sys
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EXCLUDE_DIRS = {".git", ".venv", "build", "dist", "__pycache__", ".pytest_cache", "utils", "plugins",
                "1_input", "2_references", "3_wip_projects", "4_ready_osz"}
EXCLUDE_SUFFIX = (".pyc", ".sqlite", ".log")
EXCLUDE_FILES = {"settings.json", "studio.log", "cursor_trail_settings.json"}


def app_version(root=ROOT):
    text = open(os.path.join(root, "studio_pro", "config.py"), encoding="utf-8").read()
    return re.search(r'APP_VERSION = "([^"]+)"', text).group(1)


def iter_source_files(root=ROOT):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDE_DIRS)
        for name in sorted(filenames):
            if name in EXCLUDE_FILES or name.endswith(EXCLUDE_SUFFIX):
                continue
            path = os.path.join(dirpath, name)
            yield os.path.relpath(path, root).replace(os.sep, "/"), path


def make_zip(dest_dir, root=ROOT):
    os.makedirs(dest_dir, exist_ok=True)
    out = os.path.join(dest_dir, f"osu_studio_source_{app_version(root)}.zip")
    prefix = f"osu_studio_source_{app_version(root)}/"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for arc, path in iter_source_files(root):
            z.write(path, prefix + arc)
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Укажите папку назначения: python tools/make_source_zip.py dist/release")
    print(make_zip(sys.argv[1]))
