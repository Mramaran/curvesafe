"""Horizontal curve detection and radius fitting on road polylines (projected, metres).

Segmentation follows Li et al. 2012 (bearing-change runs); radius by Kasa least-squares circle.
"""
import math

import numpy as np


def turn_angles(xy: np.ndarray) -> np.ndarray:
    """Signed turn in degrees at each interior vertex (length n-2); left turns positive."""
    xy = np.asarray(xy, dtype=float)
    if len(xy) < 3:
        return np.zeros(0)
    d = np.diff(xy, axis=0)
    a, b = d[:-1], d[1:]
    cross = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    dot = (a * b).sum(axis=1)
    return np.degrees(np.arctan2(cross, dot))


def _cumdist(xy: np.ndarray) -> np.ndarray:
    return np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])


def segment_curves(xy: np.ndarray, turn_min_deg: float, gap_max_m: float,
                   deflection_min_deg: float, max_chord_m: float = 60.0) -> list[tuple[int, int, float]]:
    """Return (start_idx, end_idx, signed_deflection_deg) per curve.

    start/end are the tangent vertices: one before the first turning vertex and one after the
    last, inclusive. Consecutive turning vertices of the same sign form a run; a run stays open
    across low-turn vertices while the along-line distance since its last turning vertex is
    within gap_max_m. Two same-sign turning vertices further apart than max_chord_m are treated
    as separate curves: OSM draws straights as single long segments, so a long chord is far more
    likely a tangent than part of a sharp curve.
    """
    xy = np.asarray(xy, dtype=float)
    turns = turn_angles(xy)
    if len(turns) == 0:
        return []
    cum = _cumdist(xy)
    runs: list[list] = []          # [first, last, sign]
    cur = None
    for i, a in enumerate(turns, start=1):
        strong = abs(a) >= turn_min_deg
        sign = 1 if a > 0 else -1
        if strong and (cur is None or sign == cur[2]):
            if cur is None:
                cur = [i, i, sign]
            elif cum[i] - cum[cur[1]] > max_chord_m:
                runs.append(cur)
                cur = [i, i, sign]
            else:
                cur[1] = i
        elif cur is not None:
            if cum[i] - cum[cur[1]] > gap_max_m or (strong and sign != cur[2]):
                runs.append(cur)
                cur = [i, i, sign] if strong else None
    if cur is not None:
        runs.append(cur)

    out = []
    for first, last, _ in runs:
        # Deflection over the turning range, including small wiggles bridged inside it.
        defl = float(turns[first - 1:last].sum())
        if abs(defl) >= deflection_min_deg:
            out.append((first - 1, last + 1, defl))
    return out


def fit_circle_kasa(pts: np.ndarray) -> tuple[float, float, float, float]:
    """Algebraic least-squares circle. Returns (cx, cy, radius, rms_residual).

    Degenerate or (near-)collinear input returns (nan, nan, inf, inf).
    """
    pts = np.asarray(pts, dtype=float)
    bad = (math.nan, math.nan, math.inf, math.inf)
    if len(pts) < 3:
        return bad
    mean = pts.mean(axis=0)
    x, y = (pts - mean).T
    A = np.column_stack([x, y, np.ones_like(x)])
    if np.linalg.matrix_rank(A) < 3:
        return bad
    b = -(x * x + y * y)
    (D, E, F), *_ = np.linalg.lstsq(A, b, rcond=None)
    cx, cy = -D / 2.0, -E / 2.0
    r2 = cx * cx + cy * cy - F
    if r2 <= 0:
        return bad
    r = math.sqrt(r2)
    extent = math.hypot(np.ptp(x), np.ptp(y))
    if r > 1e5 or r > 50.0 * extent:      # near-collinear: no meaningful curvature
        return bad
    resid = np.hypot(x - cx, y - cy) - r
    return float(cx + mean[0]), float(cy + mean[1]), r, float(math.sqrt(np.mean(resid ** 2)))


def min_three_point_radius(pts: np.ndarray) -> float:
    """Smallest circumradius over consecutive vertex triples; collinear triples are skipped."""
    pts = np.asarray(pts, dtype=float)
    best = math.inf
    for p, q, r in zip(pts[:-2], pts[1:-1], pts[2:]):
        a, b, c = np.linalg.norm(q - p), np.linalg.norm(r - q), np.linalg.norm(r - p)
        cross = abs((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]))
        if cross <= 1e-9 * max(a * b, 1e-12):
            continue
        best = min(best, a * b * c / (2.0 * cross))
    return best


def confidence(n_vertices: int, fit_rms_m: float) -> str:
    if n_vertices >= 5 and fit_rms_m <= 2.0:
        return "high"
    if n_vertices >= 4 and fit_rms_m <= 5.0:
        return "medium"
    return "low"


TANGENT_CLIP_M = 15.0


def _with_clipped_tangents(xy: np.ndarray, s: int, e: int) -> np.ndarray:
    """Turning vertices xy[s+1:e] plus one point on each tangent, at most TANGENT_CLIP_M back."""
    def toward(frm, to):
        d = to - frm
        n = float(np.hypot(*d))
        return frm + d * (min(TANGENT_CLIP_M, n) / n) if n > 0 else frm
    return np.vstack([toward(xy[s + 1], xy[s]), xy[s + 1:e], toward(xy[e - 1], xy[e])])


CURVE_COLUMNS = ["curve_id", "osm_way_id", "highway", "radius_m", "radius_3pt_m", "deflection_deg",
                 "direction", "length_m", "n_vertices", "fit_rms_m", "confidence", "tangent_before_m",
                 "prev_curve_id", "tangent_after_m", "next_curve_id", "geometry"]


def extract_curves(edges, cfg: dict):
    """Detect and fit every curve on projected road edges. Returns a GeoDataFrame (same CRS).

    The circle is fitted on the turning vertices only; the straight's far tangent vertex can be
    hundreds of metres away and would distort the radius. With fewer than 3 turning vertices,
    points on each tangent at most TANGENT_CLIP_M from the curve are added so a circle can be
    fitted; such sparse curves are always `low` confidence because their radius depends on
    how OSM digitised them. n_vertices counts turning vertices only. The curve geometry is the
    set of fitted points.
    """
    import geopandas as gpd
    from shapely.geometry import LineString

    p = cfg["curves"]
    rows = []
    for edge in edges.sort_values("osm_way_id", kind="stable").itertuples():
        xy = np.asarray(edge.geometry.coords, dtype=float)[:, :2]
        cum = _cumdist(xy)
        segs = segment_curves(xy, p["turn_min_deg"], p["gap_max_m"], p["deflection_min_deg"],
                              p.get("max_chord_m", 60.0))
        first_row = len(rows)
        for k, (s, e, defl) in enumerate(segs):
            # Straight length on each side, measured along the edge to the neighbouring curve on this
            # edge or to the edge end (a junction or dead end, since osmnx simplifies through-nodes).
            before = cum[s + 1] - (cum[segs[k - 1][1] - 1] if k > 0 else 0.0)
            after = (cum[segs[k + 1][0] + 1] if k + 1 < len(segs) else cum[-1]) - cum[e - 1]
            prev_row = first_row + k - 1 if k > 0 else None
            next_row = first_row + k + 1 if k + 1 < len(segs) else None
            turning = xy[s + 1:e]
            sparse = len(turning) < 3
            pts = _with_clipped_tangents(xy, s, e) if sparse else turning
            _, _, radius, rms = fit_circle_kasa(pts)
            line = LineString(pts)
            rows.append({"osm_way_id": edge.osm_way_id, "highway": edge.highway,
                         "radius_m": radius, "radius_3pt_m": min_three_point_radius(pts),
                         "deflection_deg": abs(defl), "direction": "L" if defl > 0 else "R",
                         "length_m": line.length, "n_vertices": len(turning), "fit_rms_m": rms,
                         "confidence": "low" if sparse else confidence(len(turning), rms),
                         "tangent_before_m": float(before), "_prev": prev_row,
                         "tangent_after_m": float(after), "_next": next_row,
                         "geometry": line})
    for k, row in enumerate(rows, start=1):
        row["curve_id"] = f"C{k:04d}"
    ids = [row["curve_id"] for row in rows]
    for row in rows:
        prev_row, next_row = row.pop("_prev"), row.pop("_next")
        row["prev_curve_id"] = ids[prev_row] if prev_row is not None else None
        row["next_curve_id"] = ids[next_row] if next_row is not None else None
    return gpd.GeoDataFrame(rows, columns=CURVE_COLUMNS, geometry="geometry", crs=edges.crs)
