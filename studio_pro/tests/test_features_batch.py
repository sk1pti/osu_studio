# -*- coding: utf-8 -*-
"""Пять фишек: выравнивание по сетке, подсказки по уровню, полоса по времени, правила в чек-листе, поиск в настройках."""
import math

import pytest

from studio_pro.core.grid_align import align_map, snap_time
from studio_pro.core.level_hints import fit_level, hint, issue_counts
from studio_pro.core.parser import parse_osu
from studio_pro.core.publish_check import publish_checklist

HEAD = ("osu file format v14\n\n[General]\nAudioFilename: a.mp3\nMode: 0\n\n[Metadata]\nTitle:T\nArtist:A\n"
        "Creator:C\nVersion:V\nTags:a b\n\n[Difficulty]\nCircleSize:4\nApproachRate:9\nOverallDifficulty:8\n"
        "HPDrainRate:5\nSliderMultiplier:1.4\n\n[TimingPoints]\n0,500,4,2,1,60,1,0\n\n[HitObjects]\n")


def _map(objs):
    return HEAD + "\n".join(objs) + "\n"


def _grid_notes(n=20, shift=0):
    out, t = [], 1000
    for i in range(n):
        x = int(256 + 150 * math.cos(i * 0.4))
        y = int(192 + 110 * math.sin(i * 0.4))
        out.append(f"{x},{y},{t + (shift if i % 3 == 0 else 0)},1,0,0:0:0:0:")
        t += 250
    return out


# ── 2. выравнивание по сетке ────────────────────────────────────────────
def test_snap_moves_only_near_misses():
    assert snap_time(1003, 1000, 500) == (1000, -3.0)     # 3 мс от сетки — встаёт
    assert snap_time(1125, 1000, 500) == (1125, 0.0)      # ровно на четверти бита — не трогаем
    assert snap_time(1060, 1000, 500)[1] == 0.0           # дальше 8 мс — не трогаем


def test_align_map_moves_near_misses_and_reports_count():
    text = _map(_grid_notes(shift=5))
    new_text, moved = align_map(text)
    assert moved > 0
    old_t = [o["t"] for o in parse_osu(text)["objs"]]
    new_t = [o["t"] for o in parse_osu(new_text)["objs"]]
    assert all(abs(n - o) <= 8 for n, o in zip(new_t, old_t))
    assert new_t != old_t


def test_align_map_without_red_point_is_clear_error():
    text = HEAD.replace("0,500,4,2,1,60,1,0", "0,-100,4,2,1,60,0,0") + "256,192,1000,1,0,0:0:0:0:\n"
    with pytest.raises(ValueError, match="красной"):
        align_map(text)


def test_align_keeps_line_endings():
    text = _map(_grid_notes(4, shift=2)).replace("\n", "\r\n")
    new_text, _ = align_map(text)
    assert new_text.count("\r\n") == new_text.count("\n")


# ── 4. подсказки по уровню ──────────────────────────────────────────────
def test_fit_level_finds_lowest_clean_level():
    jumpy = _map(["50,50,1000,1,0,0:0:0:0:", "300,50,1150,1,0,0:0:0:0:"])
    counts = issue_counts(jumpy)
    assert counts["easy"] >= 1
    # прыжок 250 px за 150 мс = 1.67 px/мс: мешает «лёгкому» и «обычному» (порог 1.0 и 1.6), на «сложном» (2.0) проходит
    assert fit_level(jumpy) == "hard"


def test_hint_names_problems_and_clean_case():
    jumpy = _map(["50,50,1000,1,0,0:0:0:0:", "300,50,1150,1,0,0:0:0:0:"])
    text = hint(jumpy, "easy")
    assert "Уровень" in text and "мешают" in text
    calm = _map([f"{100 + i * 40},100,{1000 + i * 600},1,0,0:0:0:0:" for i in range(4)])
    assert "без замечаний" in hint(calm, "expert")


# ── 6. правила рейта в чек-листе публикации ─────────────────────────────
def test_publish_checklist_includes_rules_item():
    items = publish_checklist(_map(_grid_notes()), audio_exists=True)
    assert any(i["title"].startswith("Правила рейта") for i in items)


# ── 8 и 11: интерфейс ───────────────────────────────────────────────────
@pytest.fixture(scope="module")
def window():
    from PySide6.QtWidgets import QApplication
    from studio_pro.ui.theme import apply_theme
    from studio_pro.ui.app import App
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    win = App()
    win.show()
    yield win
    win.close()


def test_settings_search_filters_toggles(window):
    window.switch_page("settings")
    sp = window.pages["settings"]
    sp.apply_search("заставка")
    assert sp.t_splash.isHidden() is False
    assert sp.t_music.isHidden() is True
    sp.apply_search("")
    assert sp.t_music.isHidden() is False and sp.t_splash.isHidden() is False


def test_timeline_map_positions_markers():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from studio_pro.ui.timeline_map import TimelineMap
    tm = TimelineMap()
    tm.resize(400, 60)
    tm.set_data([1000, 2000, 3000], [(2000, "замечание")])
    assert tm.x_of(1000, 400) == pytest.approx(0.0)
    assert tm.x_of(3000, 400) == pytest.approx(400.0)
    assert tm.x_of(2000, 400) == pytest.approx(200.0)


def test_lint_page_has_align_button_and_timeline(window):
    from PySide6.QtWidgets import QPushButton
    window.switch_page("lint")
    page = window.pages["lint"]
    texts = [b.text() for b in page.view.findChildren(QPushButton)]
    assert "Выровнять по сетке" in texts
    assert page.tmap is not None


def test_spinner_duration_survives_alignment():
    text = _map(["256,192,1003,12,0,4503,0", "50,50,4000,1,0,0:0:0:0:"])
    new_text, moved = align_map(text)
    assert moved == 1
    spin = parse_osu(new_text)["objs"][0]
    assert spin["kind"] == "spinner"
    old = parse_osu(text)["objs"][0]
    assert (spin["end"] - spin["t"]) == (old["end"] - old["t"])


def test_alignment_follows_tempo_change():
    """После смены темпа ноты выравниваются по новой сетке, а не по первой."""
    head = HEAD.replace("0,500,4,2,1,60,1,0", "0,500,4,2,1,60,1,0\n4000,400,4,2,1,60,1,0")
    # до смены сетка 500 мс (от 0), после — 400 мс (от 4000): нота на 4400 мс точно на сетке 400 мс
    text = head + "256,192,4402,1,0,0:0:0:0:\n50,50,4000,1,0,0:0:0:0:\n"
    new_text, _ = align_map(text)
    t = [o["t"] for o in parse_osu(new_text)["objs"] if o["x"] == 256][0]
    assert t == 4400


def test_slider_duration_preserved_when_start_shifts():
    """Конец слайдера считается от начала и длины, поэтому при сдвиге длительность не меняется."""
    from studio_pro.core.playability import slider_end_ms
    text = _map(["100,100,1003,2,0,L|200:100,1,140"])
    new_text, moved = align_map(text)
    assert moved == 1
    old = parse_osu(text)
    new = parse_osu(new_text)
    d_old = slider_end_ms(old["objs"][0], old["tp"], old["sm"]) - old["objs"][0]["t"]
    d_new = slider_end_ms(new["objs"][0], new["tp"], new["sm"]) - new["objs"][0]["t"]
    assert d_new == pytest.approx(d_old)
