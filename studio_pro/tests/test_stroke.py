# -*- coding: utf-8 -*-
import math

from studio_pro.core import stroke as S


def _arc(n=60, r=100.0):
    return [(i * 16.0, 256 + r * math.cos(i / n * math.pi), 192 + r * math.sin(i / n * math.pi)) for i in range(n + 1)]


def test_smooth_reduces_jitter():
    rough = [(i * 10.0, 100 + (5 if i % 2 else -5), 100) for i in range(40)]
    sm = S.smooth(rough, window=5)
    jit_before = max(abs(p[1] - 100) for p in rough)
    jit_after = max(abs(p[1] - 100) for p in sm[3:-3])
    assert jit_after < jit_before / 2
    assert [p[0] for p in sm] == [p[0] for p in rough]   # время не меняется


def test_simplify_keeps_shape_within_eps_and_endpoints():
    arc = _arc()
    simp = S.simplify(arc, eps=2.0)
    assert len(simp) < len(arc) and simp[0] == arc[0] and simp[-1] == arc[-1]
    for p in arc:
        d = min(S._seg_dist(p, a, b) for a, b in zip(simp, simp[1:]))
        assert d < 2.0 + 1e-6


def test_bezier_fit_follows_arc():
    arc = _arc()
    simp = S.simplify(arc, eps=2.0)
    dense = [(x, y) for _, x, y in arc]
    ctrl = S.fit_cubic([(x, y) for _, x, y in simp], dense=dense)
    assert S.max_deviation(dense, ctrl) < 12.0


def test_bezier_length_close_to_arc_length():
    arc = _arc()
    ctrl = S.fit_cubic([(x, y) for _, x, y in S.simplify(arc, 2.0)],
                       dense=[(x, y) for _, x, y in arc])
    true_len = S.polyline_length([(x, y) for _, x, y in arc])
    assert abs(S.bezier_length(ctrl) - true_len) / true_len < 0.05


def test_straight_fit_is_straight():
    ctrl = S.fit_cubic([(0, 0), (50, 0), (100, 0)])
    assert all(abs(y) < 1e-9 for _, y in ctrl)


def test_draft_roundtrip_and_corrupt_is_empty(tmp_path):
    p = tmp_path / "d.json"
    strokes = [[(0.0, 1.0, 2.0), (20.0, 3.0, 4.0)]]
    S.save_draft(p, strokes, {"bpm": 120})
    loaded, meta = S.load_draft(p)
    assert loaded == strokes and meta == {"bpm": 120}
    p.write_text("{broken", encoding="utf-8")
    assert S.load_draft(p) == ([], {})
    assert S.load_draft(tmp_path / "none.json") == ([], {})


def test_density_curve_sums_notes_in_windows():
    times = [0, 500, 1000, 1500, 4200, 9000]
    curve = S.density_curve(times, window_ms=2000, step_ms=1000)
    assert curve and curve[0][1] == 4   # первые 2 секунды: 0,500,1000,1500
    assert S.density_curve([]) == []


def test_density_curve_does_not_drop_at_stroke_end():
    """Ровный поток нот не должен выглядеть как спад плотности из-за обрезанных окон."""
    times = [i * 250 for i in range(40)]          # 4 ноты в секунду, 10 секунд
    counts = [c for _, c in S.density_curve(times, window_ms=4000, step_ms=1000)]
    assert counts and min(counts) == max(counts) == 16
