"""Validation against hand-digitised ground truth, written to metrics.md."""
import math
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import LineString, Point

from curvesafe.curves import min_three_point_radius
from curvesafe.safe_speed import v85_tottadi

MATCH_DIST_M = 20.0
STRAIGHT_BUFFER_M = 10.0

LIMITATIONS = [
    "V_safe is the IRC design-equation advisory speed (IRC:73, f = 0.15), not a measured friction limit.",
    "Superelevation is unknown; ranking uses the band's upper end (e = e_max), so gaps are conservative.",
    "One logged drive is one driver's speed, not V85; measured speeds are medians over few passes.",
    "Undriven (modelled) curves on the same road class share one approach speed, so they are in effect ranked by radius.",
    "Curves are split at OSM edge boundaries (junctions).",
    "Kasa circle fit underestimates tight radii on noisy vertices (synthetic test: about -7% at R = 50 m with 2 m noise), which flags those curves slightly more severe.",
]


def load_ground_truth(path: Path, crs) -> gpd.GeoDataFrame:
    df = pd.read_csv(path)
    geoms, radii = [], []
    for row in df.itertuples():
        pts_ll = [(row.lon1, row.lat1), (row.lon2, row.lat2), (row.lon3, row.lat3)]
        pts_ll = [p for p in pts_ll if not (pd.isna(p[0]) or pd.isna(p[1]))]
        xy = gpd.GeoSeries([Point(p) for p in pts_ll], crs="EPSG:4326").to_crs(crs)
        coords = [(p.x, p.y) for p in xy]
        geoms.append(LineString(coords))
        radii.append(min_three_point_radius(np.array(coords)) if row.kind == "curve" and len(coords) == 3
                     else math.nan)
    out = gpd.GeoDataFrame(df[["gt_id", "stretch_id", "kind"]].copy(), geometry=geoms, crs=crs)
    out["gt_radius_m"] = radii
    return out


def _mape(est, truth) -> float | None:
    est, truth = np.asarray(est, float), np.asarray(truth, float)
    ok = np.isfinite(est) & np.isfinite(truth) & (truth > 0)
    return float(np.mean(np.abs(est[ok] - truth[ok]) / truth[ok])) if ok.any() else None


def evaluate(curves: gpd.GeoDataFrame, traversals: pd.DataFrame, gt: gpd.GeoDataFrame) -> dict:
    gt_curves = gt[gt["kind"] == "curve"]
    gt_straights = gt[gt["kind"] == "straight"]

    matches = []
    for row in gt_curves.itertuples():
        mid = row.geometry.interpolate(0.5, normalized=True) if len(row.geometry.coords) != 3 \
            else Point(row.geometry.coords[1])
        d = curves.distance(mid)
        if len(d) and d.min() <= MATCH_DIST_M:
            c = curves.loc[d.idxmin()]
            err = abs(c["radius_m"] - row.gt_radius_m) / row.gt_radius_m
            matches.append({"gt_id": row.gt_id, "curve_id": c["curve_id"], "gt_radius_m": row.gt_radius_m,
                            "radius_m": float(c["radius_m"]), "confidence": c["confidence"],
                            "err_pct": 100.0 * err, "abs_err_m": abs(c["radius_m"] - row.gt_radius_m)})
    mt = pd.DataFrame(matches, columns=["gt_id", "curve_id", "gt_radius_m", "radius_m", "confidence",
                                        "err_pct", "abs_err_m"])

    buffered = curves.buffer(STRAIGHT_BUFFER_M).union_all() if len(curves) else None
    false_hits = sum(bool(buffered is not None and g.intersects(buffered)) for g in gt_straights.geometry)

    driven = traversals.merge(curves[["curve_id", "radius_m"]], on="curve_id", how="inner") \
        if len(traversals) else pd.DataFrame()
    gps = driven[driven["r_gps_m"].notna()] if len(driven) else driven
    night = int(traversals["is_night"].astype(bool).sum()) if len(traversals) else 0

    return {
        "n_gt_curves": int(len(gt_curves)),
        "n_gt_straights": int(len(gt_straights)),
        "n_detected_curves": int(len(curves)),
        "identification_rate": (len(mt) / len(gt_curves)) if len(gt_curves) else None,
        "false_curve_rate_straights": (false_hits / len(gt_straights)) if len(gt_straights) else None,
        "radius_mape": _mape(mt["radius_m"], mt["gt_radius_m"]),
        "radius_median_abs_err_m": float(mt["abs_err_m"].median()) if len(mt) else None,
        "radius_mape_by_confidence": {k: _mape(g["radius_m"], g["gt_radius_m"])
                                      for k, g in mt.groupby("confidence")},
        "gps_vs_map_radius_mape": _mape(gps["r_gps_m"], gps["radius_m"]) if len(gps) else None,
        "v_curve_vs_tottadi_mae_kmh": (float(np.mean(np.abs(driven["v_curve_kmh"].astype(float) -
                                                            driven["radius_m"].map(v85_tottadi))))
                                       if len(driven) else None),
        "day_night_counts": {"day": int(len(traversals)) - night, "night": night},
        "worst_radius_cases": mt.sort_values("err_pct", ascending=False).head(5).to_dict("records"),
    }


def _fmt(v, pct=False):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "n/a"
    return f"{100 * v:.1f}%" if pct else (f"{v:.1f}" if isinstance(v, float) else str(v))


def write_metrics_md(m: dict, path: Path, meta: dict) -> None:
    lines = [
        "# CurveSafe validation metrics", "",
        f"Place: {meta.get('place')} · OSM fetched: {meta.get('osm_fetched_utc')} · "
        f"config sha256: {meta.get('config_sha256')} · git: {meta.get('git_commit')}", "",
        "Speeds are IRC design-equation advisory speeds; measured speeds come from individual drives, not V85.", "",
        "## Curve detection (vs hand-digitised ground truth)", "",
        f"- Ground-truth curves: {m['n_gt_curves']}, straights: {m['n_gt_straights']}, detected curves in district: {m['n_detected_curves']}",
        f"- Identification rate: {_fmt(m['identification_rate'], pct=True)}",
        f"- Straights wrongly containing a detected curve: {_fmt(m['false_curve_rate_straights'], pct=True)}",
        "", "## Radius", "",
        f"- Radius MAPE: {_fmt(m['radius_mape'], pct=True)}; median absolute error: {_fmt(m['radius_median_abs_err_m'])} m",
    ]
    for conf, v in m["radius_mape_by_confidence"].items():
        lines.append(f"- MAPE, {conf} confidence: {_fmt(v, pct=True)}")
    lines += [
        "", "## Driven curves", "",
        f"- GPS-derived radius vs map radius MAPE: {_fmt(m['gps_vs_map_radius_mape'], pct=True)}",
        f"- Observed curve speed vs Tottadi & Mehar 2024 V85 model, MAE: {_fmt(m['v_curve_vs_tottadi_mae_kmh'])} km/h",
        f"- Traversals by light: day {m['day_night_counts']['day']}, night {m['day_night_counts']['night']}",
        "", "## Known failure cases", "",
    ]
    if m["worst_radius_cases"]:
        lines.append("| GT | Curve | GT radius (m) | Fitted (m) | Error | Confidence |")
        lines.append("|---|---|---|---|---|---|")
        for w in m["worst_radius_cases"]:
            lines.append(f"| {w['gt_id']} | {w['curve_id']} | {w['gt_radius_m']:.0f} | {w['radius_m']:.0f} | "
                         f"{w['err_pct']:.1f}% | {w['confidence']} |")
    else:
        lines.append("No matched ground-truth curves yet.")
    lines += ["", "## Limitations", ""] + [f"- {x}" for x in LIMITATIONS] + [""]
    Path(path).write_text("\n".join(lines))
