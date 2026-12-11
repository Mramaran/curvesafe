"""In-cab 'curve ahead' warning used by the drive-replay tab (projected coordinates, metres)."""
import math

from shapely.geometry import Point
from shapely.ops import nearest_points

AHEAD_HALF_ANGLE_DEG = 45.0


def upcoming_warning(x: float, y: float, heading_deg: float, curves, lookahead_m: float = 300,
                     min_tier: int = 2) -> dict | None:
    """Nearest curve of tier >= min_tier within lookahead_m and within ±45° of the heading
    (math convention, degrees). Advisory speed is v_safe_high rounded down to a multiple of 5."""
    here = Point(x, y)
    best = None
    for row in curves[curves["tier"] >= min_tier].itertuples():
        target = nearest_points(here, row.geometry)[1]
        dist = here.distance(target)
        if dist > lookahead_m or dist == 0.0:
            continue
        bearing = math.degrees(math.atan2(target.y - y, target.x - x))
        diff = abs((bearing - heading_deg + 180.0) % 360.0 - 180.0)
        if diff > AHEAD_HALF_ANGLE_DEG:
            continue
        if best is None or dist < best["distance_m"]:
            advisory = int(math.floor(row.v_safe_high / 5.0) * 5) if math.isfinite(row.v_safe_high) else None
            best = {"curve_id": row.curve_id, "distance_m": dist, "advisory_kmh": advisory}
    return best
