import math

import pytest

from curvesafe.safe_speed import expected_approach_speed, safe_band, v85_tottadi, v_safe


def test_v_safe_hand_computed():
    assert v_safe(100, 0.07) == pytest.approx(math.sqrt(127 * 100 * 0.22), abs=0.01)
    assert v_safe(100, 0.07) == pytest.approx(52.86, abs=0.01)


def test_v_safe_infinite_radius():
    assert v_safe(math.inf, 0.07) == math.inf


def test_safe_band_plain_and_hilly(cfg):
    low, high = safe_band(100, "plain", cfg)
    assert low == pytest.approx(43.65, abs=0.01)
    assert high == pytest.approx(52.86, abs=0.01)
    _, hilly_high = safe_band(100, "hilly", cfg)
    assert hilly_high == pytest.approx(math.sqrt(127 * 100 * 0.25), abs=0.01)
    assert hilly_high == pytest.approx(56.35, abs=0.01)


def test_v85_tottadi():
    assert v85_tottadi(600) == pytest.approx(69.71, abs=0.01)


def test_expected_approach_uses_tottadi_when_limits_null(cfg):
    kmh, label = expected_approach_speed("tertiary", cfg)
    assert kmh == 69.7
    assert "Tottadi" in label


def test_expected_approach_takes_min_with_verified_limit(cfg):
    cfg["approach_speed"]["legal_limits_kmh"]["car"]["other"] = 50
    kmh, label = expected_approach_speed("tertiary", cfg)
    assert kmh == 50
    assert "MoRTH" in label
