# -*- coding: utf-8 -*-
"""Извлечение своих файлов из папки osu!lazer по содержимому: аудио, фоны и .osu.

Названия из базы client.realm здесь не читаются: файлы определяются по сигнатуре, а имя карты — по её тексту.
Дубликаты (одинаковое содержимое) сохраняются один раз, по SHA-256.
"""
import hashlib
import os
import re
from pathlib import Path

from .lazer import files_dir, sniff

IMAGE_MIN = 1024
BG_SIGNATURES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")


def _image_ext(head):
    if head.startswith(BG_SIGNATURES[0]):
        return ".png"
    if head.startswith(BG_SIGNATURES[1]):
        return ".jpg"
    return None


def _safe(name):
    return re.sub(r"[^\w\-. \[\]()]+", "_", name).strip(" .")[:120] or "map"


def _osu_name(text):
    """Имя для .osu по содержимому: «Исполнитель - Название [Версия].osu»."""
    def field(key):
        m = re.search(rf"^{key}:(.*)$", text, re.M)
        return m.group(1).strip() if m else ""
    artist, title, version = field("Artist"), field("Title"), field("Version")
    base = f"{artist} - {title}" if artist else title or "map"
    if version:
        base += f" [{version}]"
    return _safe(base) + ".osu"


def extract_media(lazer_dir, out_dir):
    """Копирует аудио, фоны и карты из кеша lazer в out_dir. Возвращает словарь счётчиков и список ошибок."""
    root = files_dir(lazer_dir)
    out = Path(out_dir)
    for sub in ("audio", "backgrounds", "osu"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    counts = {"audio": 0, "backgrounds": 0, "osu": 0, "duplicates": 0}
    seen = set()
    errors = []
    if root is None:
        errors.append("кеш lazer не найден: проверьте папку данных osu!lazer")
        return {"counts": counts, "errors": errors}
    for dirpath, _, names in os.walk(root):
        for n in names:
            p = os.path.join(dirpath, n)
            try:
                data = Path(p).read_bytes()
            except OSError as e:
                errors.append(f"{n}: {e}")
                continue
            digest = hashlib.sha256(data).hexdigest()
            kind = sniff(p)
            if kind in ("mp3", "ogg", "wav"):
                target = out / "audio" / f"{digest[:16]}.{kind}"
                bucket = "audio"
            elif kind == "osu":
                target = out / "osu" / _osu_name(data[:8192].decode("utf-8", errors="replace"))
                bucket = "osu"
            else:
                ext = _image_ext(data[:16]) if len(data) >= IMAGE_MIN else None
                if not ext:
                    continue
                target = out / "backgrounds" / f"{digest[:16]}{ext}"
                bucket = "backgrounds"
            if digest in seen:
                counts["duplicates"] += 1
                continue
            seen.add(digest)
            if target.exists() and target.read_bytes() != data:
                target = target.with_name(f"{target.stem}_{digest[:8]}{target.suffix}")
            target.write_bytes(data)
            counts[bucket] += 1
    return {"counts": counts, "errors": errors}


def dedupe_folder(folder):
    """Удаляет повторы по содержимому внутри папки (оставляет первый файл). Возвращает число удалённых."""
    seen, removed = {}, 0
    for f in sorted(Path(folder).rglob("*")):
        if not f.is_file():
            continue
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        if digest in seen:
            f.unlink()
            removed += 1
        else:
            seen[digest] = f
    return removed
