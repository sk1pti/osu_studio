# -*- coding: utf-8 -*-
from studio_pro.core.lint import lint_osu

HEAD = ("osu file format v14\n\n[General]\nAudioFilename: a.mp3\nMode: 0\n\n[Metadata]\nTitle:T\nArtist:A\n"
        "Creator:C\nVersion:V\nTags:a b\n\n[Difficulty]\nSliderMultiplier:1.4\nCircleSize:4\n\n"
        "[TimingPoints]\n0,500,4,2,1,60,1,0\n\n[HitObjects]\n")


def _map(objs, head=HEAD):
    return head + "\n".join(objs) + "\n"


GOOD = [f"{100 + i * 20},100,{1000 + i * 250},5,0,0:0:0:0:" for i in range(12)]


def _has(lines, level, needle):
    return any(l.startswith(f"[{level}]") and needle in l for l in lines)


def test_clean_map_has_no_errors():
    lines = lint_osu(_map(GOOD))
    assert not any(l.startswith("[ОШИБКА]") for l in lines), lines


def test_no_objects_is_error():
    assert _has(lint_osu(_map([])), "ОШИБКА", "Нет хит-объектов")


def test_negative_time_is_error():
    lines = lint_osu(_map(["100,100,-5,1,0,0:0:0:0:"] + GOOD))
    assert _has(lines, "ОШИБКА", "отрицательным временем")


def test_unsorted_objects_is_error():
    lines = lint_osu(_map(["100,100,2000,1,0,0:0:0:0:", "120,100,1000,1,0,0:0:0:0:"]))
    assert _has(lines, "ОШИБКА", "не отсортированы")


def test_duplicate_object_is_error():
    lines = lint_osu(_map(["100,100,1000,5,0,0:0:0:0:", "100,100,1000,5,0,0:0:0:0:"]))
    assert _has(lines, "ОШИБКА", "Дубликат")


def test_zero_length_slider_is_error():
    lines = lint_osu(_map(["100,100,1000,6,0,L|100:100,1,0"]))
    assert _has(lines, "ОШИБКА", "нулевой длины")


def test_zero_beat_length_is_error():
    head = HEAD.replace("0,500,4,2,1,60,1,0", "0,0,4,2,1,60,1,0")
    assert _has(lint_osu(_map(GOOD, head)), "ОШИБКА", "beatLength")


def test_absurd_bpm_is_warning():
    head = HEAD.replace("0,500,4,2,1,60,1,0", "0,2000,4,2,1,60,1,0")   # 30 BPM — граница, 1500 мс = 40 BPM
    head = HEAD.replace("0,500,4,2,1,60,1,0", "0,100,4,2,1,60,1,0")    # 600 BPM
    assert _has(lint_osu(_map(GOOD, head)), "ВНИМАНИЕ", "BPM 600")


def test_slider_multiplier_range_checked():
    head = HEAD.replace("SliderMultiplier:1.4", "SliderMultiplier:9")
    assert _has(lint_osu(_map(GOOD, head)), "ВНИМАНИЕ", "SliderMultiplier 9")


def test_whitespace_in_metadata_flagged():
    head = HEAD.replace("Title:T", "Title:T ")
    assert _has(lint_osu(_map(GOOD, head)), "ВНИМАНИЕ", "Лишние пробелы")


def test_empty_tags_flagged():
    head = HEAD.replace("Tags:a b", "Tags:")
    assert _has(lint_osu(_map(GOOD, head)), "ВНИМАНИЕ", "Tags")


def test_non_standard_mode_is_info():
    head = HEAD.replace("Mode: 0", "Mode: 3")
    assert _has(lint_osu(_map(GOOD, head)), "ИНФО", "Mode=3")


def test_gameplay_issues_not_duplicated_here():
    """Наложения и выход за поле — в проверке играбельности, линтер их не повторяет."""
    lines = lint_osu(_map(["50,50,1000,1,0,0:0:0:0:", "60,50,1020,1,0,0:0:0:0:", "700,100,2000,1,0,0:0:0:0:"]))
    assert not any("выходят за пределы" in l or "близко" in l for l in lines)


def test_half_beat_notes_are_on_grid_not_flagged():
    """Ноты на половинах бита — норма, а не «вне сетки»."""
    objs = [f"{100 + i * 20},100,{1000 + i * 250},5,0,0:0:0:0:" for i in range(12)]   # 1/2 бита при 120 BPM
    assert not any("вне основной сетки" in l for l in lint_osu(_map(objs)))


def test_really_off_grid_notes_are_flagged():
    objs = [f"{100 + i * 20},100,{1000 + i * 250 + (i % 2) * 90},5,0,0:0:0:0:" for i in range(12)]
    assert any("вне основной сетки" in l for l in lint_osu(_map(objs)))
