"""Regression tests for the whole-branch review findings."""
import math

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
import pytest
import yaml
from shapely.geometry import LineString

from curvesafe import cli
from curvesafe.curves import extract_curves, fit_circle_kasa, segment_curves
from curvesafe.drive_speeds import TRAVERSAL_COLUMNS
from curvesafe.fetch_roads import road_edges
from curvesafe.validate import evaluate
from tests.conftest import ROOT
from tests.geom_helpers import build_path
from tests.graph_helpers import CRS

SEG = dict(turn_min_deg=1.25, gap_max_m=30.0, deflection_min_deg=15.0)


def _edges(xys):
    return gpd.GeoDataFrame({"osm_way_id": [str(i) for i in range(len(xys))], "highway": ["tertiary"] * len(xys)},
                            geometry=[LineString(xy) for xy in xys], crs=CRS)


# C1: same-sign curves joined by a long single-segment straight must not merge
def test_long_single_segment_straight_splits_same_sign_curves():
    xy = build_path([("straight", 100.0, 2), ("arc", 60.0, 45.0, 5), ("straight", 400.0, 1),
                     ("arc", 60.0, 45.0, 5), ("straight", 100.0, 2)])
    segs = segment_curves(xy, **SEG)
    assert len(segs) == 2
    assert all(abs(d) == pytest.approx(45, abs=3) for _, _, d in segs)


def test_long_straight_curves_keep_their_radius(cfg):
    xy = build_path([("straight", 100.0, 2), ("arc", 60.0, 45.0, 5), ("straight", 400.0, 1),
                     ("arc", 60.0, 45.0, 5), ("straight", 100.0, 2)])
    curves = extract_curves(_edges([xy]), cfg)
    assert len(curves) == 2
    assert all(abs(r - 60) / 60 < 0.1 for r in curves["radius_m"])


# C2: sparse curves (fewer than 3 turning vertices) are low confidence, count turning vertices only,
# and long tangents do not inflate the radius
def test_two_turning_vertex_curve_is_low_and_not_inflated(cfg):
    xy = build_path([("straight", 150.0, 1), ("arc", 30.0, 90.0, 1), ("straight", 150.0, 1)])
    c = extract_curves(_edges([xy]), cfg).iloc[0]
    assert c["confidence"] == "low"
    assert c["n_vertices"] == 2
    assert c["radius_m"] < 60.0


def test_one_turning_vertex_corner_is_low(cfg):
    xy = np.array([(-150.0, 0.0), (0.0, 0.0), (0.0, 150.0)])
    c = extract_curves(_edges([xy]), cfg).iloc[0]
    assert c["confidence"] == "low"
    assert c["n_vertices"] == 1


# I1: distinct parallel edges between the same two nodes are both kept
def test_parallel_edges_between_same_nodes_kept():
    a = build_path([("arc", 150.0, 60.0, 8)])
    G = nx.MultiDiGraph(crs=CRS)
    G.add_node(1, x=a[0][0], y=a[0][1])
    G.add_node(2, x=a[-1][0], y=a[-1][1])
    G.add_edge(1, 2, 0, osmid=10, highway="tertiary", geometry=LineString(a))
    G.add_edge(2, 1, 0, osmid=10, highway="tertiary", geometry=LineString(a[::-1]))
    b = np.array([a[0], (a[0] + a[-1]) / 2 + np.array([60.0, -60.0]), a[-1]])
    G.add_edge(1, 2, 1, osmid=11, highway="tertiary", geometry=LineString(b))
    assert len(road_edges(G, ["tertiary"])) == 2


# I3: near-collinear points are degenerate
def test_near_collinear_points_degenerate():
    rng = np.random.default_rng(0)
    xy = np.column_stack([np.linspace(0, 100, 8), rng.normal(0, 0.01, 8)])
    assert fit_circle_kasa(xy)[2] == math.inf


def _gt(rows):
    return gpd.GeoDataFrame([{"gt_id": g, "stretch_id": "S", "kind": "curve", "gt_radius_m": r,
                              "geometry": LineString(pts)} for g, r, pts in rows], geometry="geometry", crs=CRS)


def _det(rows):
    return gpd.GeoDataFrame([{"curve_id": c, "radius_m": r, "confidence": "high", "geometry": LineString(pts)}
                             for c, r, pts in rows], geometry="geometry", crs=CRS)


NO_TR = pd.DataFrame(columns=TRAVERSAL_COLUMNS)


# I4: a matched curve whose fit failed counts as a failure, not as excluded
def test_failed_fit_counts_against_radius_mape():
    det = _det([("C1", math.inf, [(0, 0), (10, 5), (20, 0)]), ("C2", 100.0, [(500, 0), (510, 5), (520, 0)])])
    gt = _gt([("G1", 50.0, [(0, 0), (10, 5), (20, 0)]), ("G2", 100.0, [(500, 0), (510, 5), (520, 0)])])
    m = evaluate(det, NO_TR, gt)
    assert m["radius_fit_failures"] == 1
    assert m["radius_mape"] == pytest.approx(0.5)


# I5: one detected curve cannot identify two ground-truth curves
def test_identification_is_one_to_one():
    det = _det([("C1", 100.0, [(0, 0), (10, 5), (20, 0)])])
    gt = _gt([("G1", 100.0, [(0, 0), (10, 5), (20, 0)]), ("G2", 100.0, [(2, 0), (12, 8), (22, 0)])])
    m = evaluate(det, NO_TR, gt)
    assert m["identification_rate"] == pytest.approx(0.5)


def _cfg_file(tmp_path, place="Nowhere, India"):
    data = yaml.safe_load((ROOT / "config.yaml").read_text())
    data["place"] = place
    p = tmp_path / "config.yaml"
    p.write_text(yaml.safe_dump(data))
    return p


# I2: osmnx geocode failures become an ERROR naming 'place', not a traceback
def test_osmnx_failure_reports_place(tmp_path, monkeypatch, capsys):
    import osmnx as ox

    def boom(*a, **k):
        raise TypeError("Nominatim geocoder returned a Point, not a Polygon")

    monkeypatch.setattr(ox, "graph_from_place", boom)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["run", "--config", str(_cfg_file(tmp_path)), "--out", str(tmp_path / "out")]) == 2
    err = capsys.readouterr().err
    assert "ERROR: config 'place'" in err and "Nowhere, India" in err


def _stub_graph(monkeypatch):
    from curvesafe import fetch_roads
    from tests.graph_helpers import tiny_graph
    G = tiny_graph()
    monkeypatch.setattr(fetch_roads, "load_graph", lambda cfg, cache_dir=None: G)


# missing --logs directory is an error, not a silent all-modelled run
def test_missing_logs_dir_is_error(tmp_path, monkeypatch, capsys):
    _stub_graph(monkeypatch)
    out = tmp_path / "out"
    code = cli.main(["run", "--config", str(_cfg_file(tmp_path)), "--out", str(out),
                     "--logs", str(tmp_path / "typo")])
    assert code == 2 and "ERROR:" in capsys.readouterr().err and not out.exists()


# loader errors (wrong CSV columns) are an ERROR, not a traceback
def test_bad_log_columns_is_error(tmp_path, monkeypatch, capsys):
    _stub_graph(monkeypatch)
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "d.csv").write_text("when,la,lo\n1,2,3\n")
    code = cli.main(["run", "--config", str(_cfg_file(tmp_path)), "--out", str(tmp_path / "out"),
                     "--logs", str(logs)])
    assert code == 2 and "csv_columns" in capsys.readouterr().err


def test_density_spacing_ignores_clipped_tangent_points(cfg):
    from curvesafe.fetch_roads import density_report
    # Sparse curve: 2 turning vertices ~51 m apart (50° on R=60) must report ~51 m spacing, not the 15 m clip.
    xy = build_path([("straight", 300.0, 1), ("arc", 60.0, 50.0, 1), ("straight", 300.0, 1)])
    edges = _edges([xy])
    rep = density_report(edges, extract_curves(edges, cfg))
    assert rep["median_vertex_spacing_curved_m"] == pytest.approx(2 * 60 * math.sin(math.radians(25)), rel=0.02)
