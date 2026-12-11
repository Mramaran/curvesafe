import math

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import LineString

from curvesafe.drive_speeds import TRAVERSAL_COLUMNS
from curvesafe.validate import evaluate, load_ground_truth, write_metrics_md
from tests.geom_helpers import build_path

CRS = "EPSG:32644"
O = (420000.0, 1446000.0)


def arc_pts(R, origin, n=9):
    return build_path([("arc", R, 90.0, n - 1)], start=origin)


def to_ll(xy):
    g = gpd.GeoSeries(gpd.points_from_xy(*np.asarray(xy).T), crs=CRS).to_crs("EPSG:4326")
    return list(zip(g.y, g.x))


def gt_csv(tmp_path):
    rows = []
    for gid, origin in [("G1", O), ("G2", (O[0] + 2000, O[1])), ("G3", (O[0] + 9000, O[1]))]:
        xy = arc_pts(150, origin)
        (a, b), (c, d), (e, f) = to_ll([xy[0], xy[4], xy[-1]])
        rows.append(dict(gt_id=gid, stretch_id="S1", kind="curve", lat1=a, lon1=b, lat2=c, lon2=d, lat3=e, lon3=f))
    # S1 crosses the detected curve at O; S2 is far away
    for gid, (p, q) in [("S1", ((O[0] + 50, O[1] - 50), (O[0] + 50, O[1] + 200))),
                        ("S2", ((O[0] + 5000, O[1]), (O[0] + 5300, O[1])))]:
        (a, b), (e, f) = to_ll([p, q])
        rows.append(dict(gt_id=gid, stretch_id="S2", kind="straight", lat1=a, lon1=b, lat2=None, lon2=None, lat3=e, lon3=f))
    path = tmp_path / "gt.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def detected():
    rows = []
    for k, (origin, r) in enumerate([(O, 160.0), ((O[0] + 2000, O[1]), 150.0)]):
        rows.append({"curve_id": f"C{k + 1:04d}", "radius_m": r, "confidence": "high",
                     "geometry": LineString(arc_pts(150, origin))})
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=CRS)


NO_TR = pd.DataFrame(columns=TRAVERSAL_COLUMNS)


def test_load_ground_truth_radius(tmp_path):
    gt = load_ground_truth(gt_csv(tmp_path), CRS)
    curves = gt[gt["kind"] == "curve"]
    assert curves["gt_radius_m"].iloc[0] == pytest.approx(150, rel=0.01)
    assert gt.crs == CRS


def test_identification_rate(tmp_path):
    m = evaluate(detected(), NO_TR, load_ground_truth(gt_csv(tmp_path), CRS))
    assert m["n_gt_curves"] == 3
    assert m["identification_rate"] == pytest.approx(0.667, abs=0.01)


def test_false_curve_rate(tmp_path):
    m = evaluate(detected(), NO_TR, load_ground_truth(gt_csv(tmp_path), CRS))
    assert m["n_gt_straights"] == 2
    assert m["false_curve_rate_straights"] == pytest.approx(0.5)


def test_radius_mape_known(tmp_path):
    m = evaluate(detected(), NO_TR, load_ground_truth(gt_csv(tmp_path), CRS))
    # matched: G1 (160 vs 150 → 6.67%) and G2 (150 vs 150 → 0%)
    assert m["radius_mape"] == pytest.approx((10 / 150) / 2, rel=0.02)
    assert m["worst_radius_cases"][0]["gt_id"] == "G1"
    assert m["worst_radius_cases"][0]["err_pct"] == pytest.approx(6.67, abs=0.15)


def test_driven_metrics_none_when_no_traversals(tmp_path):
    m = evaluate(detected(), NO_TR, load_ground_truth(gt_csv(tmp_path), CRS))
    assert m["gps_vs_map_radius_mape"] is None
    assert m["v_curve_vs_tottadi_mae_kmh"] is None
    assert m["day_night_counts"] == {"day": 0, "night": 0}


def test_metrics_md_has_required_sections(tmp_path):
    m = evaluate(detected(), NO_TR, load_ground_truth(gt_csv(tmp_path), CRS))
    out = tmp_path / "metrics.md"
    write_metrics_md(m, out, {"place": "Test", "osm_fetched_utc": "x", "config_sha256": "y", "git_commit": "z"})
    text = out.read_text()
    for needle in ("Known failure cases", "Limitations", "IRC design-equation advisory speed", "V85"):
        assert needle in text
