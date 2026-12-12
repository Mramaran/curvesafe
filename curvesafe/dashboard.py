"""Pure helpers for the Streamlit dashboard (kept out of app.py so they can be tested)."""
import math

ALL_DISTRICT = "Whole district (all curves)"
FOCUS_ZOOM = 17


def _label(row) -> str:
    from curvesafe.rank import TREATMENTS

    r = row["radius_m"]
    radius = f"R {r:.0f} m" if isinstance(r, (int, float)) and math.isfinite(r) else "R n/a"
    treatment = row["treatment"]
    if not isinstance(treatment, str):          # CSV text "None" comes back as NaN
        treatment = TREATMENTS.get(int(row["tier"]), "None")
    return f"{row['curve_id']} · rank {int(row['rank'])} · tier {int(row['tier'])} · {treatment} · {radius}"


def curve_choices(ranking) -> list[str]:
    """Selectbox options: the whole district first, then one label per curve in rank order.
    Each label starts with the curve id, so typing the id in the selectbox finds it."""
    ordered = ranking.sort_values("rank", kind="stable")
    return [ALL_DISTRICT] + [_label(row) for _, row in ordered.iterrows()]


def choice_index(choices: list[str], curve_id: str | None) -> int:
    """Index of the option for curve_id (for example from ?curve=C0407), or 0 (whole district)."""
    if curve_id:
        for i, c in enumerate(choices):
            if curve_id_from_choice(c) == curve_id:
                return i
    return 0


def curve_id_from_choice(choice: str) -> str | None:
    return None if choice == ALL_DISTRICT else choice.split(" · ", 1)[0]


def focus_on(curves, curve_id: str) -> tuple[float, float, int]:
    """(lat, lon, zoom) centred on the curve's midpoint. Raises KeyError for an unknown id."""
    match = curves[curves["curve_id"] == curve_id]
    if match.empty:
        raise KeyError(curve_id)
    mid = match.geometry.iloc[0].interpolate(0.5, normalized=True)
    return float(mid.y), float(mid.x), FOCUS_ZOOM
