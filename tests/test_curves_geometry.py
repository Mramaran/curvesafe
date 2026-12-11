import math

import numpy as np
import pytest

from curvesafe.curves import (confidence, fit_circle_kasa, min_three_point_radius,
                              segment_curves, turn_angles)
from tests.geom_helpers import arc, arc_only, build_path

SEG = dict(turn_min_deg=1.25, gap_max_m=30.0, deflection_min_deg=15.0)


def test_turn_angles_straight_is_zero():
    xy = build_path([("straight", 300.0, 6)])
    t = turn_angles(xy)
    assert len(t) == len(xy) - 2
    assert np.all(np.abs(t) < 1e-9)


def test_turn_angles_sign():
    assert np.all(turn_angles(arc_only(150, 60, 8)) > 0)
    assert np.all(turn_angles(arc_only(150, -60, 8)) < 0)


@pytest.mark.parametrize("R", [50, 150, 400])
@pytest.mark.parametrize("noise", [0.5, 2.0])
def test_kasa_recovers_radius(R, noise):
    # Over 300 seeds, R=50 with 2 m noise has -7% mean bias and 9.6% median error (Kasa's
    # known short-arc bias); that case gets a 15% bound and is reported as a limitation.
    tol = 0.15 if (R, noise) == (50, 2.0) else 0.05
    cx, cy, r, rms = fit_circle_kasa(arc_only(R, 90, 12, noise_m=noise, seed=1))
    assert abs(r - R) / R < tol


def test_kasa_collinear_returns_inf():
    xy = build_path([("straight", 200.0, 5)])
    assert fit_circle_kasa(xy)[2] == math.inf


def test_segment_single_arc():
    segs = segment_curves(arc(150, 90, 12), **SEG)
    assert len(segs) == 1
    assert abs(segs[0][2]) == pytest.approx(90, abs=3)


def test_segment_s_bend():
    xy = build_path([("straight", 100.0, 2), ("arc", 150.0, 60.0, 7), ("straight", 50.0, 2),
                     ("arc", 150.0, -60.0, 7), ("straight", 100.0, 2)])
    segs = segment_curves(xy, **SEG)
    assert len(segs) == 2
    assert segs[0][2] > 0 and segs[1][2] < 0


def test_segment_straight_none():
    assert segment_curves(build_path([("straight", 500.0, 10)]), **SEG) == []


def test_segment_below_deflection_min():
    assert segment_curves(arc(150, 10, 4), **SEG) == []


def test_segment_bridges_short_gap():
    xy = build_path([("straight", 100.0, 2), ("arc", 150.0, 45.0, 5), ("straight", 20.0, 2),
                     ("arc", 150.0, 45.0, 5), ("straight", 100.0, 2)])
    segs = segment_curves(xy, **SEG)
    assert len(segs) == 1
    assert abs(segs[0][2]) == pytest.approx(90, abs=3)


def test_confidence_rules():
    assert confidence(5, 1.0) == "high"
    assert confidence(4, 1.0) == "medium"
    assert confidence(3, 0.0) == "low"
    assert confidence(6, 4.0) == "medium"
    assert confidence(6, 9.0) == "low"


def test_min_three_point_radius_collinear_inf():
    assert min_three_point_radius(build_path([("straight", 200.0, 5)])) == math.inf
