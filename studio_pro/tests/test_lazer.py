# -*- coding: utf-8 -*-
import os

from studio_pro.core import lazer as L


def _blob(path, head, size=20000):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(head + b"\x00" * (size - len(head)))


def test_sniff_recognises_audio_and_maps():
    import tempfile
    d = tempfile.mkdtemp()
    cases = {
        "a": (b"ID3\x03", "mp3"),
        "b": (b"\xff\xfb\x90\x64", "mp3"),
        "c": (b"OggS\x00", "ogg"),
        "d": (b"RIFF\x00\x00\x00\x00WAVEfmt", "wav"),
        "e": (b"osu file format v14\n", "osu"),
        "f": (b"PK\x03\x04", None),
    }
    for name, (head, want) in cases.items():
        p = os.path.join(d, name)
        open(p, "wb").write(head)
        assert L.sniff(p) == want, name


def test_scan_finds_audio_blobs_in_hashed_folders(tmp_path):
    files = tmp_path / "files"
    _blob(files / "ab" / "abcdef0123456789", b"ID3\x04")
    _blob(files / "cd" / "cdef0123456789ab", b"OggS")
    _blob(files / "ef" / "ef00", b"ID3", size=100)          # слишком маленький — пропуск
    _blob(files / "12" / "1234beatmap", b"osu file format v14")  # карта, не аудио
    tracks = L.scan_lazer_audio(tmp_path)
    assert len(tracks) == 2
    assert all(t["source"] == "lazer" and t["osu"] is None for t in tracks)
    assert {t["title"] for t in tracks} == {"lazer abcdef01", "lazer cdef0123"}


def test_scan_without_lazer_is_empty(tmp_path):
    assert L.scan_lazer_audio(tmp_path / "nothing") == []
    assert L.scan_lazer_audio(tmp_path) == []   # есть папка, но нет files/


def test_env_overrides_default_dir(monkeypatch, tmp_path):
    monkeypatch.setenv("OSU_LAZER_DIR", str(tmp_path))
    assert L.default_lazer_dir() == tmp_path
