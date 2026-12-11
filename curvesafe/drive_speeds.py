"""Phone GPS logs → per-curve traversals (speed in the curve, approach speed, GPS radius)."""
import math
from datetime import timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

LOG_COLUMNS = ["time", "lat", "lon", "speed_kmh", "accuracy_m", "drive_id"]
TRAVERSAL_COLUMNS = ["curve_id", "drive_id", "t_start", "t_end", "v_curve_kmh", "v_approach_kmh",
                     "r_gps_m", "is_night"]


def _speed_to_kmh(values, unit: str):
    values = pd.to_numeric(values, errors="coerce")
    if unit == "m/s":
        return values * 3.6
    if unit == "km/h":
        return values
    raise ValueError(f"drive.speed_unit must be 'm/s' or 'km/h', got {unit!r}")


def _load_gpx(path: Path, unit: str) -> pd.DataFrame:
    import gpxpy

    gpx = gpxpy.parse(path.read_text())
    rows = []
    for track in gpx.tracks:
        for seg in track.segments:
            for p in seg.points:
                speed = p.speed
                if speed is None:
                    for ext in p.extensions:
                        for el in [ext, *list(ext)]:
                            if el.tag.split("}")[-1].lower() == "speed" and el.text:
                                speed = float(el.text)
                rows.append({"time": p.time, "lat": p.latitude, "lon": p.longitude, "speed": speed})
    df = pd.DataFrame(rows, columns=["time", "lat", "lon", "speed"])
    if df.empty or df["speed"].isna().all():
        raise ValueError(f"no recorded speed in GPX {path.name}; position-derived speed is not used")
    df["speed_kmh"] = _speed_to_kmh(df.pop("speed"), unit)
    df["accuracy_m"] = math.nan
    return df


def load_log(path: Path, cfg: dict) -> pd.DataFrame:
    path = Path(path)
    d = cfg["drive"]
    if path.suffix.lower() == ".gpx":
        df = _load_gpx(path, d["speed_unit"])
    else:
        cols = d["csv_columns"]
        raw = pd.read_csv(path)
        missing = [v for v in cols.values() if v not in raw.columns]
        if missing:
            raise ValueError(f"{path.name}: columns {missing} not found; set drive.csv_columns "
                             f"(file has {list(raw.columns)})")
        df = pd.DataFrame({"time": raw[cols["time"]], "lat": raw[cols["lat"]], "lon": raw[cols["lon"]],
                           "speed_kmh": _speed_to_kmh(raw[cols["speed"]], d["speed_unit"]),
                           "accuracy_m": pd.to_numeric(raw[cols["accuracy"]], errors="coerce")})
    df["time"] = pd.to_datetime(df["time"], utc=True)
    df["drive_id"] = path.stem
    return df[LOG_COLUMNS].sort_values("time", kind="stable").reset_index(drop=True)


def clean_log(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Drop fixes without speed, with poor accuracy, or whose speed jumps implausibly relative
    to the last kept fix of the same drive."""
    d = cfg["drive"]
    df = df[df["speed_kmh"].notna() & ~(df["accuracy_m"] > d["max_accuracy_m"])]
    df = df.sort_values(["drive_id", "time"], kind="stable")
    keep = []
    last = {}
    for idx, row in df.iterrows():
        prev = last.get(row["drive_id"])
        if prev is not None:
            dt = (row["time"] - prev["time"]).total_seconds()
            if dt <= 0 or abs(row["speed_kmh"] - prev["speed_kmh"]) / dt > d["max_speed_jump_kmh_per_s"]:
                continue
        keep.append(idx)
        last[row["drive_id"]] = row
    return df.loc[keep].reset_index(drop=True)


def project_log(df: pd.DataFrame, crs) -> gpd.GeoDataFrame:
    """Project to `crs`; add x, y, heading_deg (math convention, forward difference) and
    cum_dist_m, both computed per drive."""
    g = gpd.GeoDataFrame(df.copy(), geometry=gpd.points_from_xy(df["lon"], df["lat"]), crs="EPSG:4326")
    g = g.to_crs(crs)
    g["x"], g["y"] = g.geometry.x, g.geometry.y
    g["heading_deg"] = np.nan
    g["cum_dist_m"] = np.nan
    for _, idx in g.groupby("drive_id", sort=False).groups.items():
        x, y = g.loc[idx, "x"].to_numpy(), g.loc[idx, "y"].to_numpy()
        dx, dy = np.diff(x), np.diff(y)
        h = np.degrees(np.arctan2(dy, dx))
        g.loc[idx, "heading_deg"] = np.append(h, h[-1]) if len(h) else np.zeros(len(x))
        g.loc[idx, "cum_dist_m"] = np.concatenate([[0.0], np.cumsum(np.hypot(dx, dy))])
    return g


def is_night(t: pd.Timestamp, lat: float, lon: float) -> bool:
    from astral import Observer
    from astral.sun import sun

    t = pd.Timestamp(t).tz_convert("UTC") if pd.Timestamp(t).tzinfo else pd.Timestamp(t).tz_localize("UTC")
    s = sun(Observer(latitude=lat, longitude=lon), date=t.date(), tzinfo=timezone.utc)
    return bool(t < s["sunrise"] or t > s["sunset"])


def _local_direction(line, dist_along: float) -> float:
    a = line.interpolate(max(dist_along - 1.0, 0.0))
    b = line.interpolate(min(dist_along + 1.0, line.length))
    return math.degrees(math.atan2(b.y - a.y, b.x - a.x))


def _assign_curves(log: gpd.GeoDataFrame, curves: gpd.GeoDataFrame, cfg: dict) -> np.ndarray:
    """Curve index per log point, or -1. A point is in a curve when it is within buffer_m,
    projects onto the curve's interior (not past either end) and its heading matches the
    local curve direction in either travel direction."""
    d = cfg["drive"]
    assigned = np.full(len(log), -1)
    best = np.full(len(log), np.inf)
    pi, ci = curves.sindex.query(log.geometry, predicate="dwithin", distance=d["buffer_m"])
    for p, c in zip(pi, ci):
        line = curves.geometry.iloc[c]
        pt = log.geometry.iloc[p]
        along = line.project(pt)
        if along <= 0.0 or along >= line.length:
            continue
        diff = abs(log["heading_deg"].iloc[p] - _local_direction(line, along)) % 180.0
        if min(diff, 180.0 - diff) > d["heading_tol_deg"]:
            continue
        dist = line.distance(pt)
        if dist < best[p]:
            best[p], assigned[p] = dist, c
    return assigned


def find_traversals(log: gpd.GeoDataFrame, curves: gpd.GeoDataFrame, cfg: dict) -> pd.DataFrame:
    if log.empty or curves.empty:
        return pd.DataFrame(columns=TRAVERSAL_COLUMNS)
    lo, hi = cfg["drive"]["approach_window_m"]
    rows = []
    for _, drive in log.groupby("drive_id", sort=False):
        drive = drive.reset_index(drop=True)
        assigned = _assign_curves(drive, curves, cfg)
        k = 0
        while k < len(drive):
            c = assigned[k]
            if c < 0:
                k += 1
                continue
            j = k
            while j + 1 < len(drive) and assigned[j + 1] == c:
                j += 1
            if j > k:
                run = drive.iloc[k:j + 1]
                entry = drive["cum_dist_m"].iloc[k]
                window = drive[(drive["cum_dist_m"] >= entry - hi) & (drive["cum_dist_m"] <= entry - lo)]
                v_app = float(window["speed_kmh"].median()) if len(window) else math.nan
                h = np.unwrap(np.radians(run["heading_deg"].to_numpy()))
                turn = abs(h[-1] - h[0])
                path_len = run["cum_dist_m"].iloc[-1] - run["cum_dist_m"].iloc[0]
                r_gps = path_len / turn if turn >= math.radians(10.0) else math.nan
                mid = run.iloc[len(run) // 2]
                rows.append({"curve_id": curves["curve_id"].iloc[c], "drive_id": mid["drive_id"],
                             "t_start": run["time"].iloc[0], "t_end": run["time"].iloc[-1],
                             "v_curve_kmh": float(run["speed_kmh"].max()), "v_approach_kmh": v_app,
                             "r_gps_m": r_gps, "is_night": is_night(mid["time"], mid["lat"], mid["lon"])})
            k = j + 1
    return pd.DataFrame(rows, columns=TRAVERSAL_COLUMNS)
