# -*- coding: utf-8 -*-
"""Локальная библиотека osu! (папка Songs): какие карты уже скачаны."""
import os
import re

_SET_RE = re.compile(rb"^BeatmapSetID\s*:\s*(\d+)", re.M)
HEADER_BYTES = 8192   # BeatmapSetID стоит в [Metadata] в самом начале файла


def scan_songs(folder, progress=None):
    """Возвращает {beatmapset_id: число_дифов}. Читает только начало каждого .osu."""
    found = {}
    if not folder or not os.path.isdir(folder):
        return found
    files = []
    for root, dirs, names in os.walk(folder):
        depth = os.path.relpath(root, folder).count(os.sep)
        if depth >= 1:
            dirs[:] = []
        files += [os.path.join(root, n) for n in names if n.lower().endswith(".osu")]
    for i, path in enumerate(files, 1):
        try:
            with open(path, "rb") as f:
                head = f.read(HEADER_BYTES)
        except OSError:
            continue
        m = _SET_RE.search(head)
        if m:
            sid = int(m.group(1))
            found[sid] = found.get(sid, 0) + 1
        if progress and i % 200 == 0:
            progress(i, len(files))
    return found
