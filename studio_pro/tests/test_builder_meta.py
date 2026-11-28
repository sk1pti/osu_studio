# -*- coding: utf-8 -*-
import os
import zipfile

import pytest

from studio_pro import config
from studio_pro.core.builder import apply_metadata, build_osz, clean_metadata
from studio_pro.core.io import get_val

OSU = ("osu file format v14\n\n[General]\nAudioFilename: old.mp3\n\n[Metadata]\nTitle:OldTitle\n"
       "Artist:OldArtist\nCreator:OldMapper\nVersion:Old\nTags:old tags\n\n[Difficulty]\nCircleSize:4\n\n"
       "[HitObjects]\n256,192,1000,1,0,0:0:0:0:\n")


@pytest.fixture
def maps(tmp_path):
    files = []
    for i in range(2):
        p = tmp_path / f"d{i}.osu"
        p.write_text(OSU, encoding="utf-8")
        files.append(str(p))
    audio = tmp_path / "a.mp3"
    audio.write_bytes(b"ID3")
    return files, str(audio), tmp_path


def _entries(path):
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n).decode("utf-8") for n in z.namelist() if n.endswith(".osu")}


def test_clean_metadata_drops_blanks_and_newlines():
    out = clean_metadata({"Title": "  Новое  \n имя ", "Artist": "   ", "Creator": None})
    assert out == {"Title": "Новое имя"}


def test_apply_metadata_rewrites_only_given_fields():
    text = apply_metadata(OSU, {"Title": "Мой тайтл", "Tags": "jump aim"})
    assert get_val(text, "Title") == "Мой тайтл"
    assert get_val(text, "Tags") == "jump aim"
    assert get_val(text, "Artist") == "OldArtist"        # не трогали — осталось
    assert get_val(text, "Creator") == "OldMapper"


def test_apply_metadata_adds_missing_field_to_section():
    bare = OSU.replace("Tags:old tags\n", "")
    text = apply_metadata(bare, {"Source": "мой источник"})
    assert get_val(text, "Source") == "мой источник"


def test_build_writes_metadata_into_every_diff(maps):
    files, audio, out = maps
    meta = {"Title": "Новый", "Artist": "Новый автор", "Creator": "Я", "Source": "src", "Tags": "a b"}
    path = build_osz(files, audio, "", "Set", False, config.DIFF_PARAMS, config.LADDERS, str(out), meta=meta)
    entries = _entries(path)
    assert len(entries) == 2
    for text in entries.values():
        text = text.replace("\r\n", "\n")
        assert get_val(text, "Title") == "Новый" and get_val(text, "Creator") == "Я"
        assert get_val(text, "Tags") == "a b"


def test_custom_diff_names_are_written_without_ladder_params(maps):
    files, audio, out = maps
    path = build_osz(files, audio, "", "Set", False, config.DIFF_PARAMS, config.LADDERS, str(out),
                     versions=["Мой лёгкий", "Мой сложный"])
    names = list(_entries(path))
    assert any("[Мой лёгкий]" in n for n in names) and any("[Мой сложный]" in n for n in names)
    texts = [t.replace("\r\n", "\n") for t in _entries(path).values()]
    assert {get_val(t, "Version") for t in texts} == {"Мой лёгкий", "Мой сложный"}
    assert all(get_val(t, "CircleSize") == "4" for t in texts)   # исходные параметры не тронуты


def test_custom_names_count_must_match(maps):
    files, audio, out = maps
    with pytest.raises(ValueError, match="должно совпадать"):
        build_osz(files, audio, "", "Set", False, config.DIFF_PARAMS, config.LADDERS, str(out),
                  versions=["только одно"])


def test_empty_metadata_keeps_original_maps(maps):
    files, audio, out = maps
    path = build_osz(files, audio, "", "Set", False, config.DIFF_PARAMS, config.LADDERS, str(out), meta={})
    texts = [t.replace("\r\n", "\n") for t in _entries(path).values()]
    assert all(get_val(t, "Title") == "OldTitle" for t in texts)


def test_build_creates_missing_output_folder(maps):
    files, audio, out = maps
    target = out / "not_yet_there" / "deeper"
    path = build_osz(files, audio, "", "Set", False, config.DIFF_PARAMS, config.LADDERS, str(target))
    assert os.path.isfile(path)
