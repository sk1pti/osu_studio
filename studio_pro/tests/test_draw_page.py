# -*- coding: utf-8 -*-
import glob
import math
import os


from studio_pro.core.parser import parse_osu


def _stroke(seconds=30, bpm=120.0):
    out, t = [], 0.0
    while t <= seconds * 1000:
        a = 2 * math.pi * t / (60000.0 / bpm * 8)
        out.append((t, 256 + 150 * math.cos(a), 192 + 120 * math.sin(a)))
        t += 20
    return out


def test_generate_writes_playable_osu(window, tmp_path):
    page = window.pages["draw"]
    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"ID3" + b"\x00" * 64)
    page.f_track.setText(str(audio))
    page.f_bpm.setText("120")
    page.f_offset.setText("0")
    page.strokes = [_stroke()]
    page.sl.setValue(2)
    page.generate()
    files = glob.glob(os.path.join(os.environ["OSU_STUDIO_HOME"], "3_wip_projects", "**", "*Drawn*.osu"),
                      recursive=True)
    assert files, "карта должна появиться в 3_wip_projects"
    info = parse_osu(open(files[0], encoding="utf-8").read())
    assert len(info["objs"]) > 20
    assert os.path.isfile(os.path.join(os.path.dirname(files[0]), "song.mp3"))


def test_generate_refuses_empty_drawing(window):
    page = window.pages["draw"]
    page.strokes = []
    page.generate()   # не должно падать; предупреждение уходит в статус-бар


def test_detect_bpm_from_click_track(tmp_path):
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    from test_analysis import _click_wav
    from studio_pro.ui.pages.draw import _detect
    f = tmp_path / "click.wav"
    _click_wav(f, bpm=120.0, offset_ms=200)
    bpm, offset, conf = _detect(str(f))
    assert abs(bpm - 120.0) < 1.0
    period = 500.0
    # сдвиг должен попасть в ту же фазу, что и удары (200 мс)
    assert min(abs((offset - 200) % period), abs((offset - 200) % period - period)) < 25


def test_autosave_restores_strokes(window):
    from studio_pro.ui.pages.draw import Page, DRAFT_PATH
    page = window.pages["draw"]
    page.strokes = [_stroke(seconds=3)]
    page._autosave()
    assert DRAFT_PATH.is_file()
    fresh = Page(window)
    assert len(fresh.strokes) == 1
    page.strokes = []
    page._autosave()


def test_density_bars_show_curve(window):
    page = window.pages["draw"]
    page.strokes = [_stroke(seconds=10)]
    page._update_stats()
    assert page.bars._data, "кривая плотности должна заполниться"
    page.strokes = []
    page._update_stats()
