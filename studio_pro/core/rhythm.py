# -*- coding: utf-8 -*-
"""Анализ ритма по аудио: BPM и сдвиг фазы относительно карты (нужен numpy).

WAV читается встроенным модулем. MP3/OGG/другие форматы — через ffmpeg, если он установлен
и доступен в PATH. Без ffmpeg такие файлы честно не обрабатываются.
"""
import shutil
import subprocess
import wave

import numpy as np

SR = 11025        # частота для анализа (достаточно для ритма, быстро)
HOP = 256         # шаг огибающей, ~23 мс
MIN_BPM, MAX_BPM = 60.0, 200.0


class AudioError(Exception):
    pass


def load_mono(path, sr=SR):
    """Возвращает (samples float32 mono, sr)."""
    low = str(path).lower()
    if low.endswith(".wav"):
        try:
            with wave.open(str(path), "rb") as w:
                nch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
                raw = w.readframes(n)
        except (wave.Error, OSError) as e:
            raise AudioError(f"не удалось прочитать WAV: {e}") from e
        if width != 2:
            raise AudioError("поддерживается только 16-битный WAV; сконвертируйте в 16 бит или поставьте ffmpeg")
        x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
        if nch > 1:
            x = x.reshape(-1, nch).mean(axis=1)
        return _resample(x, rate, sr), sr
    ff = shutil.which("ffmpeg")
    if not ff:
        raise AudioError("для этого формата нужен ffmpeg в PATH (или используйте WAV)")
    try:
        out = subprocess.run(
            [ff, "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(sr), "-"],
            capture_output=True, timeout=120, check=True).stdout
    except (subprocess.SubprocessError, OSError) as e:
        raise AudioError(f"ffmpeg не смог прочитать файл: {e}") from e
    return np.frombuffer(out, dtype="<i2").astype(np.float32) / 32768.0, sr


def _resample(x, src, dst):
    if src == dst or len(x) == 0:
        return x
    n = int(len(x) * dst / src)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def onset_envelope(x, sr=SR, hop=HOP):
    frames = len(x) // hop
    if frames < 4:
        return np.zeros(0, dtype=np.float32)
    energy = (x[:frames * hop].reshape(frames, hop) ** 2).mean(axis=1)
    env = np.maximum(0.0, np.diff(energy, prepend=energy[0]))
    return env.astype(np.float32)


def estimate_bpm(env, sr=SR, hop=HOP):
    """BPM по автокорреляции огибающей. Возвращает (bpm, уверенность 0..1)."""
    if len(env) < 16:
        raise AudioError("слишком короткий фрагмент для анализа ритма")
    e = env - env.mean()
    ac = np.correlate(e, e, mode="full")[len(e) - 1:]
    ac = ac / (ac[0] + 1e-9)
    fps = sr / hop
    lo, hi = int(fps * 60.0 / MAX_BPM), int(fps * 60.0 / MIN_BPM)
    hi = min(hi, len(ac) - 1)
    if hi <= lo + 2:
        raise AudioError("слишком короткий фрагмент для анализа ритма")
    lag = lo + int(np.argmax(ac[lo:hi]))
    # Параболическая интерполяция у пика: целые лаги дают шаг ~3 BPM, это слишком грубо
    frac = float(lag)
    if 0 < lag < len(ac) - 1:
        y0, y1, y2 = ac[lag - 1], ac[lag], ac[lag + 1]
        denom = y0 - 2 * y1 + y2
        if abs(denom) > 1e-12:
            frac = lag + 0.5 * (y0 - y2) / denom
    bpm = float(60.0 * fps / frac)
    conf = float(max(0.0, min(1.0, ac[lag])))
    return bpm, conf


MIN_ONSET_GAP_MS = 60.0   # два удара ближе этого — один и тот же звук (дубль на границе кадров)


def onset_times_ms(env, sr=SR, hop=HOP):
    """Времена ударов: локальные максимумы огибающей выше 90-го перцентиля, без дублей."""
    if len(env) < 3:
        return []
    thr = np.percentile(env, 90)
    peaks = [i for i in range(1, len(env) - 1)
             if env[i] > thr and env[i] >= env[i - 1] and env[i] > env[i + 1]]
    times, last = [], -1e9
    for i in peaks:
        t = (i + 0.5) * hop * 1000.0 / sr        # центр кадра: убирает среднее смещение в полкадра
        if t - last >= MIN_ONSET_GAP_MS:
            times.append(t)
            last = t
    return times


def refine_grid(onsets_ms, period0):
    """Уточняет период и фазу по ударам: линейная регрессия t_k = phase + k * period.

    Возвращает (period_ms, phase_ms). Точнее, чем период из автокорреляции, и не копит ошибку.
    """
    t = np.asarray(onsets_ms, dtype=np.float64)
    k = np.round((t - t[0]) / period0)
    if np.ptp(k) < 2:
        raise AudioError("мало ударов для уточнения ритма")
    slope, intercept = np.polyfit(k, t, 1)
    return float(slope), float(intercept)


def phase_offset_ms(env, bpm, map_first_beat_ms, sr=SR, hop=HOP):
    """Возвращает (сдвиг_мс, уточнённый_BPM). Сдвиг > 0 — карта позже аудио."""
    period0 = 60000.0 / bpm
    onsets = onset_times_ms(env, sr, hop)
    if len(onsets) < 4:
        raise AudioError("мало ударов для оценки фазы")
    period, audio_phase = refine_grid(onsets, period0)
    map_phase = map_first_beat_ms % period
    diff = (map_phase - audio_phase % period + period / 2) % period - period / 2
    return float(diff), 60000.0 / period


def analyse_audio(path, map_bpm=None, map_first_beat_ms=None):
    x, sr = load_mono(path)
    env = onset_envelope(x, sr)
    bpm, conf = estimate_bpm(env, sr)
    res = {"bpm": round(bpm, 1), "confidence": round(conf, 2), "bpm_warning": None, "phase_ms": None}
    if map_bpm:
        ratio = bpm / map_bpm
        for m in (1.0, 2.0, 0.5):
            if abs(ratio - m) / m < 0.015:
                break
        else:
            res["bpm_warning"] = f"BPM аудио {bpm:.1f} не совпадает с картой {map_bpm:.1f}"
    if map_bpm and map_first_beat_ms is not None:
        phase, refined = phase_offset_ms(env, bpm, map_first_beat_ms, sr)
        res["phase_ms"] = round(phase, 1)
        res["bpm_refined"] = round(refined, 2)
    return res
