import geopandas as gpd
import pytest
from shapely.geometry import LineString

from curvesafe.blackspots import control_rate, flagged_within

CRS = "EPSG:32644"


def curves():
    return gpd.GeoDataFrame({"curve_id": ["A", "B", "C"], "tier": [4, 1, 3], "tight_corner": [False, False, True]},
                            geometry=[LineString([(500, 0), (520, 10)]), LineString([(100, 0), (110, 5)]),
                                      LineString([(50, 0), (60, 5)])], crs=CRS)


def test_flagged_within_counts_high_tier_non_corner_only():
    n, nearest = flagged_within(curves(), 0.0, 0.0, radius_m=1000, min_tier=3)
    assert n == 1                      # B is tier 1, C is a tight corner
    assert nearest == pytest.approx(500.0, abs=1)


def test_flagged_within_none_in_range():
    n, nearest = flagged_within(curves(), 0.0, 0.0, radius_m=300, min_tier=3)
    assert n == 0 and nearest is None


def test_control_rate_reproducible_and_excludes_site():
    edges = gpd.GeoDataFrame(geometry=[LineString([(-3000, 0), (3000, 0)])], crs=CRS)
    r1 = control_rate(curves(), edges, 0.0, 0.0, radius_m=1000, min_tier=3, n=200, seed=1, exclude_m=1000)
    r2 = control_rate(curves(), edges, 0.0, 0.0, radius_m=1000, min_tier=3, n=200, seed=1, exclude_m=1000)
    assert r1 == r2
    # points must be >= 1000 m from the site; curve A at x=500..520 is within 1000 m of x in [1000, 1520]
    assert 0.0 < r1 < 0.5


def test_blackspot_check_cli_writes_report(tmp_path, monkeypatch):
    import pandas as pd

    from curvesafe import cli
    from tests.graph_helpers import tiny_graph

    G = tiny_graph()
    monkeypatch.setattr(cli, "_geocode", lambda q: (0.0, 0.0) if "Nowhere" not in q else None)
    monkeypatch.setattr(cli, "_site_graph", lambda lat, lon, dist: (G, 0.0, 0.0))
    csv = tmp_path / "bs.csv"
    pd.DataFrame({"sl_no": [1, 2], "location": ["A", "B"], "reason": ["Acute curve", "Sharp curve"],
                  "fatalities_2013_15": [5, 6], "geocode_query": ["Somewhere, India", "Nowhere, India"],
                  "geocode_note": ["", ""]}).to_csv(csv, index=False)
    out = tmp_path / "out"
    code = cli.main(["blackspot-check", "--config", "config.yaml", "--blackspots", str(csv), "--out", str(out)])
    assert code == 0
    res = pd.read_csv(out / "blackspot_check.csv")
    assert list(res["sl_no"]) == [1, 2]
    assert res.loc[1, "status"] == "not geocoded"
    assert res.loc[0, "status"] == "checked"
    text = (out / "blackspot_check.md").read_text()
    assert "sanity check" in text.lower() and "chance" in text.lower()


def test_flagged_within_confidence_filter():
    c = curves()
    c["confidence"] = ["low", "high", "high"]
    assert flagged_within(c, 0.0, 0.0, radius_m=1000, min_tier=3, confidences=("high", "medium"))[0] == 0
    assert flagged_within(c, 0.0, 0.0, radius_m=1000, min_tier=3)[0] == 1
