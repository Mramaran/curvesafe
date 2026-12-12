"""Render the pitch-deck figures from CurveSafe outputs.

Run from the project root (needs matplotlib, not a pipeline dependency):
    .venv/bin/python scripts/deck_figures.py submission/deck/img
Satellite tiles (Esri World Imagery) must already be in the folder as sat_<curve_id>.jpg, with the
bounding boxes listed in OVERLAYS.
"""
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib
import matplotlib.pyplot as plt
import osmnx as ox
import pandas as pd

matplotlib.use("Agg")
sys.path.insert(0, ".")
from curvesafe.config import load_config  # noqa: E402
from curvesafe.fetch_roads import road_edges  # noqa: E402

OVERLAYS = {  # curve_id: (west, south, east, north), WGS84
    "C0928": (79.7583, 11.0675, 79.7623, 11.0715),
    "C0407": (79.6595, 11.2168, 79.6635, 11.2208),
    "C0508": (79.7045, 11.1962, 79.7085, 11.2002),
}
BG, ROAD, T3, T4, BLUE, CURVE = "#F4F1EA", "#B9B4A8", "#E08A1E", "#B23A48", "#2F5D8C", "#F2B705"


def main(out: Path) -> None:
    cfg = load_config("config.yaml")
    graph = next(Path("data").glob("graph_mayiladuthurai*.graphml"))
    edges = road_edges(ox.load_graphml(graph), cfg["road_classes"]).to_crs(4326)
    curves = gpd.read_file("outputs/curves.geojson")
    good = curves[(curves["confidence"] != "low") & (~curves["tight_corner"].astype(bool))]
    bs = pd.read_csv("outputs/blackspot_check_strict_300m_tier4/blackspot_check.csv")
    bs = bs[(bs["status"] == "checked") & bs["lat"].between(10.9, 11.45) & bs["lon"].between(79.4, 80.0)]

    fig, ax = plt.subplots(figsize=(16, 10), dpi=100)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    edges.plot(ax=ax, color=ROAD, linewidth=1.6)
    good[good["tier"] == 3].plot(ax=ax, color=T3, linewidth=8)
    good[good["tier"] == 4].plot(ax=ax, color=T4, linewidth=8)
    ax.scatter(bs["lon"], bs["lat"], marker="D", s=220, color=BLUE, edgecolor="white", linewidth=2, zorder=5)
    ax.set_aspect(1 / 0.98)
    ax.axis("off")
    fig.savefig(out / "district_map.png", facecolor=BG, bbox_inches="tight", pad_inches=0.1)
    plt.close(fig)
    print("district_map.png: tier3", int((good.tier == 3).sum()), "tier4", int((good.tier == 4).sum()),
          "blackspots", list(bs["location"]))

    by_id = curves.set_index("curve_id")
    for cid, (w, s, e, n) in OVERLAYS.items():
        sat = out / f"sat_{cid}.jpg"
        if not sat.exists():
            continue
        fig, ax = plt.subplots(figsize=(8, 8), dpi=100)
        ax.imshow(plt.imread(sat), extent=(w, e, s, n))
        edges.cx[w:e, s:n].plot(ax=ax, color="white", linewidth=2, linestyle=(0, (4, 3)), alpha=0.9)
        by_id.loc[[cid]].plot(ax=ax, color=CURVE, linewidth=9)
        ax.set_xlim(w, e)
        ax.set_ylim(s, n)
        ax.axis("off")
        fig.savefig(out / f"overlay_{cid}.png", bbox_inches="tight", pad_inches=0)
        plt.close(fig)
        print(f"overlay_{cid}.png")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
