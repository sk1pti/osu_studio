# -*- coding: utf-8 -*-
"""Превью карты звуком: щелчки на нотах (и на концах слайдеров), опционально — поверх трека (WAV)."""
import wave

import numpy as np

from .rhythm import load_mono

SR = 22050
CLICK_HZ = 1800.0
CLICK_MS = 35.0


def _click(sr):
    n = int(sr * CLICK_MS / 1000.0)
    t = np.arange(n) / sr
    env = np.exp(-t * 180.0)
    return (np.sin(2 * np.pi * CLICK_HZ * t) * env * 0.5).astype(np.float32)


def click_times(notes):
    """Моменты звука: начало каждой ноты, а у слайдера — ещё и конец."""
    out = []
    for n in notes:
        out.append(n["t"])
        if n["kind"] == "slider":
            out.append(n["end_t"])
    return sorted(out)


def render(notes, duration_ms, track_path=None, sr=SR):
    """Возвращает моно float32 массив: щелчки (и трек, если это WAV)."""
    total = int(sr * (duration_ms / 1000.0)) + int(sr * 0.5)
    mix = np.zeros(total, dtype=np.float32)
    if track_path and str(track_path).lower().endswith(".wav"):
        x, _ = load_mono(track_path, sr=sr)
        mix[:min(total, len(x))] += x[:total] * 0.6
    click = _click(sr)
    for t in click_times(notes):
        i = int(sr * t / 1000.0)
        if 0 <= i < total - len(click):
            mix[i:i + len(click)] += click
    return np.clip(mix, -1.0, 1.0)


def write_wav(path, samples, sr=SR):
    pcm = (samples * 32767).astype("<i2").tobytes()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm)
    return str(path)
