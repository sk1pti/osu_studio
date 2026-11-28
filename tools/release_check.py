# -*- coding: utf-8 -*-
"""Проверка перед релизом: версии совпадают, личных данных нет, обязательные файлы на месте.

Запуск: python tools/release_check.py  (код выхода 0 — можно собирать релиз).
Проверяет только то, что можно проверить по файлам. Сборку exe и подпись проверяет build_release.bat.
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

REQUIRED = [
    "LICENSE", "README.md", "PRIVACY.md", "THIRD_PARTY_LICENSES.md", "CHANGELOG.md", "PLUGINS.md",
    "SERVER.md", "BUILD.md", "pyproject.toml", "requirements.txt", "run_studio.py", "build_exe.spec",
    "build_exe.bat", "build_release.bat", "installer/osu_studio.iss", "studio_pro/config.py",
    "studio_pro/ui/assets/app.ico",
]

# Файлы и папки, которых в релизе быть не должно: данные конкретной машины или рабочие папки
FORBIDDEN_PATHS = [
    "utils", "plugins", "skins_library", "lazer_export", "journal", "1_input", "2_references",
    "3_wip_projects", "4_ready_osz",
    "build", "dist", ".venv",
]

# Публичный владелец репозитория (GitHub) — не личные данные; всё остальное проверяем по шаблонам
ALLOWED_PUBLIC = {"sk1pti"}

PERSONAL_PATTERNS = {
    "путь Windows-пользователя": re.compile(r"[A-Za-z]:\\+Users\\+[^\\\s\"']+", re.I),
    "путь Linux-пользователя": re.compile(r"/home/[a-z0-9_]+/"),
    "внутренний путь песочницы": re.compile(r"/mnt/user-data|/home/claude"),
    "рабочая папка автора": re.compile(r"osu_create|release_ready", re.I),
    "e-mail": re.compile(r"[\w.+-]+@(?!\d)[\w-]+\.[a-z]{2,}", re.I),   # «name@2x.png» — не почта
    "непустой секрет": re.compile(r"(client_secret|OSU_SERVER_ADMIN_TOKEN)\s*[=:]\s*['\"]?[A-Za-z0-9_\-]{12,}"),
}
SKIP_EXT = {".png", ".jpg", ".jpeg", ".ico", ".zip", ".osz", ".osu", ".wav", ".mp3", ".ogg", ".pyc", ".svg"}
SKIP_DIRS = {".git", "__pycache__", ".venv", "build", "dist"}
# Эти файлы содержат образцы шаблонов личных данных (для проверки и тестов) — их не сканируем
SKIP_FILES = {os.path.join("tools", "release_check.py"), os.path.join("studio_pro", "tests", "test_release.py")}


def read_version():
    """Версии из config.py, pyproject.toml, верхней записи CHANGELOG и .iss."""
    out = {}
    cfg = open(os.path.join(ROOT, "studio_pro", "config.py"), encoding="utf-8").read()
    m = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', cfg)
    out["config.py"] = m.group(1) if m else None
    pyp = open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8").read()
    m = re.search(r'^version\s*=\s*"([^"]+)"', pyp, re.M)
    out["pyproject.toml"] = m.group(1) if m else None
    log = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    m = re.search(r"^## (\d+\.\d+\.\d+)\s*$", log, re.M)
    out["CHANGELOG.md (верхняя запись)"] = m.group(1) if m else None
    iss = open(os.path.join(ROOT, "installer", "osu_studio.iss"), encoding="utf-8").read()
    m = re.search(r'#define AppVersion "([^"]+)"', iss)
    out["installer (AppVersion по умолчанию)"] = m.group(1) if m else None
    return out


def check_versions(versions):
    problems = []
    values = {v for v in versions.values() if v}
    if None in versions.values():
        missing = [k for k, v in versions.items() if not v]
        problems.append("не найдена версия в: " + ", ".join(missing))
    if len(values) > 1:
        problems.append("версии не совпадают: " + "; ".join(f"{k}={v}" for k, v in versions.items()))
    return problems


def check_required(root=ROOT):
    return [f"нет обязательного файла: {p}" for p in REQUIRED if not os.path.exists(os.path.join(root, p))]


def check_forbidden(root=ROOT):
    return [f"лишнее в релизе: {p}" for p in FORBIDDEN_PATHS if os.path.exists(os.path.join(root, p))]


def scan_personal(root=ROOT):
    """Ищет личные данные и секреты в текстовых файлах. Возвращает [(файл, строка, что нашли)]."""
    hits = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            ext = os.path.splitext(name)[1].lower()
            if ext in SKIP_EXT:
                continue
            path = os.path.join(dirpath, name)
            if os.path.relpath(path, root) in SKIP_FILES:
                continue
            try:
                text = open(path, encoding="utf-8").read()
            except (UnicodeDecodeError, OSError):
                continue
            for lineno, line in enumerate(text.splitlines(), 1):
                for label, rx in PERSONAL_PATTERNS.items():
                    for m in rx.finditer(line):
                        token = m.group(0)
                        if label == "e-mail" and token.split("@")[-1].endswith(("example.com", "example.org")):
                            continue
                        if token.lower().endswith(("@github.com", "noreply.github.com")):
                            continue   # служебный адрес GitHub Actions, не личная почта
                        if any(p in token.lower() for p in ALLOWED_PUBLIC):
                            continue
                        rel = os.path.relpath(path, root)
                        hits.append((rel, lineno, label))
    return hits


def run(root=ROOT):
    problems = []
    problems += check_versions(read_version())
    problems += check_required(root)
    problems += check_forbidden(root)
    for rel, lineno, label in scan_personal(root):
        problems.append(f"{label}: {rel}:{lineno}")
    return problems


def main():
    problems = run()
    if problems:
        print("Релиз НЕ готов:")
        for p in problems:
            print("  -", p)
        return 1
    versions = read_version()
    print("Релиз готов по проверкам файлов. Версия:", versions["config.py"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
