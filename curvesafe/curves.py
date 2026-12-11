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
                   deflection_min_deg: float) -> list[tuple[int, int, float]]:
    """Return (start_idx, end_idx, signed_deflection_deg) per curve.

    start/end are the tangent vertices: one before the first turning vertex and one after the
    last, inclusive. Consecutive turning vertices of the same sign form a run; a run stays open
    across low-turn vertices while the along-line distance since its last turning vertex is
    within gap_max_m.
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
    if r > 1e5:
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
