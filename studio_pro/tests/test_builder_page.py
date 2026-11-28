# -*- coding: utf-8 -*-
import glob
import os
import zipfile

from studio_pro import config
from studio_pro.core.io import get_val

OSU = ("osu file format v14\n\n[General]\nAudioFilename: a.mp3\n\n[Metadata]\nTitle:Old\nArtist:OldA\n"
       "Creator:OldC\nVersion:V\n\n[Difficulty]\nCircleSize:4\n\n[HitObjects]\n256,192,1000,1,0,0:0:0:0:\n")


import pytest


@pytest.fixture(autouse=True)
def _no_modal_dialogs(monkeypatch):
    """Модальное окно в тесте зависает навсегда. Вместо этого падаем сразу, с текстом ошибки."""
    from PySide6.QtWidgets import QMessageBox

    def fail(*args, **kwargs):
        raise RuntimeError("модальное окно в тесте: " + " | ".join(str(a) for a in args[1:3]))
    monkeypatch.setattr(QMessageBox, "critical", staticmethod(fail))
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(fail))


def test_builder_page_passes_metadata_into_osz(window, tmp_path):
    page = window.pages["build"]
    d = tmp_path / "m.osu"
    d.write_text(OSU, encoding="utf-8")
    audio = tmp_path / "a.mp3"
    audio.write_bytes(b"ID3")
    window.build_files = [str(d)]
    page.f_audio.setText(str(audio))
    page.f_name.setText("Страничный сет")
    page.meta["Title"].setText("  Новое   название ")
    page.meta["Tags"].setText("jump aim")
    page.f_versions.setText("")
    page.action_build()
    out = glob.glob(os.path.join(config.D_OUT, "*Страничный*.osz"))
    assert out, "сет должен появиться в папке готовых карт"
    with zipfile.ZipFile(out[0]) as z:
        osu_name = next(n for n in z.namelist() if n.endswith(".osu"))
        text = z.read(osu_name).decode("utf-8").replace("\r\n", "\n")
    assert get_val(text, "Title") == "Новое название"
    assert get_val(text, "Tags") == "jump aim"
    assert get_val(text, "Creator") == "OldC"           # пустое поле не трогаем


def test_builder_page_prefs_remember_metadata(window):
    page = window.pages["build"]
    page.meta["Source"].setText("мой источник")
    prefs = page.prefs()
    assert prefs["build_meta"]["Source"] == "мой источник"
