# -*- coding: utf-8 -*-
import time

from studio_pro.core import recent as R


def test_push_puts_newest_first_and_dedupes():
    h = []
    h = R.push(h, "/a/one.osu", now=100)
    h = R.push(h, "/b/two.osu", now=200)
    h = R.push(h, "/a/one.osu", now=300)
    assert [e["path"] for e in h] == ["/a/one.osu", "/b/two.osu"]
    assert h[0]["opened"] == 300


def test_history_is_capped():
    h = []
    for i in range(R.MAX_RECENT + 5):
        h = R.push(h, f"/x/{i}.osu", now=i)
    assert len(h) == R.MAX_RECENT and h[0]["path"] == f"/x/{R.MAX_RECENT + 4}.osu"


def test_legacy_string_history_is_read():
    h = R.normalize(["/old/a.osu", "/old/b.osu"])
    assert h == [{"path": "/old/a.osu", "opened": 0}, {"path": "/old/b.osu", "opened": 0}]
    h2 = R.push(["/old/a.osu"], "/new.osu", now=5)
    assert h2[0]["path"] == "/new.osu" and h2[1]["path"] == "/old/a.osu"


def test_bad_entries_are_skipped():
    assert R.normalize([None, 42, {"opened": 1}, {"path": "/ok.osu"}]) == [{"path": "/ok.osu", "opened": 0}]


def test_search_matches_name_and_path_case_insensitive():
    h = [{"path": "/songs/Blue Sky.osu", "opened": 1}, {"path": "/other/red.osu", "opened": 2}]
    assert [e["path"] for e in R.search(h, "blue")] == ["/songs/Blue Sky.osu"]
    assert [e["path"] for e in R.search(h, "OTHER")] == ["/other/red.osu"]
    assert R.search(h, "") == h
    assert R.search(h, "zzz") == []


def test_format_date_and_unknown():
    assert R.format_date(0) == "—"
    stamp = time.mktime((2026, 3, 5, 14, 7, 0, 0, 0, -1))
    assert R.format_date(stamp) == "05.03.2026 14:07"


def test_history_dialog_filters_and_opens(tmp_path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from studio_pro.ui.recent_dialog import RecentDialog
    real = tmp_path / "blue.osu"
    real.write_text("x", encoding="utf-8")
    opened = []
    dlg = RecentDialog([{"path": str(real), "opened": 0}, {"path": "/none/red.osu", "opened": 0}],
                       opened.append)
    assert len(dlg.visible_paths()) == 2
    dlg.search.setText("blue")
    assert dlg.visible_paths() == [str(real)]
    dlg._open_current(dlg.lst.item(0))
    assert opened == [str(real)]
