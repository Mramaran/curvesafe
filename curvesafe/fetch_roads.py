"""Load the district road graph from OSM (cached) and turn it into one row per physical edge."""
import math
import re
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import networkx as nx
import numpy as np
from shapely.geometry import LineString


class FetchError(RuntimeError):
    pass


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def load_graph(cfg: dict, cache_dir: Path = Path("data")) -> nx.MultiDiGraph:
    import osmnx as ox

    place, boundary = cfg.get("place"), cfg.get("boundary_file")
    if not place and not boundary:
        raise ValueError("config 'place' (or 'boundary_file') is not set")
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache = cache_dir / f"graph_{_slug(boundary or place)}.graphml"
    if cache.exists():
        return ox.load_graphml(cache)

    try:
        if boundary:
            poly = gpd.read_file(boundary).to_crs("EPSG:4326").union_all()
            G = ox.graph_from_polygon(poly, network_type="drive", simplify=True)
        else:
            G = ox.graph_from_place(place, network_type="drive", simplify=True)
    except Exception as exc:  # osmnx raises several unrelated types for geocode/no-data failures
        key, value = ("boundary_file", boundary) if boundary else ("place", place)
        raise FetchError(f"config '{key}' = {value!r}: {type(exc).__name__}: {exc}; "
                         "try a different place name or set boundary_file") from exc
    G = ox.project_graph(G)
    G.graph["fetched_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    ox.save_graphml(G, cache)
    return G


def _first(value):
    return value[0] if isinstance(value, list) else value


def road_edges(G: nx.MultiDiGraph, keep_classes: list[str]) -> gpd.GeoDataFrame:
    """One row per physical edge of a kept road class; u→v and v→u collapse to one row."""
    keep = set(keep_classes)
    seen: set = set()
    rows = []
    for u, v, data in G.edges(data=True):
        highway = _first(data.get("highway"))
        if highway not in keep:
            continue
        geom = data.get("geometry")
        if geom is None:
            nu, nv = G.nodes[u], G.nodes[v]
            geom = LineString([(nu["x"], nu["y"]), (nv["x"], nv["y"])])
        # u→v and v→u of one road share osmid, length and midpoint; parallel roads do not.
        mid = geom.interpolate(0.5, normalized=True)
        key = (frozenset((u, v)), str(_first(data.get("osmid"))), round(geom.length, 0),
               round(mid.x, 0), round(mid.y, 0))
        if key in seen:
            continue
        seen.add(key)
        rows.append({"osm_way_id": str(_first(data.get("osmid"))), "highway": str(highway),
                     "geometry": geom})
    return gpd.GeoDataFrame(rows, columns=["osm_way_id", "highway", "geometry"],
                            geometry="geometry", crs=G.graph.get("crs"))


def density_report(edges: gpd.GeoDataFrame, curves: gpd.GeoDataFrame) -> dict:
    """Go/no-go on OSM vertex density: median spacing on curves <= 25 m and >= 60% of curves
    fitted from at least 4 vertices."""
    spacings = []
    for geom, n in zip(curves.geometry, curves["n_vertices"]):
        xy = np.asarray(geom.coords)
        if n < 3:
            xy = xy[1:-1]      # sparse curves carry clipped tangent points; measure turning vertices only
        if len(xy) >= 2:
            spacings.extend(np.hypot(*np.diff(xy, axis=0).T))
    median_spacing = float(np.median(spacings)) if spacings else math.nan
    share = float((curves["n_vertices"] >= 4).mean()) if len(curves) else 0.0
    passed = bool(len(curves) > 0 and median_spacing <= 25.0 and share >= 0.60)
    return {"median_vertex_spacing_curved_m": median_spacing, "share_curves_ge4_vertices": share,
            "n_curves": int(len(curves)), "n_edges": int(len(edges)), "passed": passed}
