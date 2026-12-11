import geopandas as gpd
import pytest
from shapely.geometry import LineString

from curvesafe.replay import upcoming_warning


def curves(tier=3, x0=200.0):
    return gpd.GeoDataFrame({"curve_id": ["C0007"], "tier": [tier], "v_safe_high": [43.7]},
                            geometry=[LineString([(x0, -10.0), (x0 + 50.0, 10.0)])], crs="EPSG:32644")


def test_warning_ahead_within_range():
    w = upcoming_warning(0.0, 0.0, 0.0, curves())
    assert w["curve_id"] == "C0007"
    assert w["distance_m"] == pytest.approx(200.0, abs=1.0)
    assert w["advisory_kmh"] == 40 and w["advisory_kmh"] % 5 == 0


def test_no_warning_behind():
    assert upcoming_warning(0.0, 0.0, 180.0, curves()) is None


def test_no_warning_low_tier():
    assert upcoming_warning(0.0, 0.0, 0.0, curves(tier=1)) is None


def test_no_warning_out_of_range():
    assert upcoming_warning(0.0, 0.0, 0.0, curves(x0=400.0)) is None
