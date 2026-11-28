# -*- coding: utf-8 -*-
import random

from studio_pro.core.playlist import Playlist
from studio_pro.core.tracks import label, read_track, scan_tracks

OSU = "osu file format v14\n\n[General]\nAudioFilename: {audio}\n\n[Metadata]\nTitle:{title}\nArtist:{artist}\nCreator:{creator}\n"


def _set(root, name, audio, title, artist="A", creator="M", with_audio=True):
    d = root / name
    d.mkdir(parents=True)
    (d / "diff.osu").write_text(OSU.format(audio=audio, title=title, artist=artist, creator=creator), encoding="utf-8")
    if with_audio:
        (d / audio).write_bytes(b"ID3")


def test_read_track_needs_existing_audio(tmp_path):
    _set(tmp_path, "1 a", "song.mp3", "Song")
    _set(tmp_path, "2 b", "missing.mp3", "Lost", with_audio=False)
    t = read_track(tmp_path / "1 a" / "diff.osu")
    assert t and t["title"] == "Song" and t["audio"].endswith("song.mp3")
    assert read_track(tmp_path / "2 b" / "diff.osu") is None


def test_scan_dedupes_diffs_sharing_audio(tmp_path):
    _set(tmp_path, "1 a", "song.mp3", "Song")
    d = tmp_path / "1 a"
    (d / "second.osu").write_text(OSU.format(audio="song.mp3", title="Song", artist="A", creator="M2"), encoding="utf-8")
    tracks = scan_tracks(str(tmp_path))
    assert len(tracks) == 1


def test_scan_sorted_and_labelled(tmp_path):
    _set(tmp_path, "1", "b.mp3", "Zeta", artist="Abc")
    _set(tmp_path, "2", "a.mp3", "Alpha", artist="Zzz")
    tracks = scan_tracks(str(tmp_path))
    assert [t["title"] for t in tracks] == ["Zeta", "Alpha"]
    assert "Abc — Zeta" in label(tracks[0])


def test_scan_missing_root_is_empty(tmp_path):
    assert scan_tracks(str(tmp_path / "nope")) == []


def test_playlist_wraps_forward_and_back():
    pl = Playlist([1, 2, 3])
    assert pl.next() == 1 and pl.next() == 2 and pl.next() == 3 and pl.next() == 1
    assert pl.prev() == 3


def test_playlist_shuffle_never_repeats_immediately():
    pl = Playlist(list(range(5)), shuffle=True, rng=random.Random(1))
    pl.random_start()
    for _ in range(50):
        before = pl.index
        pl.next()
        assert pl.index != before


def test_playlist_empty_is_safe():
    pl = Playlist([])
    assert pl.next() is None and pl.prev() is None and pl.random_start() is None
    assert pl.select(0) is None


def test_music_player_without_audio_is_safe(monkeypatch):
    monkeypatch.setenv("OSU_STUDIO_NO_AUDIO", "1")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from studio_pro.ui.player import MusicPlayer
    m = MusicPlayer()
    assert m.available is False
    m.load([{"title": "t", "artist": "", "creator": "", "audio": "/x.mp3", "osu": "/x.osu"}])
    m.toggle()
    m.next()
    m.prev()
    m.set_volume(50)
    m.autostart(30)
    assert m.volume() == 0.0


def test_one_mapset_gives_one_track(tmp_path):
    d = tmp_path / "123 Artist - Song"
    d.mkdir()
    (d / "a.mp3").write_bytes(b"ID3")
    for diff in ("Easy", "Hard", "Insane"):
        (d / f"x [{diff}].osu").write_text(OSU.format(audio="a.mp3", title="Song", artist="A", creator="M"), encoding="utf-8")
    tracks = scan_tracks(str(tmp_path))
    assert len(tracks) == 1


def test_two_mapsets_with_same_filename_are_two_tracks(tmp_path):
    for name in ("1 a", "2 b"):
        d = tmp_path / name
        d.mkdir()
        (d / "shared.mp3").write_bytes(b"ID3")
        (d / "x.osu").write_text(OSU.format(audio="shared.mp3", title="S", artist="A", creator="M"), encoding="utf-8")
    assert len(scan_tracks(str(tmp_path))) == 2


def test_seek_is_safe_without_audio(monkeypatch):
    monkeypatch.setenv("OSU_STUDIO_NO_AUDIO", "1")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from studio_pro.ui.player import MusicPlayer, PlayerBar, _mmss
    m = MusicPlayer()
    m.seek(12345)
    bar = PlayerBar(m)
    m.duration.emit(200000)
    m.position.emit(65000)
    assert bar.time.text() == "1:05 / 3:20"
    assert _mmss(0) == "0:00"
