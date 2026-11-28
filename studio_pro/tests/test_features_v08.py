# -*- coding: utf-8 -*-

from studio_pro.core.diff import diff_osu
from studio_pro.core.library import scan_songs
from studio_pro.core.palette import DARK, LIGHT, THEMES
from studio_pro.core.recent import MAX_RECENT, push
from studio_pro.core.report import to_markdown

MAP_A = ("osu file format v14\n\n[Metadata]\nTitle:T\n\n[Difficulty]\nCircleSize:4\n\n[HitObjects]\n"
         "100,100,1000,1,0,0:0:0:0:\n200,100,1200,1,0,0:0:0:0:\n300,100,1400,1,0,0:0:0:0:\n")
MAP_B = ("osu file format v14\n\n[Metadata]\nTitle:T\n\n[Difficulty]\nCircleSize:4\n\n[HitObjects]\n"
         "100,100,1000,1,0,0:0:0:0:\n210,100,1200,1,0,0:0:0:0:\n300,100,1450,1,0,0:0:0:0:\n400,100,1600,1,0,0:0:0:0:\n")


def test_recent_push_orders_dedupes_and_caps():
    r = []
    for i in range(MAX_RECENT + 5):
        r = push(r, f"/m/{i}.osu")
    assert len(r) == MAX_RECENT and r[0]["path"] == f"/m/{MAX_RECENT + 4}.osu"
    r = push(r, f"/m/{MAX_RECENT + 2}.osu")
    assert r[0]["path"].endswith(f"{MAX_RECENT + 2}.osu") and len(r) == MAX_RECENT


def test_report_markdown_has_rows_and_escapes_pipes():
    md = to_markdown("Отчёт", [("ok", "Длина | норм"), ("err", "плохо")], source="a.osu")
    assert md.startswith("# Отчёт")
    assert "Длина / норм" in md and "❌ | плохо" in md
    assert "`a.osu`" in md


def test_report_empty_says_no_issues():
    assert "Замечаний нет" in to_markdown("X", [])


def test_scan_songs_reads_beatmapset_ids(tmp_path):
    s1 = tmp_path / "123 Artist - Song"
    s1.mkdir()
    (s1 / "a [Easy].osu").write_text("[Metadata]\nTitle:x\nBeatmapSetID:123\n", encoding="utf-8")
    (s1 / "a [Hard].osu").write_text("[Metadata]\nBeatmapSetID:123\n", encoding="utf-8")
    s2 = tmp_path / "456 Other"
    s2.mkdir()
    (s2 / "b.osu").write_text("[Metadata]\nBeatmapSetID:456\n", encoding="utf-8")
    (s2 / "broken.osu").write_text("no metadata at all", encoding="utf-8")
    found = scan_songs(str(tmp_path))
    assert found == {123: 2, 456: 1}


def test_scan_songs_missing_folder_is_empty(tmp_path):
    assert scan_songs(str(tmp_path / "nope")) == {}
    assert scan_songs("") == {}


def test_diff_detects_changed_added_and_removed():
    d = diff_osu(MAP_A, MAP_B)
    assert d["a_count"] == 3 and d["b_count"] == 4
    assert d["added"] == 1 and d["removed"] == 0
    fields = {(c["index"], c["field"]) for c in d["changes"]}
    assert (2, "x") in fields and (3, "время") in fields


def test_diff_identical_has_no_changes():
    d = diff_osu(MAP_A, MAP_A)
    assert d["changes"] == [] and d["added"] == 0 and d["removed"] == 0


def test_palettes_have_same_keys():
    assert set(DARK) == set(LIGHT)
    assert set(THEMES) == {"dark", "light"}


def test_search_label_marks_downloaded_sets():
    from studio_pro.ui.pages.search import item_label
    it = {"id": 123, "artist": "A", "title": "T", "creator": "C", "status": "ranked"}
    assert item_label(it, {123: 2}).startswith("✓ ")
    assert not item_label(it, {999: 1}).startswith("✓")


def test_recent_remember_persists_and_caps():
    from studio_pro.core.recent import remember
    from studio_pro.config import load_settings
    for i in range(MAX_RECENT + 3):
        remember(f"/x/{i}.osu")
    saved = load_settings()["recent_files"]
    assert len(saved) == MAX_RECENT and saved[0]["path"] == f"/x/{MAX_RECENT + 2}.osu"
