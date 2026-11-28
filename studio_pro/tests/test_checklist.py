# -*- coding: utf-8 -*-
from studio_pro.core.checklist import ranking_checklist, summary

BASE = """osu file format v14

[General]
AudioFilename: audio.mp3

[Metadata]
Title:T
Artist:A
Creator:C
Version:V

[Difficulty]
CircleSize:4
ApproachRate:9
OverallDifficulty:8
HPDrainRate:5
SliderMultiplier:1.4

[TimingPoints]
0,500,4,2,1,60,1,0

[HitObjects]
"""


def _map(lines):
    return BASE + "\n".join(lines) + "\n"


def _many_ok(n=12):
    return [f"{100 + i * 20},{100},{1000 + i * 200},1,0,0:0:0:0:" for i in range(n)]


def test_clean_map_passes():
    res = ranking_checklist(_map(_many_ok()))
    assert summary(res) == "ok", res


def test_sudden_jump_detected():
    lines = _many_ok(12)
    lines.append("50,380,3300,1,0,0:0:0:0:")  # большой прыжок почти сразу после предыдущей
    res = ranking_checklist(_map(lines))
    assert any(i["code"] == "jump" for i in res)


def test_short_slider_detected():
    lines = _many_ok(12)
    lines.append("100,100,6000,2,0,L|104:100,1,5")
    res = ranking_checklist(_map(lines))
    assert any(i["code"] == "slider" for i in res)


def test_out_of_range_difficulty_is_error():
    text = _map(_many_ok()).replace("ApproachRate:9", "ApproachRate:12")
    res = ranking_checklist(text)
    assert summary(res) == "err"


def test_too_few_objects_warns():
    res = ranking_checklist(_map(_many_ok(3)))
    assert any(i["code"] == "size" for i in res)
