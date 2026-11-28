# -*- coding: utf-8 -*-
"""Проверяет плагины в community/ и собирает community/catalog.json для программы.

Проверки те же, что на сервере: хеш файла, подпись автора, автоматический разбор опасного кода.
Любая ошибка — код выхода 1 (в CI это ломает проверку pull request).

  python tools/build_catalog.py --check    только проверка, файл не пишется
  python tools/build_catalog.py            проверка и запись community/catalog.json
"""
import datetime
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "studio_pro"))

from studio_pro.core.signing import plugin_message, sha256_hex, verify  # noqa: E402
from studio_server.checks import check_source  # noqa: E402

RAW_BASE = "https://raw.githubusercontent.com/sk1pti/osu_studio/main"
REQUIRED = ("name", "version", "author", "description", "pubkey", "signature", "source_file")
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def load_plugins(community_dir):
    """Возвращает (плагины, ошибки). Плагин — словарь записи каталога; ошибки — строки с именем папки."""
    plugins, errors = [], []
    base = os.path.join(community_dir, "plugins")
    if not os.path.isdir(base):
        return plugins, errors
    for folder in sorted(os.listdir(base)):
        path = os.path.join(base, folder)
        manifest = os.path.join(path, "manifest.json")
        if not os.path.isfile(manifest):
            continue
        try:
            with open(manifest, encoding="utf-8") as f:
                m = json.load(f)
        except (OSError, ValueError) as e:
            errors.append(f"{folder}: manifest.json не читается: {e}")
            continue
        missing = [k for k in REQUIRED if not str(m.get(k, "")).strip()]
        if missing:
            errors.append(f"{folder}: не заполнено в manifest.json: {', '.join(missing)}")
            continue
        src_name = os.path.basename(str(m["source_file"]))
        src_path = os.path.join(path, src_name)
        if not os.path.isfile(src_path):
            errors.append(f"{folder}: нет файла {src_name}")
            continue
        with open(src_path, "rb") as f:
            raw = f.read()
        digest = sha256_hex(raw)
        problems = []
        if m.get("sha256") and m["sha256"] != digest:
            problems.append("sha256 в manifest не совпадает с файлом (файл изменили после подписи)")
        if not verify(m["pubkey"], plugin_message(m["name"], m["version"], digest), m["signature"]):
            problems.append("подпись не совпадает с автором, именем, версией и файлом")
        problems += [f"опасный код: {p}" for p in check_source(raw.decode("utf-8", errors="replace"))]
        if problems:
            errors += [f"{folder}: {p}" for p in problems]
            continue
        plugins.append({
            "name": m["name"], "version": m["version"], "author": m["author"],
            "description": str(m["description"])[:1000], "pubkey": m["pubkey"], "signature": m["signature"],
            "sha256": digest,
            "source_url": f"{RAW_BASE}/community/plugins/{folder}/{src_name}",
        })
    return plugins, errors


def load_revoked(community_dir):
    path = os.path.join(community_dir, "revoked.json")
    if not os.path.isfile(path):
        return [], []
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        return [], [f"revoked.json не читается: {e}"]
    items = data.get("revoked", []) if isinstance(data, dict) else []
    bad = [x for x in items if not isinstance(x, str) or not HEX64.match(x)]
    if bad:
        return [], [f"revoked.json: некорректные sha256: {bad[:3]}"]
    return sorted(set(items)), []


def build(community_dir):
    plugins, e1 = load_plugins(community_dir)
    revoked, e2 = load_revoked(community_dir)
    catalog = {"schema": 1, "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "plugins": plugins, "revoked": revoked}
    return catalog, e1 + e2


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    community = os.path.join(ROOT, "community")
    catalog, errors = build(community)
    if errors:
        print("Каталог НЕ собран, ошибки:")
        for e in errors:
            print("  -", e)
        return 1
    print(f"Плагинов в каталоге: {len(catalog['plugins'])}, отозвано версий: {len(catalog['revoked'])}")
    if "--check" in args:
        print("Проверка пройдена.")
        return 0
    out = os.path.join(community, "catalog.json")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("Записано:", os.path.relpath(out, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
