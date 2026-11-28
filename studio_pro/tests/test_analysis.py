# -*- coding: utf-8 -*-
import wave

import numpy as np
import pytest

from studio_pro.core import difficulty_hint as H
from studio_pro.core import rhythm as R
from studio_pro.core.snap import red_points, snap_report

HEAD = "osu file format v14\n\n[General]\nAudioFilename: a.mp3\n\n[Difficulty]\nCircleSize:4\n\n"


def _map(timing_lines, objs):
    return HEAD + "[TimingPoints]\n" + "\n".join(timing_lines) + "\n\n[HitObjects]\n" + "\n".join(objs) + "\n"


# ── 2. Сетка ──────────────────────────────────────────────────────────
def test_red_points_parsed_and_green_ignored():
    text = _map(["0,500,4,2,1,60,1,0", "1000,-100,4,2,1,60,0,0"], [])
    assert red_points(text) == [(0.0, 500.0)]


def test_snap_all_on_quarter_grid():
    objs = [f"{100 + i * 5},100,{i * 125},1,0,0:0:0:0:" for i in range(1, 9)]
    rep = snap_report(_map(["0,500,4,2,1,60,1,0"], objs))
    assert rep["snapped"] == rep["total"] == 8
    assert rep["off_grid"] == []


def test_snap_detects_off_grid_note():
    objs = ["100,100,125,1,0,0:0:0:0:", "110,100,137,1,0,0:0:0:0:", "120,100,250,1,0,0:0:0:0:"]
    rep = snap_report(_map(["0,500,4,2,1,60,1,0"], objs))
    assert len(rep["off_grid"]) == 1 and rep["off_grid"][0]["t"] == 137


def test_snap_without_red_points_reports_error():
    rep = snap_report(_map(["0,-100,4,2,1,60,0,0"], ["100,100,0,1,0,0:0:0:0:"]))
    assert "error" in rep


# ── 3. Эвристика сложности ────────────────────────────────────────────
def test_dense_stream_is_flagged():
    objs = [f"{100 + (i % 2) * 200},100,{1000 + i * 100},1,0,0:0:0:0:" for i in range(60)]  # 10 нот/с
    segs = H.hint_segments(_map(["0,500,4,2,1,60,1,0"], objs))
    assert segs and any("плотность" in r for s in segs for r in s["reasons"])


def test_calm_map_has_no_hints():
    objs = [f"{256},{192},{1000 + i * 1000},1,0,0:0:0:0:" for i in range(20)]  # 1 нота/с на месте
    assert H.hint_segments(_map(["0,500,4,2,1,60,1,0"], objs)) == []


def test_format_hints_always_returns_lines():
    assert H.format_hints([])[0][0] == "ok"


# ── 1. Ритм по аудио ──────────────────────────────────────────────────
def _click_wav(path, bpm=120.0, offset_ms=200, seconds=12, sr=22050):
    n = int(seconds * sr)
    x = np.zeros(n, dtype=np.float32)
    period = 60.0 / bpm
    t = offset_ms / 1000.0
    click = (np.sin(2 * np.pi * 1000 * np.arange(int(0.01 * sr)) / sr) * np.hanning(int(0.01 * sr))).astype(np.float32)
    while t < seconds - 0.05:
        i = int(t * sr)
        x[i:i + len(click)] += click
        t += period
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm)


def test_bpm_detected_from_wav(tmp_path):
    f = tmp_path / "click.wav"
    _click_wav(f, bpm=120.0)
    res = R.analyse_audio(f)
    assert abs(res["bpm"] - 120.0) < 2.0


def test_phase_offset_detected(tmp_path):
    f = tmp_path / "click.wav"
    _click_wav(f, bpm=120.0, offset_ms=200)
    # Карта: первый удар в 0 мс. Аудио начинается с удара в 200 мс → карта на ~200 мс раньше.
    res = R.analyse_audio(f, map_bpm=120.0, map_first_beat_ms=0)
    assert res["phase_ms"] is not None and abs(res["phase_ms"] + 200) < 30


def test_bpm_mismatch_warning(tmp_path):
    f = tmp_path / "click.wav"
    _click_wav(f, bpm=120.0)
    res = R.analyse_audio(f, map_bpm=150.0)
    assert res["bpm_warning"] and "150" in res["bpm_warning"]


def test_non_wav_without_ffmpeg_is_clear_error(tmp_path, monkeypatch):
    monkeypatch.setattr(R.shutil, "which", lambda name: None)
    f = tmp_path / "song.mp3"
    f.write_bytes(b"ID3")
    with pytest.raises(R.AudioError, match="ffmpeg"):
        R.load_mono(f)


def test_refined_bpm_and_phase_are_accurate(tmp_path):
    f = tmp_path / "click.wav"
    _click_wav(f, bpm=120.0, offset_ms=200)
    res = R.analyse_audio(f, map_bpm=120.0, map_first_beat_ms=0)
    assert abs(res["bpm_refined"] - 120.0) < 0.5
    assert abs(res["phase_ms"] + 200) < 10
