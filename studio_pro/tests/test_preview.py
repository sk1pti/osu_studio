# -*- coding: utf-8 -*-
import numpy as np

from studio_pro.core import preview as P


def _notes():
    return [
        {"t": 1000, "kind": "circle"},
        {"t": 2000, "kind": "slider", "end_t": 2400},
        {"t": 3000, "kind": "circle"},
    ]


def test_click_times_include_slider_ends():
    assert P.click_times(_notes()) == [1000, 2000, 2400, 3000]


def test_energy_is_at_note_times_not_between(tmp_path):
    sr = P.SR
    x = P.render(_notes(), duration_ms=4000, track_path=None, sr=sr)
    def energy_at(ms):
        i = int(sr * ms / 1000)
        return float(np.abs(x[i:i + int(sr * 0.02)]).mean())
    assert energy_at(1000) > 10 * energy_at(1500)
    assert energy_at(2400) > 10 * energy_at(2700)


def test_write_and_read_back(tmp_path):
    import wave
    x = P.render(_notes(), duration_ms=4000)
    path = P.write_wav(tmp_path / "p.wav", x)
    with wave.open(path, "rb") as w:
        assert w.getframerate() == P.SR and w.getnchannels() == 1
        assert w.getnframes() == len(x)


def test_track_is_mixed_when_wav(tmp_path):
    import sys, os
    sys.path.insert(0, os.path.dirname(__file__))
    from test_analysis import _click_wav
    track = tmp_path / "t.wav"
    _click_wav(track, bpm=120.0, offset_ms=0, seconds=4)
    with_track = P.render(_notes(), duration_ms=4000, track_path=track)
    clicks_only = P.render(_notes(), duration_ms=4000)
    assert not np.allclose(with_track, clicks_only)
