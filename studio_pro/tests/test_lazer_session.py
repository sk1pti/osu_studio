# -*- coding: utf-8 -*-
"""Лазер: извлечение по содержимому, дубликаты, Rate/нарезка, карточка итогов, работа без сервера."""
import io

import pytest
from PIL import Image

from studio_pro.core import audio_tools as A
from studio_pro.core import lazer_extract as LE
from studio_pro.core.session_card import REPO_URL, build_card


def _fake_lazer(root):
    files = root / "files"
    (files / "ab").mkdir(parents=True)
    (files / "cd").mkdir(parents=True)
    (files / "ef").mkdir(parents=True)
    mp3 = b"ID3" + b"\x00" * 4000
    (files / "ab" / "song1").write_bytes(mp3)
    (files / "cd" / "song1_copy").write_bytes(mp3)             # то же содержимое — дубликат
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 80, 120)).save(buf, "PNG")
    (files / "ef" / "bg").write_bytes(buf.getvalue() + b"\x00" * 2048)
    osu = ("osu file format v14\n[Metadata]\nTitle:Тестовая\nArtist:Ник\nVersion:Easy\n"
           "[HitObjects]\n256,192,1000,1,0,0:0:0:0:\n").encode("utf-8")
    (files / "ef" / "map").write_bytes(osu)
    return root


def test_extract_copies_audio_bg_osu_and_skips_duplicates(tmp_path):
    lazer = _fake_lazer(tmp_path / "lazer")
    out = tmp_path / "out"
    res = LE.extract_media(str(lazer), out)
    c = res["counts"]
    assert c["audio"] == 1 and c["backgrounds"] == 1 and c["osu"] == 1
    assert c["duplicates"] == 1
    assert any(p.suffix == ".osu" and "Ник - Тестовая" in p.name for p in (out / "osu").iterdir())


def test_extract_without_lazer_reports_error(tmp_path):
    res = LE.extract_media(str(tmp_path / "нет"), tmp_path / "out")
    assert res["errors"] and res["counts"]["audio"] == 0


def test_dedupe_folder_removes_content_repeats(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    (d / "a.bin").write_bytes(b"same")
    (d / "b.bin").write_bytes(b"same")
    (d / "c.bin").write_bytes(b"other")
    assert LE.dedupe_folder(d) == 1
    assert sorted(p.name for p in d.iterdir()) == ["a.bin", "c.bin"]


def test_rate_command_keeps_pitch_and_validates_range():
    cmd = A.rate_command("in.mp3", "out.mp3", 1.25, exe="ffmpeg")
    assert "atempo=1.2500" in cmd
    with pytest.raises(ValueError):
        A.rate_command("in.mp3", "out.mp3", 3.0, exe="ffmpeg")


def test_clip_command_validates_bounds():
    cmd = A.clip_command("in.mp3", "out.mp3", 1000, 4000, exe="ffmpeg")
    assert "-ss" in cmd and "1.000" in cmd and "4.000" in cmd
    with pytest.raises(ValueError):
        A.clip_command("in.mp3", "out.mp3", 4000, 1000, exe="ffmpeg")


def test_rate_without_ffmpeg_is_clear_error(monkeypatch, tmp_path):
    monkeypatch.setattr(A, "ffmpeg_path", lambda: None)
    with pytest.raises(RuntimeError, match="ffmpeg"):
        A.rate_audio(tmp_path / "x.mp3", tmp_path / "y.mp3", 1.0)


def test_card_contains_only_given_metrics_and_repo_link():
    card = build_card("Мой сет", [("Действий", 3), ("сборка .osz", "x.osz")])
    assert card["title"] == "Мой сет"
    assert card["footer"].endswith("github.com/sk1pti/osu_studio")
    assert card["footer"].endswith(REPO_URL.replace("https://", ""))
    assert len(card["rows"]) == 2


def test_card_is_capped_and_trimmed():
    card = build_card("x" * 200, [(f"l{i}", "v") for i in range(20)])
    assert len(card["title"]) == 80 and len(card["rows"]) == 6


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


def test_card_renders_png_with_expected_size(window, tmp_path):
    from studio_pro.ui.session_card import render_card
    img = render_card(build_card("Сессия", [("Действий", 1)]))
    assert not img.isNull() and img.width() == 1200 and img.height() == 630


def test_lazer_tab_works_offline_and_extracts(window, tmp_path, monkeypatch):
    from studio_pro.ui.pages import lazer as L
    monkeypatch.setattr(L, "EXPORT", tmp_path / "exp")
    lazer = _fake_lazer(tmp_path / "lazer")
    window.switch_page("lazer")
    page = window.pages["lazer"]
    page.f_lazer.setText(str(lazer))
    page.extract()
    exp = tmp_path / "exp"
    assert len(list((exp / "audio").glob("*"))) == 1
    assert len(list((exp / "backgrounds").glob("*"))) == 1
    assert len(list((exp / "osu").glob("*.osu"))) == 1


def test_lazer_tab_is_in_music_group(window):
    from studio_pro.ui.app import GROUPS
    assert "lazer" in GROUPS["music"]
    window.switch_page("lazer")
    assert window.current_key() == "lazer" and window.active_page == "music"


def _osu(path):
    path.write_text("osu file format v14\n[Metadata]\nTitle:T\nArtist:A\nVersion:V\n"
                    "[HitObjects]\n256,192,1000,1,0,0:0:0:0:\n", encoding="utf-8")
    return str(path)


def test_handoff_to_linter_sets_path(window, tmp_path):
    page = window.pages["lazer"]
    page.f_map.setText(_osu(tmp_path / "h.osu"))
    page.send("lint")
    assert window.current_key() == "lint"
    assert window.pages["lint"].l_path.text() == page.f_map.text().strip()


def test_handoff_to_humanize_switches_page(window, tmp_path):
    page = window.pages["lazer"]
    page.f_map.setText(_osu(tmp_path / "hz.osu"))
    page.send("humanize")
    assert window.current_key() == "humanize"


def test_handoff_to_build_adds_file_once(window, tmp_path):
    page = window.pages["lazer"]
    path = _osu(tmp_path / "b.osu")
    page.f_map.setText(path)
    before = len(window.build_files)
    page.send("build")
    page.send("build")
    assert window.build_files.count(path) == 1 and len(window.build_files) == before + 1
    window.build_files = [f for f in window.build_files if f != path]


def test_handoff_rejects_missing_file(window):
    page = window.pages["lazer"]
    page.f_map.setText("/нет/такого/файла.osu")
    before = window.current_key()
    page.send("lint")
    assert window.current_key() == before
