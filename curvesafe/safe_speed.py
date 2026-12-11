"""IRC design-equation advisory speed and the modelled approach speed.

V = sqrt(127 * R * (e + f)), V in km/h, R in metres (IRC:73 cl. 9.4.1).
"""
import math


def v_safe(radius_m: float, e: float, f: float = 0.15) -> float:
    if math.isinf(radius_m):
        return math.inf
    if not radius_m > 0:
        raise ValueError(f"radius must be positive, got {radius_m}")
    return math.sqrt(127.0 * radius_m * (e + f))


def safe_band(radius_m: float, terrain: str, cfg: dict) -> tuple[float, float]:
    """(v at e = 0, v at e = e_max[terrain]): unbanked worst case and design maximum."""
    ss = cfg["safe_speed"]
    f = ss["f"]["value"]
    e_max = ss["e_max"][terrain]
    return v_safe(radius_m, 0.0, f), v_safe(radius_m, e_max, f)


def v85_tottadi(radius_m: float) -> float:
    """Tottadi & Mehar 2024 mixed-traffic V85 model for Indian two-lane curves (km/h)."""
    return 78.5 - 215.19 / math.sqrt(radius_m)


def reachable_speed(straight_m: float, start_kmh: float, accel_ms2: float) -> float:
    """Speed (km/h) after accelerating at accel_ms2 over straight_m from start_kmh: sqrt(v0² + 2aL)."""
    if math.isinf(straight_m):
        return math.inf
    v0 = start_kmh / 3.6
    return math.sqrt(v0 * v0 + 2.0 * accel_ms2 * max(straight_m, 0.0)) * 3.6


def expected_approach_speed(highway: str, cfg: dict) -> tuple[float, str]:
    """Modelled approach speed for an undriven curve: min(legal limit, Tottadi tangent V85).

    A legal limit left null in the config is unknown and is ignored, never treated as 0.
    """
    ap = cfg["approach_speed"]
    tottadi = ap["tottadi_v85_tangent_kmh"]["value"]
    mapping = ap["osm_to_category"]
    category = mapping.get(highway, mapping["default"])
    limit = ap["legal_limits_kmh"][ap["vehicle_class"]].get(category)

    if limit is None:
        return tottadi, f"Tottadi & Mehar 2024 tangent V85 ({tottadi} km/h); legal limit not set"
    verified = "verified" if ap["legal_limits_kmh"].get("verified") else "UNVERIFIED"
    if limit < tottadi:
        return float(limit), f"MoRTH S.O. 1522(E) {ap['vehicle_class']}/{category} limit ({verified})"
    return tottadi, f"Tottadi & Mehar 2024 tangent V85 (below MoRTH {category} limit, {verified})"
