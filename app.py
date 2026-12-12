"""CurveSafe dashboard. Reads the files `python -m curvesafe run` writes; never recomputes.

Run: streamlit run app.py   (set CURVESAFE_OUTPUTS to read another outputs folder)
"""
import json
import os
import time
from pathlib import Path

import folium
import geopandas as gpd
import numpy as np
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from curvesafe.dashboard import choice_index, curve_choices, curve_id_from_choice, focus_on
from curvesafe.rank import TREATMENTS
from curvesafe.replay import upcoming_warning

OUT = Path(os.environ.get("CURVESAFE_OUTPUTS", "outputs"))
TIER_COLOURS = {0: "#9e9e9e", 1: "#f2c200", 2: "#f57c00", 3: "#d32f2f", 4: "#7b0000"}
ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
POPUP_FIELDS = ["curve_id", "rank", "treatment", "radius_m", "v_safe_low", "v_safe_high", "speed_in",
                "speed_source", "gap_kmh", "overspeed_kmh", "confidence", "n_vertices", "tight_corner", "highway"]

st.set_page_config(page_title="CurveSafe", layout="wide")
st.title("CurveSafe — rural curve speed audit")
st.caption("Speeds shown are IRC design-equation advisory speeds. Measured speeds come from individual "
           "logged drives, not V85.")


@st.cache_data
def load_outputs(folder: str):
    folder = Path(folder)
    curves = gpd.read_file(folder / "curves.geojson")
    # Keep the treatment text "None" (tier 0) as text; only empty cells and "nan" are missing values.
    ranking = pd.read_csv(folder / "ranking.csv", keep_default_na=False, na_values=["", "nan", "NaN"])
    tracks = gpd.read_file(folder / "drive_tracks.geojson") if (folder / "drive_tracks.geojson").exists() else None
    metrics = (folder / "metrics.md").read_text() if (folder / "metrics.md").exists() else ""
    meta = json.loads((folder / "run_meta.json").read_text()) if (folder / "run_meta.json").exists() else {}
    return curves, ranking, tracks, metrics, meta


@st.cache_data
def projected(folder: str):
    curves, _, tracks, _, _ = load_outputs(folder)
    crs = curves.estimate_utm_crs()
    pc = curves.to_crs(crs)
    pt = None
    if tracks is not None and len(tracks):
        pt = tracks.to_crs(crs).sort_values(["drive_id", "time"]).reset_index(drop=True)
        pt["x"], pt["y"] = pt.geometry.x, pt.geometry.y
        pt["heading_m"] = np.nan
        for _, idx in pt.groupby("drive_id").groups.items():
            dx, dy = np.diff(pt.loc[idx, "x"]), np.diff(pt.loc[idx, "y"])
            h = np.degrees(np.arctan2(dy, dx))
            pt.loc[idx, "heading_m"] = np.append(h, h[-1]) if len(h) else 0.0
    return pc, pt


if not (OUT / "curves.geojson").exists():
    st.error(f"No outputs in '{OUT}'. Run: python -m curvesafe run --config config.yaml")
    st.stop()

curves, ranking, tracks, metrics_md, meta = load_outputs(str(OUT))
st.write(f"**{meta.get('place', '?')}** · {meta.get('n_curves', len(curves))} curves · "
         f"{meta.get('n_traversals', 0)} measured passes · OSM fetched {meta.get('osm_fetched_utc', '?')}")


def curve_layer(gdf: gpd.GeoDataFrame, min_tier: int = 0) -> folium.GeoJson:
    gdf = gdf[gdf["tier"] >= min_tier]
    fields = [f for f in POPUP_FIELDS if f in gdf.columns]
    return folium.GeoJson(
        gdf[fields + ["tier", "geometry"]].round(1),
        style_function=lambda f: {"color": TIER_COLOURS.get(f["properties"]["tier"], "#000"), "weight": 6,
                                  "opacity": 0.9,
                                  "dashArray": "6 6" if f["properties"].get("confidence") == "low" else None},
        popup=folium.GeoJsonPopup(fields=fields), name="Curves")


def base_map(center, zoom):
    m = folium.Map(location=center, zoom_start=zoom, tiles="OpenStreetMap")
    folium.TileLayer(ESRI, attr="Esri World Imagery", name="Satellite").add_to(m)
    return m


tab_map, tab_rank, tab_replay, tab_metrics = st.tabs(["Map", "Ranking", "Drive replay", "Metrics"])

with tab_map:
    st.markdown(" ".join(f"<span style='color:{TIER_COLOURS[t]}'>■</span> {t} {TREATMENTS[t]}" for t in TREATMENTS)
                + " · dashed = low confidence", unsafe_allow_html=True)
    col_tier, col_go = st.columns([1, 2])
    min_tier = col_tier.slider("Show tiers from", 0, 4, 1)
    options = curve_choices(ranking)
    choice = col_go.selectbox("Go to curve (type an id, e.g. C0407)", options,
                              index=choice_index(options, st.query_params.get("curve")))
    focus_id = curve_id_from_choice(choice)

    if focus_id:
        lat, lon, zoom = focus_on(curves, focus_id)
        m = base_map([lat, lon], zoom)
    else:
        c = curves.geometry.union_all().centroid
        m = base_map([c.y, c.x], 12)
    curve_layer(curves, min_tier).add_to(m)
    if focus_id:
        picked = curves[curves["curve_id"] == focus_id]
        row = ranking.set_index("curve_id").loc[focus_id]
        folium.GeoJson(picked[["geometry"]], style_function=lambda f: {"color": "#00E5FF", "weight": 16, "opacity": 0.45},
                       name="Selected curve").add_to(m)
        folium.GeoJson(picked[["tier", "geometry"]],
                       style_function=lambda f: {"color": TIER_COLOURS.get(f["properties"]["tier"], "#000"), "weight": 7}
                       ).add_to(m)
        folium.Marker([lat, lon], popup=folium.Popup(
            f"<b>{focus_id}</b> · {row['treatment']}<br>Radius {row['radius_m']:.0f} m · "
            f"safe {row['v_safe_low']:.0f}–{row['v_safe_high']:.0f} km/h<br>"
            f"Approach {row['speed_in']:.0f} km/h ({row['speed_source']}) · gap {row['gap_kmh']:.0f} km/h",
            max_width=320, show=True)).add_to(m)
    folium.LayerControl().add_to(m)
    st_folium(m, height=620, width=None, returned_objects=[], key=f"district_map_{focus_id or 'all'}")

    if focus_id:
        k = st.columns(5)
        k[0].metric("Radius (m)", f"{row['radius_m']:.0f}")
        k[1].metric("Safe speed (km/h)", f"{row['v_safe_low']:.0f}–{row['v_safe_high']:.0f}")
        k[2].metric("Approach (km/h)", f"{row['speed_in']:.0f}")
        k[3].metric("Speed drop (km/h)", f"{row['gap_kmh']:.0f}")
        k[4].metric("Treatment", f"Tier {int(row['tier'])}")
        st.markdown(f"**{row['treatment']}** · radius {row['confidence']} confidence · approach speed "
                    f"{row['speed_source']} · safe speed is the IRC design-equation advisory speed")
        st.caption(f"Straight before / after: {row['tangent_before_m']:.0f} m / {row['tangent_after_m']:.0f} m · "
                   f"turns {row['deflection_deg']:.0f}° · rank {int(row['rank'])} of {len(ranking)} · "
                   f"{row['lat']:.4f}° N, {row['lon']:.4f}° E · approach speed: {row['speed_provenance']}")

with tab_rank:
    cols = st.columns(3)
    tiers = cols[0].multiselect("Tier", sorted(ranking["tier"].unique()), default=sorted(ranking["tier"].unique()))
    confs = cols[1].multiselect("Confidence", ["high", "medium", "low"], default=["high", "medium", "low"])
    srcs = cols[2].multiselect("Speed source", ["measured", "modelled"], default=["measured", "modelled"])
    view = ranking[ranking["tier"].isin(tiers) & ranking["confidence"].isin(confs) & ranking["speed_source"].isin(srcs)]
    if "tight_corner" in view.columns and st.checkbox("Hide tight corners (junction-type, site review)", value=True):
        view = view[~view["tight_corner"].astype(bool)]
    shown = ["rank", "curve_id", "treatment", "tier", "gap_kmh", "radius_m", "v_safe_low", "v_safe_high", "speed_in",
             "speed_source", "speed_provenance", "overspeed_kmh", "confidence", "n_vertices", "tangent_before_m",
             "tangent_after_m", "highway", "osm_way_id", "lat", "lon"]
    st.dataframe(view[[c for c in shown if c in view.columns]].round(1), width="stretch", hide_index=True)
    st.download_button("Download work order (CSV)", view.to_csv(index=False).encode(), "curvesafe_work_order.csv",
                       "text/csv")

with tab_replay:
    if tracks is None or tracks.empty:
        st.info("No drive logs in this run. Put GPSLogger CSV files in data/logs and run with --logs data/logs.")
    else:
        pc, pt = projected(str(OUT))
        drive = st.selectbox("Drive", sorted(pt["drive_id"].unique()))
        d = pt[pt["drive_id"] == drive].reset_index(drop=True)
        key = f"idx_{drive}"
        st.session_state.setdefault(key, 0)
        st.session_state.setdefault("playing", False)
        b1, b2, _ = st.columns([1, 1, 6])
        if b1.button("▶ Play" if not st.session_state["playing"] else "⏸ Pause"):
            st.session_state["playing"] = not st.session_state["playing"]
        if b2.button("⏮ Restart"):
            st.session_state[key] = 0
        idx = st.slider("Time step", 0, len(d) - 1, st.session_state[key])
        st.session_state[key] = idx
        row = d.iloc[idx]
        w = upcoming_warning(row["x"], row["y"], row["heading_m"], pc)
        info = f"{pd.Timestamp(row['time']).strftime('%H:%M:%S')} · {row['speed_kmh']:.0f} km/h"
        if w and w["advisory_kmh"] is not None:
            st.error(f"⚠ Curve ahead in {w['distance_m']:.0f} m — slow to {w['advisory_kmh']} km/h  ({info})")
        else:
            st.success(f"Road clear ({info})")
        ll = tracks[tracks["drive_id"] == drive].sort_values("time").reset_index(drop=True)
        here = ll.geometry.iloc[idx]
        m = base_map([here.y, here.x], 16)
        curve_layer(curves, 2).add_to(m)
        folium.PolyLine([(p.y, p.x) for p in ll.geometry], color="#1565c0", weight=3).add_to(m)
        folium.CircleMarker([here.y, here.x], radius=8, color="#1565c0", fill=True, fill_opacity=1).add_to(m)
        st_folium(m, height=520, width=None, returned_objects=[], key="replay_map")
        if st.session_state["playing"]:
            time.sleep(0.2)
            st.session_state[key] = min(idx + 1, len(d) - 1)
            if st.session_state[key] == len(d) - 1:
                st.session_state["playing"] = False
            st.rerun()

with tab_metrics:
    st.markdown(metrics_md or "No metrics yet.")
