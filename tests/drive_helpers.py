"""Synthetic 1 Hz GPS drives along a synthetic curve near Chennai (UTM 44N)."""
import math

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import LineString

from tests.geom_helpers import build_path

CRS = "EPSG:32644"
ORIGIN = (420000.0, 1446000.0)   # roughly 13.08 N, 80.27 E

PARTS = [("straight", 300.0, 30), ("arc", 150.0, 90.0, 60), ("straight", 300.0, 30)]
SPEEDS = [20.0, 15.0, 20.0]        # m/s per part: 72, 54, 72 km/h


def road_xy(offset=(0.0, 0.0)):
    return build_path(PARTS, start=(ORIGIN[0] + offset[0], ORIGIN[1] + offset[1]))


def road_edges():
    return gpd.GeoDataFrame({"osm_way_id": ["900"], "highway": ["tertiary"]},
                            geometry=[LineString(road_xy())], crs=CRS)


def drive_df(offset=(0.0, 0.0), reverse=False, start="2026-12-15T06:30:00Z"):
    """Points every 1 s along the road; speed is the speed of the part the point lies in."""
    xy = road_xy(offset)
    line = LineString(xy)
    lengths = [p[1] if p[0] == "straight" else abs(math.radians(p[2])) * p[1] for p in PARTS]
    bounds = np.cumsum(lengths)
    speeds = SPEEDS[::-1] if reverse else SPEEDS
    bnds = (bounds[-1] - bounds[::-1][1:]).tolist() + [bounds[-1]] if reverse else bounds.tolist()
    s, pts, v = 0.0, [], []
    while s <= line.length:
        part = next(i for i, b in enumerate(bnds) if s <= b + 1e-9)
        d = line.length - s if reverse else s
        p = line.interpolate(d)
        pts.append((p.x, p.y))
        v.append(speeds[part])
        s += speeds[part]
    g = gpd.GeoSeries(gpd.points_from_xy(*np.array(pts).T), crs=CRS).to_crs("EPSG:4326")
    t0 = pd.Timestamp(start)
    return pd.DataFrame({"time": [t0 + pd.Timedelta(seconds=k) for k in range(len(pts))],
                         "lat": g.y.values, "lon": g.x.values,
                         "speed_kmh": np.array(v) * 3.6, "accuracy_m": 5.0, "drive_id": "d1"})
