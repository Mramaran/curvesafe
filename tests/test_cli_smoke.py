import json

import geopandas as gpd
import networkx as nx
import pandas as pd
import pytest
import yaml

from curvesafe import cli, fetch_roads
from tests.conftest import ROOT
from tests.graph_helpers import CRS, tiny_graph

FILES = ["curves.geojson", "ranking.csv", "traversals.csv", "drive_tracks.geojson", "metrics.md",
         "run_meta.json"]


def write_cfg(tmp_path, place="Test district, India"):
    data = yaml.safe_load((ROOT / "config.yaml").read_text())
    data["place"] = place
    p = tmp_path / "config.yaml"
    p.write_text(yaml.safe_dump(data))
    return p


@pytest.fixture
def graph(monkeypatch):
    G = tiny_graph()
    monkeypatch.setattr(fetch_roads, "load_graph", lambda cfg, cache_dir=None: G)
    return G


def test_run_writes_outputs(tmp_path, graph):
    out = tmp_path / "out"
    assert cli.main(["run", "--config", str(write_cfg(tmp_path)), "--out", str(out)]) == 0
    for name in FILES:
        assert (out / name).exists(), name
    ranking = pd.read_csv(out / "ranking.csv")
    assert ranking.iloc[0]["rank"] == 1 and ranking.iloc[0]["osm_way_id"] == 111
    assert {"lat", "lon"} <= set(ranking.columns) and "geometry" not in ranking.columns
    assert gpd.read_file(out / "curves.geojson").crs.to_epsg() == 4326
    meta = json.loads((out / "run_meta.json").read_text())
    assert meta["place"] == "Test district, India" and meta["n_curves"] == 1


def test_run_place_null_exits_2_and_writes_nothing(tmp_path, graph, capsys):
    out = tmp_path / "out"
    assert cli.main(["run", "--config", str(write_cfg(tmp_path, place=None)), "--out", str(out)]) == 2
    assert "ERROR: config 'place'" in capsys.readouterr().err
    assert not out.exists()


def test_run_zero_edges_exits_2(tmp_path, monkeypatch, capsys):
    G = nx.MultiDiGraph(crs=CRS)
    G.add_node(1, x=0.0, y=0.0)
    G.add_node(2, x=100.0, y=0.0)
    G.add_edge(1, 2, 0, osmid=5, highway="residential")
    monkeypatch.setattr(fetch_roads, "load_graph", lambda cfg, cache_dir=None: G)
    out = tmp_path / "out"
    assert cli.main(["run", "--config", str(write_cfg(tmp_path)), "--out", str(out)]) == 2
    assert "ERROR: no road edges" in capsys.readouterr().err
    assert not out.exists()


def test_run_without_logs_all_modelled(tmp_path, graph):
    out = tmp_path / "out"
    cli.main(["run", "--config", str(write_cfg(tmp_path)), "--out", str(out),
              "--logs", str(tmp_path / "no_logs_here")])
    ranking = pd.read_csv(out / "ranking.csv")
    assert set(ranking["speed_source"]) == {"modelled"}
    assert "has not run" in (out / "metrics.md").read_text()


def test_check_density_writes_report(tmp_path, graph, capsys):
    out = tmp_path / "out"
    code = cli.main(["check-density", "--config", str(write_cfg(tmp_path)), "--out", str(out)])
    rep = json.loads((out / "density.json").read_text())
    assert rep["n_curves"] == 1
    assert code == (0 if rep["passed"] else 1)
    assert ("PASS" if rep["passed"] else "FAIL") in capsys.readouterr().out
