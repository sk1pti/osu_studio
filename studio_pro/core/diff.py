# -*- coding: utf-8 -*-
"""Сравнение двух карт по объектам (по порядку следования в [HitObjects])."""
from .parser import parse_osu

FIELDS = (("t", "время"), ("x", "x"), ("y", "y"), ("kind", "тип"))


def _val(o, field):
    if field == "x":
        return round(o["x"])
    if field == "y":
        return round(o["y"])
    return o.get(field)


def diff_osu(a_text, b_text):
    a = parse_osu(a_text)["objs"]
    b = parse_osu(b_text)["objs"]
    changes = []
    for i, (oa, ob) in enumerate(zip(a, b)):
        for field, label in FIELDS:
            va, vb = _val(oa, field), _val(ob, field)
            if va != vb:
                changes.append({"index": i + 1, "t": oa["t"], "field": label, "a": va, "b": vb})
    return {
        "a_count": len(a),
        "b_count": len(b),
        "added": max(0, len(b) - len(a)),
        "removed": max(0, len(a) - len(b)),
        "changes": changes,
    }
