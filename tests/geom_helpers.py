"""Synthetic road polylines for tests (metres, local planar coordinates)."""
import math

import numpy as np


def build_path(parts, start=(0.0, 0.0), heading_deg=0.0):
    """parts: ("straight", length_m, n_new_vertices) or ("arc", radius_m, signed_deg, n_new_vertices).

    Left turns are positive degrees. Returns an (n, 2) array starting at `start`.
    """
    pts = [np.array(start, dtype=float)]
    h = math.radians(heading_deg)
    for part in parts:
        if part[0] == "straight":
            _, length, n = part
            p0 = pts[-1]
            for k in range(1, n + 1):
                s = length * k / n
                pts.append(p0 + s * np.array([math.cos(h), math.sin(h)]))
        else:
            _, radius, deg, n = part
            sgn = 1.0 if deg > 0 else -1.0
            p0 = pts[-1]
            # centre lies to the left (sgn > 0) or right of the current heading
            centre = p0 + radius * np.array([math.cos(h + sgn * math.pi / 2), math.sin(h + sgn * math.pi / 2)])
            a0 = math.atan2(p0[1] - centre[1], p0[0] - centre[0])
            total = math.radians(deg)
            for k in range(1, n + 1):
                a = a0 + total * k / n
                pts.append(centre + radius * np.array([math.cos(a), math.sin(a)]))
            h += total
    return np.vstack(pts)


def arc(R, deg, n, noise_m=0.0, seed=0):
    """Arc of n vertices (including its start) with 100 m tangents of 3 vertices on each side."""
    xy = build_path([("straight", 100.0, 2), ("arc", R, deg, n - 1), ("straight", 100.0, 2)],
                    start=(-100.0, 0.0))
    if noise_m:
        rng = np.random.default_rng(seed)
        xy = xy + rng.normal(0.0, noise_m, xy.shape)
    return xy


def arc_only(R, deg, n, noise_m=0.0, seed=0):
    xy = build_path([("arc", R, deg, n - 1)])
    if noise_m:
        rng = np.random.default_rng(seed)
        xy = xy + rng.normal(0.0, noise_m, xy.shape)
    return xy
