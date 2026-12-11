"""Modelled approach speed limited by the straight before a curve; tight corners kept out of the ranking."""
import math

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import LineString

from curvesafe.curves import extract_curves
from curvesafe.drive_speeds import TRAVERSAL_COLUMNS
from curvesafe.rank import rank_curves
from curvesafe.safe_speed import reachable_speed, safe_band
from tests.geom_helpers import build_path
from tests.graph_helpers import CRS

NO_TR = pd.DataFrame(columns=TRAVERSAL_COLUMNS)


def edge(xy):
    return gpd.GeoDataFrame({"osm_way_id": ["1"], "highway": ["tertiary"]}, geometry=[LineString(xy)], crs=CRS)


def test_reachable_speed():
    assert reachable_speed(0.0, 20.0, 1.0) == pytest.approx(20.0)
    assert reachable_speed(100.0, 20.0, 1.0) == pytest.approx(math.sqrt((20 / 3.6) ** 2 + 200) * 3.6)
    assert reachable_speed(math.inf, 20.0, 1.0) == math.inf


def test_extract_records_straights_and_neighbours(cfg):
    xy = build_path([("straight", 40.0, 2), ("arc", 100.0, 60.0, 8), ("straight", 300.0, 1),
                     ("arc", 100.0, -60.0, 8), ("straight", 50.0, 2)])
    c = extract_curves(edge(xy), cfg)
    assert len(c) == 2
    a, b = c.iloc[0], c.iloc[1]
    assert a["tangent_before_m"] == pytest.approx(40.0, abs=1)
    assert pd.isna(a["prev_curve_id"])
    assert a["tangent_after_m"] == pytest.approx(300.0, abs=1)
    assert a["next_curve_id"] == b["curve_id"]
    assert b["tangent_before_m"] == pytest.approx(300.0, abs=1)
    assert b["prev_curve_id"] == a["curve_id"]
    assert b["tangent_after_m"] == pytest.approx(50.0, abs=1)
    assert pd.isna(b["next_curve_id"])


def _curves(rows):
    """rows: (curve_id, radius, before_m, prev, after_m, next)."""
    return gpd.GeoDataFrame([{"curve_id": cid, "osm_way_id": "1", "highway": "tertiary", "radius_m": r,
                              "radius_3pt_m": r, "deflection_deg": 60.0, "direction": "L", "length_m": 50.0,
                              "n_vertices": 6, "fit_rms_m": 0.5, "confidence": "high",
                              "tangent_before_m": tb, "prev_curve_id": pv, "tangent_after_m": ta,
                              "next_curve_id": nx, "geometry": LineString([(k * 1000, 0), (k * 1000 + 50, 10)])}
                             for k, (cid, r, tb, pv, ta, nx) in enumerate(rows)], geometry="geometry", crs=CRS)


def test_short_straights_cap_modelled_speed(cfg):
    out = rank_curves(_curves([("C1", 60.0, 40.0, None, 30.0, None)]), NO_TR, cfg)
    row = out.iloc[0]
    expected = reachable_speed(40.0, 20.0, 1.0)          # the longer of the two straights, from a junction
    assert row["speed_in"] == pytest.approx(expected)
    assert row["speed_in"] < 69.7
    assert "straight" in row["speed_provenance"]


def test_long_straights_keep_tottadi(cfg):
    out = rank_curves(_curves([("C1", 60.0, 2000.0, None, 2000.0, None)]), NO_TR, cfg)
    assert out.iloc[0]["speed_in"] == 69.7


def test_previous_curve_exit_speed_is_start_speed(cfg):
    out = rank_curves(_curves([("C1", 30.0, 2000.0, None, 100.0, "C2"),
                               ("C2", 60.0, 100.0, "C1", 20.0, None)]), NO_TR, cfg).set_index("curve_id")
    v0 = safe_band(30.0, "plain", cfg)[1]
    assert out.loc["C2", "speed_in"] == pytest.approx(reachable_speed(100.0, v0, 1.0))


def test_tight_corner_flagged_and_ranked_after_curves(cfg):
    out = rank_curves(_curves([("CORNER", 6.0, 2000.0, None, 2000.0, None),
                               ("CURVE", 150.0, 2000.0, None, 2000.0, None)]), NO_TR, cfg)
    by = out.set_index("curve_id")
    assert bool(by.loc["CORNER", "tight_corner"]) is True
    assert by.loc["CORNER", "tier"] == 0
    assert "Tight corner" in by.loc["CORNER", "treatment"]
    assert bool(by.loc["CURVE", "tight_corner"]) is False
    assert list(out["curve_id"]) == ["CURVE", "CORNER"]
    assert by.loc["CORNER", "gap_kmh"] > 0                  # gap still reported, just not tiered


def test_gentle_neighbour_does_not_reset_start_speed(cfg):
    # C1 is a gentle bend reached after only 30 m from a junction; C2 follows 20 m later.
    # A vehicle cannot leave C1 faster than it arrived, so C2's start speed is C1's arrival, not C1's safe speed.
    out = rank_curves(_curves([("C1", 1000.0, 30.0, None, 20.0, "C2"),
                               ("C2", 30.0, 20.0, "C1", 20.0, None)]), NO_TR, cfg).set_index("curve_id")
    # Each travel direction is traced on its own.
    # Forward (C1→C2): enter C1 from the junction; leave C1 at that arrival speed (C1's safe speed is far higher).
    # Backward (C2→C1): enter C2 from the junction; leave C2 at most at C2's safe speed.
    v_safe_c2 = safe_band(30.0, "plain", cfg)[1]
    c1_fwd = reachable_speed(30.0, 20.0, 1.0)
    c1_bwd = reachable_speed(20.0, min(v_safe_c2, reachable_speed(20.0, 20.0, 1.0)), 1.0)
    c2_fwd = reachable_speed(20.0, c1_fwd, 1.0)
    c2_bwd = reachable_speed(20.0, 20.0, 1.0)
    assert out.loc["C1", "speed_in"] == pytest.approx(max(c1_fwd, c1_bwd), rel=0.01)
    assert out.loc["C2", "speed_in"] == pytest.approx(max(c2_fwd, c2_bwd), rel=0.01)
    assert out.loc["C2", "speed_in"] < 45.0          # previously 69.7: the gentle C1 no longer resets the speed
