# -*- coding: utf-8 -*-
"""Скины: разбор skin.ini, коллекция с обновлениями из входящих, превью без распаковки на диск."""
import io
import zipfile

import pytest
from PIL import Image

from studio_pro.core import skins as S


def _png(color):
    buf = io.BytesIO()
    Image.new("RGBA", (64, 64), color).save(buf, "PNG")
    return buf.getvalue()


def make_osk(path, name="WhiteTest", version="1.0", author="tester", combo=((198, 173, 159),)):
    ini = (f"[General]\r\n  Name: -  # {name} #-\r\n  Author: {author}\r\n  Version: {version}\r\n\r\n"
           "[Colours]\r\n" + "".join(f"  Combo{i + 1}: {r}, {g}, {b}\r\n" for i, (r, g, b) in enumerate(combo)))
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("skin.ini", ini.encode("utf-8-sig"))
        z.writestr("Assets/default/hitcircle.png", _png((200, 50, 120, 255)))
        z.writestr("Assets/default/hitcircleoverlay@2x.png", _png((255, 255, 255, 255)))
        z.writestr("Assets/default/hitcircleoverlay.png", _png((255, 255, 255, 255)))
        z.writestr("Assets/cursor.png", _png((0, 255, 0, 255)))
        z.writestr("Assets/menu-background.jpg", b"")
    return path


def test_skin_ini_parsing_strips_comments_and_reads_combo():
    meta = S.parse_skin_ini("\ufeff[General]\n Name: -  # WhiteCat #-\n Author: x\n Version: 2.5\n"
                            "[Colours]\n Combo1: 198, 173, 159 // #C6AD9F\n Combo2: 300, 1, 1\n")
    assert meta["name"] == "WhiteCat"
    assert meta["version"] == "2.5"
    assert meta["colours"] == {"Combo1": (198, 173, 159)}   # 300 — некорректно, отброшено


def test_not_a_skin_is_clear_error(tmp_path):
    bad = tmp_path / "bad.osk"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("readme.txt", "x")
    with pytest.raises(ValueError, match="skin.ini"):
        S.read_osk(bad)
    notzip = tmp_path / "n.osk"
    notzip.write_bytes(b"not a zip")
    with pytest.raises(ValueError, match="архив"):
        S.read_osk(notzip)


def test_add_then_same_then_newer_then_older(tmp_path):
    lib = S.SkinLibrary(tmp_path)
    v1 = make_osk(tmp_path / "v1.osk", version="1.0")
    assert lib.add(v1)[0] == "added"
    assert lib.add(v1)[0] == "same"
    v2 = make_osk(tmp_path / "v2.osk", version="2.5")
    status, rec = lib.add(v2)
    assert status == "updated" and rec["version"] == "2.5"
    assert len(lib.list()) == 1
    v0 = make_osk(tmp_path / "v0.osk", version="0.9")
    assert lib.add(v0)[0] == "older"
    assert lib.list()[0]["version"] == "2.5"


def test_inbox_updates_existing_skin(tmp_path):
    lib = S.SkinLibrary(tmp_path)
    lib.add(make_osk(tmp_path / "a.osk", version="1.0"))
    make_osk(lib.inbox / "a_update.osk", version="3.0")
    (lib.inbox / "broken.osk").write_bytes(b"junk")
    results = dict(lib.scan_inbox())
    assert results["a_update.osk"] == "updated"
    assert results["broken.osk"].startswith("ошибка")
    assert lib.list()[0]["version"] == "3.0"


def test_remove_deletes_file_and_entry(tmp_path):
    lib = S.SkinLibrary(tmp_path)
    lib.add(make_osk(tmp_path / "r.osk"))
    rec = lib.list()[0]
    path = lib.archive_path(rec["id"])
    assert path.exists()
    assert lib.remove(rec["id"]) is True
    assert not path.exists() and lib.list() == []


def test_preview_reads_images_without_extracting(tmp_path):
    osk = make_osk(tmp_path / "p.osk", combo=((198, 173, 159), (150, 139, 136)))
    parts = S.preview_parts(osk, "p")
    assert parts["hitcircle"] is not None and parts["cursor"] is not None
    assert parts["background"] == b""         # пустой файл фона: найден, но пустой
    assert parts["combo"] == [(198, 173, 159), (150, 139, 136)]
    assert not (tmp_path / "Assets").exists()  # ничего не распаковано на диск


def test_asset_prefers_non_2x_png():
    names = ["Assets/hitcircleoverlay@2x.png", "Assets/hitcircleoverlay.png", "Assets/hitcircleoverlay.jpg"]
    assert S.find_asset(names, "hitcircleoverlay") == "Assets/hitcircleoverlay.png"


def test_skin_preview_widget_draws(tmp_path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from studio_pro.ui.pages.skins import SkinPreview
    osk = make_osk(tmp_path / "w.osk")
    w = SkinPreview()
    w.resize(300, 260)
    w.set_parts(S.preview_parts(osk, "w"))
    assert "hitcircle" in w._img and "cursor" in w._img
    w.grab()   # отрисовка не падает
