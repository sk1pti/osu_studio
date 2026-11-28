# -*- coding: utf-8 -*-
from studio_pro.core.rules import RULES, check_rules, summary

HEAD = """osu file format v14

[General]
AudioFilename: audio.mp3
Mode: 0

[Metadata]
Title:T
Artist:A
Creator:C
Version:V
Tags:artist mapper jump pop english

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


def _map(lines, head=HEAD):
    return head + "\n".join(lines) + "\n"


def _long_map(n=200, step=180):
    # n объектов с шагом step мс: 200 * 180 = 36 с
    return [f"{100 + (i % 10) * 30},{100 + (i % 7) * 30},{1000 + i * step},1,0,0:0:0:0:" for i in range(n)]


def _by_id(results, rid):
    return next(r for r in results if r["id"] == rid)


def test_all_rules_reported():
    res = check_rules(_map(_long_map()))
    ids = {r["id"] for r in res}
    assert {rid for rid, _, _ in RULES} <= ids


def test_short_map_is_error():
    res = check_rules(_map(_long_map(20)))
    assert _by_id(res, "length")["status"] == "err"


def test_long_enough_map_passes_length():
    res = check_rules(_map(_long_map()))
    assert _by_id(res, "length")["status"] == "ok"


def test_same_tick_detected():
    lines = _long_map()
    lines.append("100,100,1000,1,0,0:0:0:0:")  # дубликат времени первого объекта
    res = check_rules(_map(sorted(lines, key=lambda l: int(l.split(",")[2]))))
    assert _by_id(res, "one_per_tick")["status"] == "err"


def test_offscreen_detected():
    lines = _long_map()
    lines.append("700,100,100000,1,0,0:0:0:0:")
    res = check_rules(_map(lines))
    assert _by_id(res, "offscreen")["status"] == "warn"


def test_empty_tags_warn():
    res = check_rules(_map(_long_map(), head=HEAD.replace("Tags:artist mapper jump pop english", "Tags:")))
    assert _by_id(res, "tags")["status"] == "warn"


def test_manual_items_are_marked_manual():
    res = check_rules(_map(_long_map()))
    assert _by_id(res, "hitsounds")["status"] == "manual"


def test_summary_levels():
    assert summary([{"status": "ok"}]) == "ok"
    assert summary([{"status": "ok"}, {"status": "warn"}]) == "warn"
    assert summary([{"status": "warn"}, {"status": "err"}]) == "err"
