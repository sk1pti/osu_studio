# -*- coding: utf-8 -*-
import zipfile

import pytest

from studio_pro.core.builder import extract_reference


def test_extract_reference_pulls_osu_out_of_osz(tmp_path):
    src = tmp_path / "pack.osz"
    with zipfile.ZipFile(src, "w") as z:
        z.writestr("a [Insane].osu", "osu file format v14\n")
        z.writestr("audio.mp3", b"ID3")
    dest = tmp_path / "refs"
    out, names = extract_reference(str(src), str(dest))
    assert names == ["a [Insane].osu"]
    assert (dest).is_dir()


def test_extract_reference_rejects_non_zip(tmp_path):
    bad = tmp_path / "x.osz"
    bad.write_bytes(b"not a zip")
    with pytest.raises(zipfile.BadZipFile):
        extract_reference(str(bad), str(tmp_path / "refs"))
