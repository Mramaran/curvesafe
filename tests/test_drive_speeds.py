import pandas as pd
import pytest

from curvesafe.curves import extract_curves
from curvesafe.drive_speeds import (TRAVERSAL_COLUMNS, clean_log, find_traversals, is_night,
                                    load_log, project_log)
from tests.drive_helpers import CRS, drive_df, road_edges


@pytest.fixture
def curves(cfg):
    c = extract_curves(road_edges(), cfg)
    assert len(c) == 1
    return c


def test_load_csv_converts_ms_to_kmh(tmp_path, cfg):
    p = tmp_path / "drive_a.csv"
    p.write_text("time,lat,lon,speed,accuracy\n"
                 "2026-12-15T06:30:00Z,13.0,80.2,10.0,4\n"
                 "2026-12-15T06:30:01Z,13.0001,80.2,12.5,4\n")
    df = load_log(p, cfg)
    assert list(df["speed_kmh"]) == [36.0, 45.0]
    assert str(df["time"].dt.tz) == "UTC"
    assert set(df["drive_id"]) == {"drive_a"}


def test_load_gpx_without_speed_raises(tmp_path, cfg):
    p = tmp_path / "x.gpx"
    p.write_text('<?xml version="1.0"?><gpx version="1.1" creator="t" xmlns="http://www.topografix.com/GPX/1/1">'
                 '<trk><trkseg><trkpt lat="13.0" lon="80.2"><time>2026-12-15T06:30:00Z</time></trkpt>'
                 '</trkseg></trk></gpx>')
    with pytest.raises(ValueError, match="no recorded speed"):
        load_log(p, cfg)


def test_clean_drops_bad_accuracy_and_jumps(cfg):
    t = pd.Timestamp("2026-12-15T06:30:00Z")
    df = pd.DataFrame({"time": [t + pd.Timedelta(seconds=k) for k in range(5)],
                       "lat": 13.0, "lon": 80.2,
                       "speed_kmh": [50.0, 51.0, 95.0, 52.0, 53.0],
                       "accuracy_m": [5.0, 30.0, 5.0, 5.0, 5.0], "drive_id": "d"})
    out = clean_log(df, cfg)
    assert list(out["speed_kmh"]) == [50.0, 52.0, 53.0]


def test_find_traversals_one_pass(cfg, curves):
    tr = find_traversals(project_log(clean_log(drive_df(), cfg), CRS), curves, cfg)
    assert len(tr) == 1
    row = tr.iloc[0]
    assert row["v_curve_kmh"] == pytest.approx(54, abs=1)
    assert row["v_approach_kmh"] == pytest.approx(72, abs=1)
    assert row["r_gps_m"] == pytest.approx(150, rel=0.10)
    assert row["is_night"] is False or row["is_night"] == False  # noqa: E712


def test_find_traversals_reverse_direction_counts(cfg, curves):
    tr = find_traversals(project_log(clean_log(drive_df(reverse=True), cfg), CRS), curves, cfg)
    assert len(tr) == 1
    assert tr.iloc[0]["v_curve_kmh"] == pytest.approx(54, abs=1)


def test_find_traversals_far_track_empty(cfg, curves):
    tr = find_traversals(project_log(clean_log(drive_df(offset=(100.0, 100.0)), cfg), CRS), curves, cfg)
    assert tr.empty and list(tr.columns) == TRAVERSAL_COLUMNS


def test_find_traversals_empty_log(cfg, curves):
    empty = drive_df().iloc[0:0]
    tr = find_traversals(project_log(clean_log(empty, cfg), CRS), curves, cfg)
    assert tr.empty and list(tr.columns) == TRAVERSAL_COLUMNS


def test_is_night():
    assert is_night(pd.Timestamp("2026-12-15T06:30:00Z"), 13.08, 80.27) is False
    assert is_night(pd.Timestamp("2026-12-15T16:30:00Z"), 13.08, 80.27) is True
