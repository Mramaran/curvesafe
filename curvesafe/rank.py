"""Speed gap per curve, MUTCD-derived treatment tier, and the work-order ranking."""
import math

import numpy as np
import pandas as pd

from curvesafe.safe_speed import expected_approach_speed, safe_band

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

    speed_in, source, provenance = [], [], []
    for cid, highway in zip(out["curve_id"], out["highway"]):
        if cid in by_curve.index:
            speed_in.append(float(by_curve.at[cid, "v_approach"]))
            source.append("measured")
            provenance.append("median approach speed over logged drives (not V85)")
        else:
            kmh, label = expected_approach_speed(highway, cfg)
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

    out["tier"] = [assign_tier(g, cfg["tiers_kmh"]) for g in out["gap_kmh"]]
    out["treatment"] = out["tier"].map(TREATMENTS)

    out["_conf"] = out["confidence"].map(_CONF_ORDER)
    out["_src"] = out["speed_source"].map(_SRC_ORDER)
    out = out.sort_values(["tier", "gap_kmh", "_conf", "_src"],
                          ascending=[False, False, True, True], kind="stable")
    out = out.drop(columns=["_conf", "_src"]).reset_index(drop=True)
    out["rank"] = np.arange(1, len(out) + 1)
    return out
