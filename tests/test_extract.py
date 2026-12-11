import geopandas as gpd
import pytest
from shapely.geometry import LineString

from curvesafe.curves import extract_curves
from curvesafe.fetch_roads import density_report, road_edges
from tests.geom_helpers import arc
from tests.graph_helpers import CRS, tiny_graph

KEEP = ["tertiary", "unclassified", "track"]


def test_road_edges_dedupes_two_way():
    edges = road_edges(tiny_graph(), KEEP)
    assert (edges["osm_way_id"] == "111").sum() == 1


def test_road_edges_missing_geometry_ok():
    edges = road_edges(tiny_graph(), KEEP)
    row = edges[edges["osm_way_id"] == "222"].iloc[0]
    assert row["highway"] == "unclassified"
    assert isinstance(row.geometry, LineString) and len(row.geometry.coords) == 2


def test_road_edges_filters_classes():
    edges = road_edges(tiny_graph(), KEEP)
    assert "333" not in set(edges["osm_way_id"])
    assert edges.crs == CRS


def test_extract_curves_one_curve(cfg):
    curves = extract_curves(road_edges(tiny_graph(), KEEP), cfg)
    assert len(curves) == 1
    c = curves.iloc[0]
    assert c["radius_m"] == pytest.approx(150, rel=0.05)
    assert c["confidence"] == "high"
    assert c["direction"] in {"L", "R"}
    assert c["curve_id"] == "C0001"
    assert curves.crs == CRS


def _edges(xys):
    return gpd.GeoDataFrame({"osm_way_id": [str(i) for i in range(len(xys))],
                             "highway": ["tertiary"] * len(xys)},
                            geometry=[LineString(xy) for xy in xys], crs=CRS)


def test_density_report_pass_and_fail(cfg):
    dense = _edges([arc(150, 90, 12), arc(200, -60, 10)])
    rep = density_report(dense, extract_curves(dense, cfg))
    assert rep["passed"] is True
    assert rep["n_curves"] == 2

    sparse = _edges([arc(150, 90, 3), arc(200, -60, 3)])
    rep = density_report(sparse, extract_curves(sparse, cfg))
    assert rep["passed"] is False
    assert rep["share_curves_ge4_vertices"] < 0.6
