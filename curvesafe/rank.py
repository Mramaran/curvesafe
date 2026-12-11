"""Speed gap per curve, MUTCD-derived treatment tier, and the work-order ranking."""
import math

import numpy as np
import pandas as pd

from curvesafe.safe_speed import expected_approach_speed, reachable_speed, safe_band

# Tiers after MUTCD 11th ed. Table 2C-4, approach-to-advisory speed drop converted to km/h.
TREATMENTS = {0: "None", 1: "Warning sign", 2: "Warning sign + advisory speed plate",
              3: "Add delineators", 4: "Chevrons"}
_CONF_ORDER = {"high": 0, "medium": 1, "low": 2}
_SRC_ORDER = {"measured": 0, "modelled": 1}


def assign_tier(gap_kmh: float, thresholds: list[float]) -> int:
    if gap_kmh is None or (isinstance(gap_kmh, float) and math.isnan(gap_kmh)):
        return 0
    return int(sum(gap_kmh >= t for t in thresholds))


def rank_curves(curves, traversals: pd.DataFrame, cfg: dict):
    out = curves.copy()
    bands = [safe_band(r, cfg["terrain"], cfg) for r in out["radius_m"]]
    out["v_safe_low"] = [b[0] for b in bands]
    out["v_safe_high"] = [b[1] for b in bands]

    tr = traversals[traversals["v_approach_kmh"].notna()] if len(traversals) else traversals
    by_curve = (tr.groupby("curve_id").agg(v_approach=("v_approach_kmh", "median"),
                                          v_curve=("v_curve_kmh", "median"),
                                          n_traversals=("curve_id", "size"),
                                          any_night=("is_night", "any"))
                if len(tr) else pd.DataFrame(columns=["v_approach", "v_curve", "n_traversals", "any_night"]))

    ap = cfg["approach_speed"]
    junction_kmh, accel = ap["junction_speed_kmh"]["value"], ap["acceleration_ms2"]["value"]
    v_high = dict(zip(out["curve_id"], out["v_safe_high"]))
    base = {cid: expected_approach_speed(hw, cfg) for cid, hw in zip(out["curve_id"], out["highway"])}

    def _val(v):
        return None if v is None or (not isinstance(v, str) and pd.isna(v)) else v

    links = {row.curve_id: {"fwd": (_val(getattr(row, "tangent_before_m", None)), _val(getattr(row, "prev_curve_id", None))),
                            "bwd": (_val(getattr(row, "tangent_after_m", None)), _val(getattr(row, "next_curve_id", None)))}
             for row in out.itertuples()}
    memo: dict = {}

    def arrival(cid, direction):
        """Modelled speed arriving at `cid` travelling in `direction` ('fwd' along the edge, 'bwd' against it).
        The vehicle leaves the upstream curve no faster than min(its safe speed, its own arrival speed),
        or leaves a junction at junction_kmh, then accelerates along the straight; never above the base speed."""
        key = (cid, direction)
        if key not in memo:
            straight, upstream = links[cid][direction]
            straight = math.inf if straight is None else float(straight)
            start = (min(v_high[upstream], arrival(upstream, direction)) if upstream in links else junction_kmh)
            memo[key] = (min(base[cid][0], reachable_speed(straight, start, accel)), straight,
                         "previous curve" if upstream in links else "junction")
        return memo[key][0]

    speed_in, source, provenance = [], [], []
    for row in out.itertuples():
        cid = row.curve_id
        if cid in by_curve.index:
            speed_in.append(float(by_curve.at[cid, "v_approach"]))
            source.append("measured")
            provenance.append("median approach speed over logged drives (not V85)")
            continue
        kmh, label = base[cid]
        # A vehicle can come from either end; take the faster of the two travel directions.
        best = max((arrival(cid, d), d) for d in ("fwd", "bwd"))
        if best[0] < kmh:
            _, straight, origin = memo[(cid, best[1])]
            kmh = best[0]
            label = (f"limited by {straight:.0f} m straight from {origin} "
                     f"(v = sqrt(v0² + 2aL), a = {accel} m/s², junction {junction_kmh} km/h; assumptions, unverified)")
        speed_in.append(kmh)
        source.append("modelled")
        provenance.append(label)
    out["speed_in"] = speed_in
    out["speed_source"] = source
    out["speed_provenance"] = provenance

    out["gap_kmh"] = out["speed_in"] - out["v_safe_high"]
    v_curve = out["curve_id"].map(by_curve["v_curve"]) if len(by_curve) else np.nan
    out["overspeed_kmh"] = pd.to_numeric(v_curve, errors="coerce") - out["v_safe_high"]
    out["n_traversals"] = (out["curve_id"].map(by_curve["n_traversals"]) if len(by_curve) else 0)
    out["n_traversals"] = out["n_traversals"].fillna(0).astype(int)
    out["any_night"] = (out["curve_id"].map(by_curve["any_night"]) if len(by_curve) else False)
    out["any_night"] = out["any_night"].fillna(False).astype(bool)

    corner_r = cfg["tight_corner_radius_m"]["value"]
    out["tight_corner"] = out["radius_m"] < corner_r
    out["tier"] = [0 if corner else assign_tier(g, cfg["tiers_kmh"])
                   for g, corner in zip(out["gap_kmh"], out["tight_corner"])]
    out["treatment"] = out["tier"].map(TREATMENTS)
    out.loc[out["tight_corner"], "treatment"] = (f"Tight corner (R < {corner_r:g} m): "
                                                 "junction-type, site review, not tiered")

    out["_conf"] = out["confidence"].map(_CONF_ORDER)
    out["_src"] = out["speed_source"].map(_SRC_ORDER)
    out = out.sort_values(["tight_corner", "tier", "gap_kmh", "_conf", "_src"],
                          ascending=[True, False, False, True, True], kind="stable")
    out = out.drop(columns=["_conf", "_src"]).reset_index(drop=True)
    out["rank"] = np.arange(1, len(out) + 1)
    return out
