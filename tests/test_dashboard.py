import math

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import LineString

from curvesafe.dashboard import ALL_DISTRICT, curve_choices, curve_id_from_choice, focus_on


def ranking():
    return pd.DataFrame({"curve_id": ["C0002", "C0001", "C0003"], "rank": [2, 1, 3], "tier": [3, 4, 0],
                         "treatment": ["Add delineators", "Chevrons", "None"],
                         "radius_m": [55.2, 30.0, math.inf], "tight_corner": [False, False, False]})


def test_curve_choices_whole_district_first_then_by_rank():
    choices = curve_choices(ranking())
    assert choices[0] == ALL_DISTRICT
    assert [curve_id_from_choice(c) for c in choices[1:]] == ["C0001", "C0002", "C0003"]


def test_curve_choice_label_is_searchable_and_readable():
    label = curve_choices(ranking())[2]
    assert label.startswith("C0002")          # typing the id in the selectbox finds it
    assert "rank 2" in label and "tier 3" in label and "R 55 m" in label


def test_curve_choice_label_handles_failed_fit():
    assert "R n/a" in curve_choices(ranking())[3]


def test_curve_id_from_choice_whole_district_is_none():
    assert curve_id_from_choice(ALL_DISTRICT) is None


def test_focus_on_curve_centres_and_zooms_in():
    curves = gpd.GeoDataFrame({"curve_id": ["C0001"]},
                              geometry=[LineString([(79.660, 11.218), (79.662, 11.220)])], crs="EPSG:4326")
    lat, lon, zoom = focus_on(curves, "C0001")
    assert lat == pytest.approx(11.219, abs=1e-4)
    assert lon == pytest.approx(79.661, abs=1e-4)
    assert zoom >= 17


def test_focus_on_unknown_curve_raises():
    curves = gpd.GeoDataFrame({"curve_id": ["C0001"]}, geometry=[LineString([(0, 0), (1, 1)])], crs="EPSG:4326")
    with pytest.raises(KeyError):
        focus_on(curves, "C9999")


def test_choice_index_for_curve_from_url():
    from curvesafe.dashboard import choice_index
    choices = curve_choices(ranking())
    assert choice_index(choices, "C0002") == 2
    assert choice_index(choices, None) == 0
    assert choice_index(choices, "C9999") == 0       # unknown id falls back to the whole district


def test_curve_choice_label_tier0_treatment_read_as_nan():
    # pandas reads the treatment text "None" as NaN; the label must still say "None"
    r = ranking()
    r.loc[r["curve_id"] == "C0003", "treatment"] = float("nan")
    label = [c for c in curve_choices(r) if c.startswith("C0003")][0]
    assert "nan" not in label and "· None ·" in label
