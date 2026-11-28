# -*- coding: utf-8 -*-
"""Журнал правок, проверка формата .osu и переход по отметкам полосы."""

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from studio_pro.core import edit_journal as J
from studio_pro.core.format_check import check_format

HEAD = ("osu file format v14\n\n[General]\nAudioFilename: a.mp3\nMode: 0\n\n[Metadata]\nTitle:T\nArtist:A\n"
        "Creator:C\nVersion:V\n\n[Difficulty]\nCircleSize:4\n\n[TimingPoints]\n0,500,4,2,1,60,1,0\n\n[HitObjects]\n")


def _map(objs, head=HEAD):
    return head + "\n".join(objs) + "\n"


# ── 1. журнал правок ────────────────────────────────────────────────────
def test_journal_records_and_reads_back():
    J.record("Мой сет", "сборка .osz", "x.osz", now=1_700_000_000)
    J.record("Мой сет", "выравнивание по сетке", "сдвинуто нот: 4", now=1_700_000_100)
    entries = J.read("Мой сет")
    assert [e["action"] for e in entries] == ["сборка .osz", "выравнивание по сетке"]
    assert entries[1]["details"] == "сдвинуто нот: 4"


def test_journal_entries_never_store_paths_from_the_caller():
    """Журнал записывает то, что передали как название и детали. Путь, переданный как детали, обрезается,
    но сам журнал полный путь к карте не добавляет: в записи только ts, action и details."""
    J.record("карта", "проверка", "ok", now=1_700_000_000)
    entry = J.read("карта")[-1]
    assert set(entry) == {"ts", "action", "details"}
    raw = (J._folder() / "карта.jsonl").read_text(encoding="utf-8")
    assert "\\" not in raw and "/home/" not in raw


def test_journal_markdown_groups_by_day_newest_first():
    entries = [{"ts": 1_700_000_000, "action": "старое", "details": ""},
               {"ts": 1_700_000_000 + 3 * 86400, "action": "новое", "details": "d"}]
    md = J.to_markdown("карта", entries)
    assert md.index("новое") < md.index("старое")
    assert md.count("## ") == 2


def test_empty_journal_says_so():
    assert "Правок пока нет" in J.to_markdown("пусто", [])


def test_report_export_keeps_its_own_markdown_function():
    from studio_pro.ui.pages import lint as L
    assert L.to_markdown.__module__.endswith("core.report")
    assert L.journal_markdown.__module__.endswith("core.edit_journal")


# ── 3. проверка формата (не совместимость с игрой) ──────────────────────
def test_good_map_passes_format_check():
    text = _map(["256,192,1000,1,0,0:0:0:0:", "100,100,1500,2,0,L|200:100,1,140",
                 "256,192,2500,12,0,3000,0"])
    assert check_format(text) == []


def test_missing_header_is_error():
    bad = _map(["256,192,1000,1,0,0:0:0:0:"]).replace("osu file format v14", "bogus")
    assert any(lvl == "err" and "заголовка" in msg for lvl, _, msg in check_format(bad))


def test_bad_curve_and_zero_length_slider():
    text = _map(["100,100,1000,2,0,Z|200:100,1,140", "100,100,2000,2,0,L|200:100,1,0"])
    msgs = [m for _, _, m in check_format(text)]
    assert any("неизвестный тип кривой" in m for m in msgs)
    assert any("нулевой или отрицательной длины" in m for m in msgs)


def test_spinner_ending_before_start_is_error():
    text = _map(["256,192,5000,12,0,4000,0"])
    assert any("раньше, чем начинается" in m for _, _, m in check_format(text))


def test_zero_beat_length_is_error():
    text = _map(["256,192,1000,1,0,0:0:0:0:"]).replace("0,500,4,2,1,60,1,0", "0,0,4,2,1,60,1,0")
    assert any("длиной бита" in m for _, _, m in check_format(text))


def test_out_of_field_is_warning_not_error():
    levels = {lvl for lvl, _, m in check_format(_map(["600,100,1000,1,0,0:0:0:0:"]))}
    assert levels == {"warn"}


def test_unknown_section_is_warning():
    text = _map(["256,192,1000,1,0,0:0:0:0:"]).replace("[Metadata]", "[Mystery]")
    assert any(lvl == "warn" and "Mystery" in m for lvl, _, m in check_format(text))


# ── 2. переход по отметкам полосы ───────────────────────────────────────
@pytest.fixture(scope="module")
def tmap():
    from PySide6.QtWidgets import QApplication
    from studio_pro.ui.timeline_map import TimelineMap
    QApplication.instance() or QApplication([])
    w = TimelineMap()
    w.resize(400, 60)
    w.set_data([1000, 2000, 3000], [(2000, "прыжок на 2 с"), (3000, "короткий интервал")])
    w.show()
    return w


def test_click_on_marker_emits_time_and_message(tmap):
    got = []
    tmap.issue_clicked.connect(lambda t, msg: got.append((t, msg)))
    x = int(round(tmap.x_of(2000, tmap.width())))
    QTest.mouseClick(tmap, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos=QPoint(x, 4))
    assert got == [(2000, "прыжок на 2 с")]


def test_click_far_from_markers_does_nothing(tmap):
    got = []
    tmap.issue_clicked.connect(lambda t, msg: got.append(t))
    QTest.mouseClick(tmap, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     pos=QPoint(int(tmap.x_of(1000, tmap.width())) + 60, 4))
    assert got == []


def test_linter_align_writes_journal_entry(tmp_path):
    from PySide6.QtWidgets import QApplication
    from studio_pro.ui.theme import apply_theme
    from studio_pro.ui.app import App
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    win = App()
    win.show()
    objs = [f"{100 + i * 20},100,{1000 + i * 250 + (3 if i % 2 else 0)},5,0,0:0:0:0:" for i in range(12)]
    osu = tmp_path / "jalign.osu"
    osu.write_text(_map(objs), encoding="utf-8")
    win.switch_page("lint")
    page = win.pages["lint"]
    page.l_path.setText(str(osu))
    page.align_grid()
    entries = J.read("jalign")
    assert any(e["action"] == "выравнивание по сетке" for e in entries)
    win.close()
