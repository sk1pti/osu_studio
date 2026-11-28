# -*- coding: utf-8 -*-
"""Кеш osu!lazer: файлы лежат в папке files под именами-хешами, без расширений.

Тип файла определяется по первым байтам. Связать аудио с названием карты можно только через
базу client.realm; эта версия её не читает, поэтому треки показываются по хешу.
"""
import os
import sys
from pathlib import Path

HEAD = 32


def default_lazer_dir():
    """Папка данных osu!lazer. Можно переопределить переменной OSU_LAZER_DIR."""
    env = os.environ.get("OSU_LAZER_DIR")
    if env:
        return Path(env)
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        return Path(base) / "osu" if base else None
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "osu"
    return Path.home() / ".local" / "share" / "osu"


def files_dir(lazer_dir):
    if not lazer_dir:
        return None
    p = Path(lazer_dir) / "files"
    return p if p.is_dir() else None


def sniff(path):
    """Возвращает 'mp3', 'ogg', 'wav', 'osu' или None по содержимому файла."""
    try:
        with open(path, "rb") as f:
            head = f.read(HEAD)
    except OSError:
        return None
    if head.startswith(b"ID3") or (len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0):
        return "mp3"
    if head.startswith(b"OggS"):
        return "ogg"
    if head.startswith(b"RIFF") and head[8:12] == b"WAVE":
        return "wav"
    if head.startswith(b"osu file format"):
        return "osu"
    return None


def scan_lazer_audio(lazer_dir, min_bytes=16 * 1024):
    """Список треков из кеша: по одному на аудиофайл. Названия — по хешу (пока без realm)."""
    root = files_dir(lazer_dir)
    if root is None:
        return []
    tracks = []
    for dirpath, _, names in os.walk(root):
        for n in names:
            p = os.path.join(dirpath, n)
            try:
                if os.path.getsize(p) < min_bytes:
                    continue
            except OSError:
                continue
            kind = sniff(p)
            if kind in ("mp3", "ogg", "wav"):
                tracks.append({
                    "title": f"lazer {n[:8]}",
                    "artist": "",
                    "creator": "",
                    "audio": p,
                    "osu": None,
                    "source": "lazer",
                })
    tracks.sort(key=lambda t: t["title"])
    return tracks
