import math

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import LineString

from curvesafe.drive_speeds import TRAVERSAL_COLUMNS
from curvesafe.rank import TREATMENTS, assign_tier, rank_curves
from curvesafe.safe_speed import safe_band

TIERS = [8, 16, 24, 32]


def curves_gdf(specs):
    """specs: list of (curve_id, radius_m, confidence)."""
    rows = [{"curve_id": cid, "osm_way_id": "1", "highway": "tertiary", "radius_m": r,
             "radius_3pt_m": r, "deflection_deg": 45.0, "direction": "L", "length_m": 50.0,
             "n_vertices": 6, "fit_rms_m": 0.5, "confidence": conf,
             "geometry": LineString([(k * 1000, 0), (k * 1000 + 50, 10)])}
            for k, (cid, r, conf) in enumerate(specs)]
    return gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:32644")


def traversals(rows):
    """rows: list of (curve_id, v_approach, v_curve)."""
    t = pd.Timestamp("2026-12-15T06:30:00Z")
    return pd.DataFrame([{"curve_id": c, "drive_id": "d", "t_start": t, "t_end": t,
                          "v_curve_kmh": vc, "v_approach_kmh": va, "r_gps_m": math.nan,
                          "is_night": False} for c, va, vc in rows], columns=TRAVERSAL_COLUMNS)


def test_assign_tier_boundaries():
    assert assign_tier(7.9, TIERS) == 0
    assert assign_tier(8, TIERS) == 1
    assert assign_tier(16, TIERS) == 2
    assert assign_tier(24, TIERS) == 3
    assert assign_tier(32, TIERS) == 4
    assert assign_tier(math.nan, TIERS) == 0


def test_treatments_text():
    assert TREATMENTS == {0: "None", 1: "Warning sign", 2: "Warning sign + advisory speed plate",
                          3: "Add delineators", 4: "Chevrons"}


def test_rank_modelled_when_no_traversals(cfg):
    out = rank_curves(curves_gdf([("C0001", 100, "high")]), traversals([]), cfg)
    row = out.iloc[0]
    assert row["speed_source"] == "modelled"
    assert row["speed_in"] == 69.7
    assert math.isnan(row["overspeed_kmh"])
    assert row["rank"] == 1


def test_rank_measured_uses_median_approach(cfg):
    out = rank_curves(curves_gdf([("C0001", 100, "high")]),
                      traversals([("C0001", 60.0, 50.0), ("C0001", 80.0, 55.0)]), cfg)
    row = out.iloc[0]
    assert row["speed_source"] == "measured"
    assert row["speed_in"] == 70.0
    assert row["n_traversals"] == 2


def test_rank_gap_uses_approach_not_curve_speed(cfg):
    out = rank_curves(curves_gdf([("C0001", 100, "high")]), traversals([("C0001", 80.0, 40.0)]), cfg)
    _, high = safe_band(100, "plain", cfg)
    row = out.iloc[0]
    assert row["gap_kmh"] == pytest.approx(80.0 - high)
    assert row["overspeed_kmh"] == pytest.approx(40.0 - high)
    assert row["tier"] == assign_tier(80.0 - high, TIERS)
    assert row["treatment"] == TREATMENTS[row["tier"]]


def test_sort_tier_first(cfg):
    curves = curves_gdf([("A", 1000, "high"), ("B", 30, "low"), ("C", 60, "low"), ("D", 60, "high")])
    out = rank_curves(curves, traversals([("A", 100.0, 90.0)]), cfg)
    order = list(out["curve_id"])
    assert out.set_index("curve_id").loc["A", "tier"] == 0
    assert out.set_index("curve_id").loc["B", "tier"] == 4
    assert order.index("B") < order.index("A")
    assert order.index("D") < order.index("C")
    assert list(out["rank"]) == [1, 2, 3, 4]


def test_no_lamm_column(cfg):
    out = rank_curves(curves_gdf([("C0001", 100, "high")]), traversals([]), cfg)
    assert not [c for c in out.columns if "lamm" in c.lower()]
