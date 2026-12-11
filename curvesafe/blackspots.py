"""Sanity check: do flagged curves sit near officially listed curve blackspots more often than chance?"""
import numpy as np
from shapely.geometry import Point


def _flagged(curves, min_tier: int, confidences=None):
    keep = curves["tier"] >= min_tier
    if "tight_corner" in curves.columns:
        keep &= ~curves["tight_corner"].astype(bool)
    if confidences is not None:
        keep &= curves["confidence"].isin(confidences)
    return curves[keep]


def flagged_within(curves, x: float, y: float, radius_m: float, min_tier: int,
                   confidences=None) -> tuple[int, float | None]:
    """Number of non-corner curves of tier >= min_tier (optionally only the given confidence levels)
    within radius_m of (x, y), and the nearest distance."""
    flagged = _flagged(curves, min_tier, confidences)
    if flagged.empty:
        return 0, None
    d = flagged.distance(Point(x, y))
    near = d[d <= radius_m]
    return int(len(near)), (float(near.min()) if len(near) else None)


def control_rate(curves, edges, x: float, y: float, radius_m: float, min_tier: int, n: int, seed: int,
                 exclude_m: float, confidences=None) -> float:
    """Share of random points on the road network (uniform by length, at least exclude_m from the site)
    that also have a flagged curve within radius_m: the chance rate the site result is compared against."""
    rng = np.random.default_rng(seed)
    lines = list(edges.geometry)
    lengths = np.array([g.length for g in lines])
    if lengths.sum() <= 0:
        return float("nan")
    site = Point(x, y)
    hits, taken, tries = 0, 0, 0
    while taken < n and tries < 50 * n:
        tries += 1
        g = lines[rng.choice(len(lines), p=lengths / lengths.sum())]
        p = g.interpolate(rng.uniform(0, g.length))
        if p.distance(site) < exclude_m:
            continue
        taken += 1
        hits += flagged_within(curves, p.x, p.y, radius_m, min_tier, confidences)[0] > 0
    return hits / taken if taken else float("nan")
