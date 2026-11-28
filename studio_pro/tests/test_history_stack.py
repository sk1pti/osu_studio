# -*- coding: utf-8 -*-
from studio_pro.core.history import History


def test_undo_then_redo_returns_states_in_order():
    h = History()
    h.record("A")                 # до изменения было A, стало B
    cur = "B"
    prev = h.undo(cur)
    assert prev == "A" and h.can_redo()
    assert h.redo(prev) == "B"


def test_new_change_drops_redo_branch():
    h = History()
    h.record("A")
    h.undo("B")
    h.record("A2")
    assert not h.can_redo()


def test_undo_on_empty_returns_none():
    h = History()
    assert h.undo("X") is None and h.redo("X") is None


def test_limit_drops_oldest():
    h = History(limit=3)
    for i in range(5):
        h.record(i)
    got = []
    cur = "now"
    while h.can_undo():
        cur2 = h.undo(cur)
        got.append(cur2)
        cur = cur2
    assert got == [4, 3, 2]


def test_clear_empties_both_stacks():
    h = History()
    h.record(1)
    h.undo(2)
    h.clear()
    assert not h.can_undo() and not h.can_redo()
