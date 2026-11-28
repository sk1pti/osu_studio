# -*- coding: utf-8 -*-
"""Сквозные проверки .osz: общий модуль archive и обе страницы."""
import math
import os
import zipfile

import pytest

from studio_pro.core.archive import decode_osu_bytes, list_osu_names, map_osz


def _osu(n=40):
    lines, t = [], 1000
    for i in range(n):
        x = int(256 + 150 * math.cos(i * 0.4))
        y = int(192 + 110 * math.sin(i * 0.4))
        lines.append(f"{x},{y},{t},1,0,0:0:0:0:")
        t += 180
    return ("osu file format v14\n\n[General]\nAudioFilename: audio.mp3\n\n[Metadata]\n"
            "Title:T\nArtist:A\nCreator:C\nVersion:V\n\n[Difficulty]\nCircleSize:4\nApproachRate:9\n"
            "OverallDifficulty:8\nHPDrainRate:5\nSliderMultiplier:1.4\n\n[TimingPoints]\n0,500,4,2,1,60,1,0\n\n"
            "[HitObjects]\n" + "\n".join(lines) + "\n")


@pytest.fixture
def pack(tmp_path):
    p = tmp_path / "pack.osz"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("a [Normal].osu", _osu())
        z.writestr("a [Insane].osu", _osu().replace("Version:V", "Version:Insane"))
        z.writestr("audio.mp3", b"ID3")
    return str(p)


def test_decode_handles_bom_and_crlf():
    raw = "\ufeffosu file format v14\r\n[General]\r\n".encode("utf-8")
    assert decode_osu_bytes(raw) == "osu file format v14\n[General]\n"


def test_decode_falls_back_to_cp1251():
    raw = "Название карты".encode("cp1251")
    assert decode_osu_bytes(raw) == "Название карты"


def test_map_osz_transforms_only_osu(pack, tmp_path):
    dest = str(tmp_path / "out.osz")
    infos = map_osz(pack, dest, lambda n, t: (n, t.replace("Creator:C", "Creator:X"), n))
    assert infos == ["a [Normal].osu", "a [Insane].osu"]
    with zipfile.ZipFile(dest) as z:
        assert "audio.mp3" in z.namelist()
        assert b"Creator:X" in z.read("a [Normal].osu")
    assert len(list_osu_names(dest)) == 2


def test_humanize_file_on_osz(pack):
    from studio_pro.ui.pages.humanize import _humanize_file
    dest = _humanize_file(pack, {"seed": 1, "strength": 0.75, "organic_jitter": 2.0,
                                 "fix_micro_sliders": True})
    assert dest.endswith("_humanized.osz") and os.path.isfile(dest)
    assert len(list_osu_names(dest)) == 2


def test_cube_page_runs_osz(window, pack):
    page = window.pages["cube"]
    page._load_target_path(pack)
    assert page.cb_osz_diff.count() == 2
    page.c_path.setText(pack)
    page.action_cubify()
    out = os.path.join(os.environ["OSU_STUDIO_HOME"], "4_ready_osz", "pack_cube.osz")
    assert os.path.isfile(out)
    assert len(list_osu_names(out)) == 2
    assert page.lbl_info.text().startswith("Пак: 2")
