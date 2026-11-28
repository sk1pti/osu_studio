# -*- coding: utf-8 -*-
"""Изменение скорости и нарезка аудио через ffmpeg. Без ffmpeg функции не работают и говорят об этом прямо."""
import shutil
import subprocess
from pathlib import Path

RATE_MIN, RATE_MAX = 0.5, 2.0    # диапазон фильтра atempo в ffmpeg


def ffmpeg_path():
    return shutil.which("ffmpeg")


def _require():
    exe = ffmpeg_path()
    if not exe:
        raise RuntimeError("для Rate и нарезки нужен ffmpeg: установите его и добавьте в PATH")
    return exe


def rate_command(src, dst, rate, exe="ffmpeg"):
    """Команда изменения скорости с сохранением тона (atempo). Бросает ValueError вне диапазона."""
    if not RATE_MIN <= float(rate) <= RATE_MAX:
        raise ValueError(f"скорость от {RATE_MIN} до {RATE_MAX}, получено {rate}")
    return [exe, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
            "-filter:a", f"atempo={float(rate):.4f}", "-vn", str(dst)]


def clip_command(src, dst, start_ms, end_ms, exe="ffmpeg"):
    if end_ms <= start_ms or start_ms < 0:
        raise ValueError("конец фрагмента должен быть больше начала, и начало не меньше нуля")
    return [exe, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{start_ms / 1000:.3f}",
            "-to", f"{end_ms / 1000:.3f}", "-i", str(src), "-vn", "-c", "copy", str(dst)]


def rate_audio(src, dst, rate):
    exe = _require()
    subprocess.run(rate_command(src, dst, rate, exe), check=True, timeout=600)
    return Path(dst)


def clip_audio(src, dst, start_ms, end_ms):
    exe = _require()
    subprocess.run(clip_command(src, dst, start_ms, end_ms, exe), check=True, timeout=600)
    return Path(dst)
