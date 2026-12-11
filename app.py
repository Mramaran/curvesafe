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
    ranking = pd.read_csv(folder / "ranking.csv")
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
    min_tier = st.slider("Show tiers from", 0, 4, 1)
    c = curves.geometry.union_all().centroid
    m = base_map([c.y, c.x], 12)
    curve_layer(curves, min_tier).add_to(m)
    folium.LayerControl().add_to(m)
    st_folium(m, height=620, width=None, returned_objects=[], key="district_map")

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
