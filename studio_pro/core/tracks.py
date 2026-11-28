# -*- coding: utf-8 -*-
"""Треки из ваших карт: читаем .osu и берём аудио, на которое он ссылается."""
import os
from pathlib import Path

from .io import get_val

HEADER_BYTES = 8192


def read_track(osu_path):
    """Возвращает словарь трека или None, если аудио не найдено."""
    try:
        with open(osu_path, "rb") as f:
            head = f.read(HEADER_BYTES).decode("utf-8", errors="replace").replace("\r\n", "\n")
    except OSError:
        return None
    name = get_val(head, "AudioFilename")
    if not name:
        return None
    audio = Path(osu_path).parent / name
    if not audio.is_file():
        return None
    return {
        "title": get_val(head, "Title") or Path(name).stem,
        "artist": get_val(head, "Artist") or "",
        "creator": get_val(head, "Creator") or "",
        "audio": str(audio),
        "osu": str(osu_path),
    }


def scan_tracks(root, progress=None):
    """Ищет .osu во вложенных папках (как в Songs) и возвращает уникальные треки по пути аудио."""
    if not root or not os.path.isdir(root):
        return []
    found, seen_audio, seen_sets = [], set(), set()
    files = [os.path.join(r, n) for r, _, names in os.walk(root) for n in names if n.lower().endswith(".osu")]
    for i, path in enumerate(files, 1):
        # Один мапсет = одна папка. У него много дифов, но трек один.
        mapset = os.path.dirname(path)
        if mapset in seen_sets:
            continue
        t = read_track(path)
        if t and t["audio"] not in seen_audio:
            seen_audio.add(t["audio"])
            seen_sets.add(mapset)
            found.append(t)
        if progress and i % 200 == 0:
            progress(i, len(files))
    found.sort(key=lambda t: (t["artist"].lower(), t["title"].lower()))
    return found


def label(track):
    base = f"{track['artist']} — {track['title']}" if track["artist"] else track["title"]
    return f"{base}  ·  {track['creator']}" if track["creator"] else base
